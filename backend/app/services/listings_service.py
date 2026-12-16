"""Produce listing service (Stage 6.3 farmer marketplace lifecycle).

The service extends the historical farmer-listing module in place:

* ``draft -> published -> withdrawn`` is the canonical lifecycle, with a
  server-side lazy ``expired`` pass for listings whose availability window has
  ended. Legacy values (``active``, ``inactive``, ``partially_available``,
  ``sold``) remain readable so procurement/offer history keeps working.
* Every material action is appended to ``produce_listing_events``.
* Edits carry an optimistic ``version``; a stale version is rejected instead of
  silently overwriting another edit.
* Quantity units are never guessed: kg, quintal and tonne are converted with an
  explicit rule and the original value/unit is retained. Prices use the same
  explicit-unit approach and are normalised to INR per kg only through a known
  price unit.
* An attached quality analysis must belong to the same farmer and crop and must
  be completed. AI grades are labelled as AI-assisted, never as laboratory
  certification or food-safety verification.
"""
from __future__ import annotations

import json
import secrets
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import UploadFile
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.database.domain.agriculture import (
    ProduceListing,
    ProduceListingEvent,
    QualityAnalysis,
)
from backend.app.database.domain.enums import AnalysisStatus, ListingStatus, QualityGrade
from backend.app.database.domain.identity import FarmerProfile
from backend.app.schemas.listings import (
    ListingCreate,
    ListingEventOut,
    ListingOut,
    ListingQualityOut,
    ListingUpdate,
    PublicListingOut,
)
from backend.app.services.crops_service import CropsService

UNIT_TO_KG = {"kg": 1.0, "quintal": 100.0, "tonne": 1000.0, "ton": 1000.0}
QUANTITY_UNITS = ("kg", "quintal", "tonne")
PRICE_UNIT_TO_KG = {
    "INR_per_kg": 1.0,
    "INR_per_quintal": 100.0,
    "INR_per_tonne": 1000.0,
}
PRICE_UNIT_ALIASES = {
    "inr_per_kg": "INR_per_kg",
    "inr/kg": "INR_per_kg",
    "per_kg": "INR_per_kg",
    "kg": "INR_per_kg",
    "inr_per_quintal": "INR_per_quintal",
    "inr/quintal": "INR_per_quintal",
    "per_quintal": "INR_per_quintal",
    "quintal": "INR_per_quintal",
    "inr_per_tonne": "INR_per_tonne",
    "inr_per_ton": "INR_per_tonne",
    "inr/tonne": "INR_per_tonne",
    "inr/ton": "INR_per_tonne",
    "per_tonne": "INR_per_tonne",
    "per_ton": "INR_per_tonne",
    "tonne": "INR_per_tonne",
    "ton": "INR_per_tonne",
}
FRESHNESS_TO_SCORE = {"Fresh": 85.0, "Moderate": 60.0, "Poor": 30.0}

OPEN_LISTING_STATUSES = (
    ListingStatus.PUBLISHED,
    ListingStatus.ACTIVE,
    ListingStatus.PARTIALLY_AVAILABLE,
)
OPEN_STATUS_VALUES = tuple(status.value for status in OPEN_LISTING_STATUSES)
EDITABLE_STATUSES = (
    ListingStatus.DRAFT,
    ListingStatus.PUBLISHED,
    ListingStatus.ACTIVE,
    ListingStatus.PARTIALLY_AVAILABLE,
)
MAX_IMAGES = 8
QUALITY_DISCLAIMER = (
    "Attached quality results are AI-assisted visual assessments supplied by the farmer. "
    "They are not an independent laboratory certificate and do not verify food safety."
)


class ListingConflictError(ValueError):
    """The client supplied a stale optimistic-concurrency version."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _code() -> str:
    return f"PL-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"


def _text(value: Any) -> Optional[str]:
    if value is None:
        return None
    return value.value if hasattr(value, "value") else str(value)


def _farmer(db: Session, user_id: int) -> Optional[FarmerProfile]:
    return db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()


def _normalise_unit(unit: Optional[str]) -> str:
    value = (unit or "").strip().lower()
    if value == "ton":
        value = "tonne"
    if value not in QUANTITY_UNITS:
        raise ValueError("Unit must be one of: kg, quintal or tonne.")
    return value


def _to_kg(quantity: float, unit: str) -> float:
    factor = UNIT_TO_KG.get((unit or "").strip().lower())
    if factor is None:
        raise ValueError("Unit must be one of: kg, quintal or tonne.")
    return round(float(quantity) * factor, 2)


def _normalise_price_unit(price_unit: Optional[str]) -> str:
    if price_unit is None or not str(price_unit).strip():
        # Historical clients send ``expected_price`` meaning INR per kg.
        return "INR_per_kg"
    raw = str(price_unit).strip().lower().replace("-", "_").replace(" ", "_")
    normalized = PRICE_UNIT_ALIASES.get(raw)
    if normalized is None:
        raise ValueError("Price unit must be INR_per_kg, INR_per_quintal or INR_per_tonne.")
    return normalized


def _price_per_kg(price: Optional[float], price_unit: str) -> Optional[float]:
    if price is None:
        return None
    factor = PRICE_UNIT_TO_KG[price_unit]
    value = round(float(price) / factor, 2)
    if value > 99_999_999.99:
        raise ValueError("Price is too large.")
    return value


def _validate_price_precision(value: Optional[float]) -> None:
    if value is None:
        return
    if round(float(value), 2) != float(value):
        raise ValueError("Price may have at most two decimal places (INR paise).")


def _grade_enum(value: Optional[str]) -> Optional[QualityGrade]:
    if not value:
        return None
    v = value.strip().upper()
    if v in ("A", "B", "C"):
        return QualityGrade(v)
    if v in ("NOT_GRADED", "NONE", "UNGRADED"):
        return None
    try:
        return QualityGrade(value)
    except ValueError:
        raise ValueError("Invalid grade. Use A, B, C or not graded.")


def _validate_crop(crop_id: Optional[str]):
    if not crop_id or not str(crop_id).strip():
        raise ValueError("A registered crop is required.")
    crop = CropsService.get_crop_by_id(str(crop_id).strip())
    if crop is None:
        raise ValueError("Invalid crop_id. Choose from the registered crop registry.")
    return crop


def _validate_freshness(value: Optional[str]) -> Optional[str]:
    if value in (None, "", "Unavailable"):
        return None
    if value not in FRESHNESS_TO_SCORE:
        raise ValueError("Invalid freshness value. Use Fresh, Moderate, Poor or Unavailable.")
    return value


def _validate_dates(
    harvest_date: Optional[date],
    available_from: Optional[date],
    available_until: Optional[date],
    *,
    publishing: bool,
) -> None:
    today = date.today()
    if harvest_date and harvest_date > today:
        raise ValueError("Harvest date cannot be in the future.")
    if available_from and available_until and available_until < available_from:
        raise ValueError("Availability end date cannot be before the start date.")
    if harvest_date and available_until and harvest_date > available_until:
        raise ValueError("Harvest date cannot be after the availability end date.")
    if publishing:
        if available_until and available_until < today:
            raise ValueError("A published listing cannot end availability in the past.")
        if available_from and available_until and available_until < available_from:
            raise ValueError("Availability end date cannot be before the start date.")


def _validate_quality(
    db: Session,
    farmer: FarmerProfile,
    crop_id: str,
    quality_analysis_id: Optional[int],
) -> Optional[QualityAnalysis]:
    if quality_analysis_id is None:
        return None
    analysis = (
        db.query(QualityAnalysis)
        .filter(
            QualityAnalysis.id == quality_analysis_id,
            QualityAnalysis.farmer_id == farmer.id,
        )
        .first()
    )
    if analysis is None:
        raise ValueError("Quality analysis not found for your farm.")
    if analysis.crop_id != crop_id:
        raise ValueError("The quality analysis was recorded for a different crop.")
    if _text(analysis.status) != AnalysisStatus.COMPLETED.value:
        raise ValueError("Only a completed quality analysis can be attached.")
    return analysis


def _auto_title(crop_name: str, variety: Optional[str], quantity: float, unit: str) -> str:
    label = f"{crop_name} {variety}".strip() if variety else crop_name
    title = f"{label} — {quantity:g} {unit}"
    return title[:200]


def _parse_images(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    try:
        value = json.loads(raw)
    except Exception:
        return []
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if isinstance(item, str) and item.strip()]


def _dump_images(paths: List[str]) -> Optional[str]:
    return json.dumps(paths) if paths else None


def _event(
    db: Session,
    listing: ProduceListing,
    action: str,
    *,
    from_status: Optional[str] = None,
    to_status: Optional[str] = None,
    actor=None,
    reason: Optional[str] = None,
    changes: Optional[Dict[str, Any]] = None,
) -> None:
    db.add(
        ProduceListingEvent(
            listing_id=listing.id,
            action=action,
            from_status=from_status,
            to_status=to_status,
            actor_user_id=getattr(actor, "id", None),
            actor_role=_text(getattr(actor, "role", None)) or ("system" if actor is None else None),
            reason=reason,
            changes=json.dumps(changes, default=str) if changes else None,
            created_at=_now(),
        )
    )


def _expire_due(db: Session) -> None:
    """Lazily expire published listings whose availability window has ended.

    No scheduler exists in this project, so every read path performs this small
    pass. Expiry is a one-way transition and is recorded in the history.
    """
    today = date.today()
    due = (
        db.query(ProduceListing)
        .filter(
            ProduceListing.status.in_(OPEN_LISTING_STATUSES),
            ProduceListing.available_until.is_not(None),
            ProduceListing.available_until < today,
        )
        .all()
    )
    if not due:
        return
    for listing in due:
        previous = _text(listing.status)
        listing.status = ListingStatus.EXPIRED
        listing.expired_at = _now()
        listing.version = int(listing.version or 1) + 1
        _event(
            db,
            listing,
            "expired",
            from_status=previous,
            to_status=ListingStatus.EXPIRED.value,
            reason="Availability window ended.",
        )
    db.commit()


def _apply_create(db: Session, farmer: FarmerProfile, payload: ListingCreate) -> ProduceListing:
    crop = _validate_crop(payload.crop_id)
    unit = _normalise_unit(payload.unit)
    quantity = round(float(payload.quantity), 2)
    quantity_kg = _to_kg(quantity, unit)
    if quantity <= 0 or quantity_kg <= 0:
        raise ValueError("Quantity must be greater than zero.")
    if quantity_kg > 9_999_999_999.99:
        raise ValueError("Quantity is too large.")

    price_original = payload.price_original if payload.price_original is not None else payload.expected_price
    _validate_price_precision(price_original)
    price_unit = _normalise_price_unit(payload.price_unit)
    asking_price = _price_per_kg(price_original, price_unit)

    freshness = _validate_freshness(payload.freshness)
    grade = _grade_enum(payload.grade)
    status = ListingStatus(payload.status or "published")
    if status not in (ListingStatus.DRAFT, ListingStatus.PUBLISHED):
        raise ValueError("Initial status must be 'draft' or 'published'.")

    available_from = payload.available_from or (date.today() if status == ListingStatus.PUBLISHED else None)
    _validate_dates(
        payload.harvest_date,
        available_from,
        payload.available_until,
        publishing=status == ListingStatus.PUBLISHED,
    )
    _validate_quality(db, farmer, crop.crop_id, payload.quality_analysis_id)

    listing = ProduceListing(
        listing_code=_code(),
        farmer_id=farmer.id,
        title=(payload.title or "").strip()[:200]
        or _auto_title(crop.common_name, payload.variety, quantity, unit),
        crop_id=crop.crop_id,
        variety=(payload.variety or "").strip() or None,
        quantity_kg=quantity_kg,
        quantity_original=quantity,
        unit=unit,
        grade=grade,
        freshness_score=FRESHNESS_TO_SCORE.get(freshness) if freshness else None,
        freshness_label=freshness,
        harvest_date=payload.harvest_date,
        available_from=available_from,
        available_until=payload.available_until,
        state=(payload.state or farmer.state or "").strip() or None,
        district=(payload.district or farmer.district or "").strip() or None,
        village=(payload.village or "").strip() or None,
        collection_location=(payload.collection_location or "").strip() or None,
        asking_price_per_kg=asking_price,
        price_original=price_original,
        price_unit=price_unit,
        status=status,
        notes=(payload.description or "").strip() or None,
        quality_analysis_id=payload.quality_analysis_id,
        image_paths=_dump_images(list(payload.images or [])[:MAX_IMAGES]),
        published_at=_now() if status == ListingStatus.PUBLISHED else None,
        version=1,
    )
    db.add(listing)
    db.flush()
    _event(
        db,
        listing,
        "created",
        to_status=status.value,
        changes={"status": status.value, "crop_id": crop.crop_id, "quantity_kg": quantity_kg},
    )
    if status == ListingStatus.PUBLISHED:
        _event(
            db,
            listing,
            "published",
            from_status=ListingStatus.DRAFT.value,
            to_status=ListingStatus.PUBLISHED.value,
            reason="Created directly as a published listing.",
        )
    return listing


class ListingsService:
    # ------------------------------------------------------------------ create --
    @staticmethod
    def create_listing(db: Session, user_id: int, payload: ListingCreate) -> ProduceListing:
        farmer = _farmer(db, user_id)
        if farmer is None:
            raise ValueError("Farmer profile not found.")
        listing = _apply_create(db, farmer, payload)
        db.commit()
        db.refresh(listing)
        return listing

    @staticmethod
    def save_draft(db: Session, user_id: int, payload: ListingCreate) -> ProduceListing:
        data = payload.model_copy(update={"status": "draft"})
        return ListingsService.create_listing(db=db, user_id=user_id, payload=data)

    # -------------------------------------------------------------------- read --
    @staticmethod
    def list_mine(
        db: Session,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
    ) -> Tuple[int, List[ProduceListing]]:
        farmer = _farmer(db, user_id)
        if farmer is None:
            return 0, []
        _expire_due(db)
        q = db.query(ProduceListing).filter(ProduceListing.farmer_id == farmer.id)
        if status:
            q = q.filter(ProduceListing.status == status.strip().lower())
        total = q.count()
        items = (
            q.order_by(ProduceListing.created_at.desc(), ProduceListing.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def get_mine(db: Session, user_id: int, listing_id: int) -> Optional[ProduceListing]:
        farmer = _farmer(db, user_id)
        if farmer is None:
            return None
        _expire_due(db)
        return (
            db.query(ProduceListing)
            .filter(ProduceListing.id == listing_id, ProduceListing.farmer_id == farmer.id)
            .first()
        )

    @staticmethod
    def history(db: Session, user_id: int, listing_id: int) -> Optional[List[ProduceListingEvent]]:
        listing = ListingsService.get_mine(db, user_id, listing_id)
        if listing is None:
            return None
        return (
            db.query(ProduceListingEvent)
            .filter(ProduceListingEvent.listing_id == listing.id)
            .order_by(ProduceListingEvent.id.asc())
            .all()
        )

    # ------------------------------------------------------------------ update --
    @staticmethod
    def update_mine(
        db: Session,
        user_id: int,
        listing_id: int,
        payload: ListingUpdate,
        *,
        actor=None,
    ) -> Optional[ProduceListing]:
        listing = ListingsService.get_mine(db, user_id, listing_id)
        if listing is None:
            return None
        current = listing.status if isinstance(listing.status, ListingStatus) else ListingStatus(str(listing.status))
        if current not in EDITABLE_STATUSES:
            raise ValueError(f"A {current.value} listing cannot be edited.")

        if payload.version is not None and int(payload.version) != int(listing.version or 1):
            raise ListingConflictError(
                "This listing was changed by another request. Reload it and try again."
            )

        fields = payload.model_fields_set
        changes: Dict[str, Any] = {}

        if "title" in fields and payload.title is not None:
            listing.title = (payload.title or "").strip()[:200] or None
            changes["title"] = listing.title

        if "crop_id" in fields and payload.crop_id is not None:
            if current != ListingStatus.DRAFT:
                raise ValueError("The crop can only be changed while the listing is a draft.")
            crop = _validate_crop(payload.crop_id)
            if listing.quality_analysis_id and listing.quality_analysis:
                if listing.quality_analysis.crop_id != crop.crop_id:
                    raise ValueError("Detach the quality analysis before changing the crop.")
            listing.crop_id = crop.crop_id
            changes["crop_id"] = crop.crop_id

        if "variety" in fields:
            listing.variety = (payload.variety or "").strip() or None
            changes["variety"] = listing.variety

        new_quantity = listing.quantity_original
        new_unit = listing.unit or "kg"
        if "unit" in fields and payload.unit is not None:
            new_unit = _normalise_unit(payload.unit)
        if "quantity" in fields and payload.quantity is not None:
            new_quantity = round(float(payload.quantity), 2)
            if new_quantity <= 0:
                raise ValueError("Quantity must be greater than zero.")
            changes["quantity"] = new_quantity
        if "quantity" in fields or "unit" in fields:
            listing.quantity_original = new_quantity
            listing.unit = new_unit
            listing.quantity_kg = _to_kg(float(new_quantity or 0), new_unit)
            changes["unit"] = new_unit
            changes["quantity_kg"] = listing.quantity_kg

        if "grade" in fields:
            listing.grade = _grade_enum(payload.grade)
            changes["grade"] = _text(listing.grade)
        if "freshness" in fields:
            freshness = _validate_freshness(payload.freshness)
            listing.freshness_label = freshness
            listing.freshness_score = FRESHNESS_TO_SCORE.get(freshness) if freshness else None
            changes["freshness"] = freshness

        if "price_original" in fields or "expected_price" in fields:
            value = payload.price_original if "price_original" in fields else payload.expected_price
            _validate_price_precision(value)
            listing.price_original = value
            changes["price_original"] = value
        if "price_unit" in fields and payload.price_unit is not None:
            listing.price_unit = _normalise_price_unit(payload.price_unit)
            changes["price_unit"] = listing.price_unit
        if "price_original" in fields or "expected_price" in fields or "price_unit" in fields:
            unit_price = _normalise_price_unit(listing.price_unit)
            listing.price_unit = unit_price
            listing.asking_price_per_kg = _price_per_kg(
                float(listing.price_original) if listing.price_original is not None else None,
                unit_price,
            )
            changes["asking_price_per_kg"] = listing.asking_price_per_kg

        if "harvest_date" in fields:
            listing.harvest_date = payload.harvest_date
            changes["harvest_date"] = payload.harvest_date
        if "available_from" in fields:
            listing.available_from = payload.available_from
            changes["available_from"] = payload.available_from
        if "available_until" in fields:
            listing.available_until = payload.available_until
            changes["available_until"] = payload.available_until

        if "state" in fields:
            listing.state = (payload.state or "").strip() or None
            changes["state"] = listing.state
        if "district" in fields:
            listing.district = (payload.district or "").strip() or None
            changes["district"] = listing.district
        if "village" in fields:
            listing.village = (payload.village or "").strip() or None
            changes["village"] = listing.village
        if "collection_location" in fields:
            listing.collection_location = (payload.collection_location or "").strip() or None
            changes["collection_location"] = listing.collection_location

        if "description" in fields:
            listing.notes = (payload.description or "").strip() or None
            changes["description"] = listing.notes

        if "quality_analysis_id" in fields:
            farmer = _farmer(db, user_id)
            assert farmer is not None
            _validate_quality(db, farmer, listing.crop_id, payload.quality_analysis_id)
            listing.quality_analysis_id = payload.quality_analysis_id
            changes["quality_analysis_id"] = payload.quality_analysis_id

        if "images" in fields and payload.images is not None:
            listing.image_paths = _dump_images(list(payload.images)[:MAX_IMAGES])
            changes["image_paths"] = len(payload.images or [])

        _validate_dates(
            listing.harvest_date,
            listing.available_from,
            listing.available_until,
            publishing=current == ListingStatus.PUBLISHED,
        )
        if listing.quantity_kg is None or float(listing.quantity_kg) <= 0:
            raise ValueError("Quantity must be greater than zero.")

        listing.version = int(listing.version or 1) + 1
        listing.updated_at = _now()
        _event(
            db,
            listing,
            "updated",
            from_status=current.value,
            to_status=current.value,
            actor=actor,
            changes=changes,
        )
        db.commit()
        db.refresh(listing)
        return listing

    # --------------------------------------------------------------- lifecycle --
    @staticmethod
    def publish(
        db: Session,
        user_id: int,
        listing_id: int,
        *,
        actor=None,
        version: Optional[int] = None,
        reason: Optional[str] = None,
    ) -> Optional[ProduceListing]:
        listing = ListingsService.get_mine(db, user_id, listing_id)
        if listing is None:
            return None
        current = listing.status if isinstance(listing.status, ListingStatus) else ListingStatus(str(listing.status))
        if current != ListingStatus.DRAFT:
            raise ValueError("Only a draft listing can be published.")
        if version is not None and int(version) != int(listing.version or 1):
            raise ListingConflictError("This listing was changed by another request. Reload it and try again.")
        if listing.quantity_kg is None or float(listing.quantity_kg) <= 0:
            raise ValueError("Cannot publish a listing with no available quantity.")
        _validate_crop(listing.crop_id)
        _validate_dates(
            listing.harvest_date,
            listing.available_from,
            listing.available_until,
            publishing=True,
        )
        if listing.price_original is not None:
            _validate_price_precision(float(listing.price_original))
        if listing.quality_analysis_id:
            farmer = _farmer(db, user_id)
            assert farmer is not None
            _validate_quality(db, farmer, listing.crop_id, listing.quality_analysis_id)

        listing.status = ListingStatus.PUBLISHED
        listing.published_at = _now()
        listing.withdrawn_at = None
        listing.expired_at = None
        if listing.available_from is None:
            listing.available_from = date.today()
        listing.version = int(listing.version or 1) + 1
        _event(
            db,
            listing,
            "published",
            from_status=current.value,
            to_status=ListingStatus.PUBLISHED.value,
            actor=actor,
            reason=reason,
        )
        db.commit()
        db.refresh(listing)
        return listing

    @staticmethod
    def withdraw(
        db: Session,
        user_id: int,
        listing_id: int,
        *,
        actor=None,
        version: Optional[int] = None,
        reason: Optional[str] = None,
    ) -> Optional[ProduceListing]:
        listing = ListingsService.get_mine(db, user_id, listing_id)
        if listing is None:
            return None
        current = listing.status if isinstance(listing.status, ListingStatus) else ListingStatus(str(listing.status))
        if current not in (ListingStatus.PUBLISHED, ListingStatus.ACTIVE, ListingStatus.PARTIALLY_AVAILABLE):
            raise ValueError(f"A {current.value} listing cannot be withdrawn.")
        if version is not None and int(version) != int(listing.version or 1):
            raise ListingConflictError("This listing was changed by another request. Reload it and try again.")
        listing.status = ListingStatus.WITHDRAWN
        listing.withdrawn_at = _now()
        listing.version = int(listing.version or 1) + 1
        _event(
            db,
            listing,
            "withdrawn",
            from_status=current.value,
            to_status=ListingStatus.WITHDRAWN.value,
            actor=actor,
            reason=reason,
        )
        db.commit()
        db.refresh(listing)
        return listing

    # ------------------------------------------------------- legacy transitions --
    @staticmethod
    def deactivate(db: Session, user_id: int, listing_id: int) -> Optional[ProduceListing]:
        listing = ListingsService.get_mine(db, user_id, listing_id)
        if listing is None:
            return None
        current = listing.status if isinstance(listing.status, ListingStatus) else ListingStatus(str(listing.status))
        if current == ListingStatus.SOLD:
            raise ValueError("Sold listings cannot be deactivated.")
        listing.status = ListingStatus.INACTIVE
        listing.version = int(listing.version or 1) + 1
        _event(
            db,
            listing,
            "deactivated",
            from_status=current.value,
            to_status=ListingStatus.INACTIVE.value,
        )
        db.commit()
        db.refresh(listing)
        return listing

    @staticmethod
    def activate(db: Session, user_id: int, listing_id: int) -> Optional[ProduceListing]:
        listing = ListingsService.get_mine(db, user_id, listing_id)
        if listing is None:
            return None
        current = listing.status if isinstance(listing.status, ListingStatus) else ListingStatus(str(listing.status))
        if listing.quantity_kg <= 0:
            raise ValueError("Cannot activate a listing with zero quantity.")
        if current == ListingStatus.SOLD:
            raise ValueError("Sold listings cannot be reactivated without correction.")
        if current == ListingStatus.EXPIRED:
            raise ValueError("Expired listings cannot be reactivated; extend the availability dates first.")
        listing.status = ListingStatus.ACTIVE
        listing.version = int(listing.version or 1) + 1
        _event(
            db,
            listing,
            "activated",
            from_status=current.value,
            to_status=ListingStatus.ACTIVE.value,
        )
        db.commit()
        db.refresh(listing)
        return listing

    @staticmethod
    def mark_sold(db: Session, user_id: int, listing_id: int) -> Optional[ProduceListing]:
        listing = ListingsService.get_mine(db, user_id, listing_id)
        if listing is None:
            return None
        current = listing.status if isinstance(listing.status, ListingStatus) else ListingStatus(str(listing.status))
        listing.status = ListingStatus.SOLD
        listing.version = int(listing.version or 1) + 1
        _event(
            db,
            listing,
            "marked_sold",
            from_status=current.value,
            to_status=ListingStatus.SOLD.value,
        )
        db.commit()
        db.refresh(listing)
        return listing

    # ------------------------------------------------------------------ images --
    @staticmethod
    def add_image(
        db: Session,
        user_id: int,
        listing_id: int,
        upload: UploadFile,
        *,
        actor=None,
    ) -> Optional[ProduceListing]:
        listing = ListingsService.get_mine(db, user_id, listing_id)
        if listing is None:
            return None
        current = listing.status if isinstance(listing.status, ListingStatus) else ListingStatus(str(listing.status))
        if current not in (ListingStatus.DRAFT, ListingStatus.PUBLISHED):
            raise ValueError("Images can only be added to draft or published listings.")
        paths = _parse_images(listing.image_paths)
        if len(paths) >= MAX_IMAGES:
            raise ValueError(f"A listing may have at most {MAX_IMAGES} images.")
        content_type = (upload.content_type or "").lower()
        if content_type not in settings.ALLOWED_IMAGE_TYPES:
            raise ValueError("Unsupported image type. Use JPEG, PNG, or WebP.")
        upload.file.seek(0, 2)
        size = upload.file.tell()
        upload.file.seek(0)
        if size <= 0:
            raise ValueError("The uploaded image is empty.")
        if size > settings.MAX_UPLOAD_BYTES:
            limit_mb = settings.MAX_UPLOAD_BYTES / (1024 * 1024)
            raise ValueError(f"Image exceeds the {limit_mb:g} MB upload limit.")

        farmer = _farmer(db, user_id)
        assert farmer is not None
        media_root = settings.MEDIA_DIR / "listings" / str(farmer.id)
        media_root.mkdir(parents=True, exist_ok=True)
        suffix = Path(upload.filename or "").suffix.lower() or ".jpg"
        dest = media_root / f"{listing.listing_code}-{secrets.token_hex(4)}{suffix}"
        with dest.open("wb") as handle:
            shutil.copyfileobj(upload.file, handle)
        try:
            relative = str(dest.relative_to(settings.BASE_DIR))
        except ValueError:
            relative = str(dest)

        paths.append(relative)
        listing.image_paths = _dump_images(paths)
        listing.version = int(listing.version or 1) + 1
        _event(
            db,
            listing,
            "image_added",
            actor=actor,
            changes={"image": relative, "count": len(paths)},
        )
        db.commit()
        db.refresh(listing)
        return listing

    @staticmethod
    def remove_image(
        db: Session,
        user_id: int,
        listing_id: int,
        index: int,
        *,
        actor=None,
    ) -> Optional[ProduceListing]:
        listing = ListingsService.get_mine(db, user_id, listing_id)
        if listing is None:
            return None
        current = listing.status if isinstance(listing.status, ListingStatus) else ListingStatus(str(listing.status))
        if current not in (ListingStatus.DRAFT, ListingStatus.PUBLISHED):
            raise ValueError("Images can only be removed from draft or published listings.")
        paths = _parse_images(listing.image_paths)
        if index < 0 or index >= len(paths):
            raise ValueError("Image not found.")
        removed = paths.pop(index)
        listing.image_paths = _dump_images(paths)
        listing.version = int(listing.version or 1) + 1
        _event(
            db,
            listing,
            "image_removed",
            actor=actor,
            changes={"image": removed, "count": len(paths)},
        )
        db.commit()
        db.refresh(listing)
        return listing

    # --------------------------------------------------------------- discovery --
    @staticmethod
    def _discovery_query(
        db: Session,
        *,
        crop_id: Optional[str] = None,
        variety: Optional[str] = None,
        grade: Optional[str] = None,
        freshness: Optional[str] = None,
        state: Optional[str] = None,
        district: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        min_qty: Optional[float] = None,
        search: Optional[str] = None,
    ):
        _expire_due(db)
        today = date.today()
        q = db.query(ProduceListing).filter(
            ProduceListing.status.in_(OPEN_LISTING_STATUSES),
            ProduceListing.quantity_kg > 0,
            (ProduceListing.available_from.is_(None)) | (ProduceListing.available_from <= today),
            (ProduceListing.available_until.is_(None)) | (ProduceListing.available_until >= today),
        )
        if crop_id:
            q = q.filter(ProduceListing.crop_id == crop_id)
        if variety:
            q = q.filter(ProduceListing.variety.ilike(f"%{variety}%"))
        if grade:
            q = q.filter(ProduceListing.grade == grade.upper())
        if freshness:
            q = q.filter(ProduceListing.freshness_label == freshness)
        if state:
            q = q.filter(ProduceListing.state.ilike(f"%{state}%"))
        if district:
            q = q.filter(ProduceListing.district.ilike(f"%{district}%"))
        if min_price is not None:
            q = q.filter(ProduceListing.asking_price_per_kg >= min_price)
        if max_price is not None:
            q = q.filter(ProduceListing.asking_price_per_kg <= max_price)
        if min_qty is not None:
            q = q.filter(ProduceListing.quantity_kg >= min_qty)
        if search:
            needle = f"%{search.strip()}%"
            q = q.filter(
                (ProduceListing.title.ilike(needle))
                | (ProduceListing.variety.ilike(needle))
                | (ProduceListing.notes.ilike(needle))
            )
        return q

    @staticmethod
    def list_for_buyers(
        db: Session,
        crop_id: Optional[str] = None,
        variety: Optional[str] = None,
        grade: Optional[str] = None,
        freshness: Optional[str] = None,
        state: Optional[str] = None,
        district: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        min_qty: Optional[float] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[int, List[ProduceListing]]:
        q = ListingsService._discovery_query(
            db,
            crop_id=crop_id,
            variety=variety,
            grade=grade,
            freshness=freshness,
            state=state,
            district=district,
            min_price=min_price,
            max_price=max_price,
            min_qty=min_qty,
        )
        total = q.count()
        items = (
            q.order_by(
                ProduceListing.published_at.desc().nullslast(),
                ProduceListing.created_at.desc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def list_public(
        db: Session,
        *,
        crop_id: Optional[str] = None,
        variety: Optional[str] = None,
        grade: Optional[str] = None,
        freshness: Optional[str] = None,
        state: Optional[str] = None,
        district: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        min_qty: Optional[float] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[int, List[ProduceListing]]:
        q = ListingsService._discovery_query(
            db,
            crop_id=crop_id,
            variety=variety,
            grade=grade,
            freshness=freshness,
            state=state,
            district=district,
            min_price=min_price,
            max_price=max_price,
            min_qty=min_qty,
            search=search,
        )
        total = q.count()
        items = (
            q.order_by(
                ProduceListing.published_at.desc().nullslast(),
                ProduceListing.created_at.desc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def get_public(db: Session, listing_id: int) -> Optional[ProduceListing]:
        _expire_due(db)
        today = date.today()
        return (
            db.query(ProduceListing)
            .filter(
                ProduceListing.id == listing_id,
                ProduceListing.status.in_(OPEN_LISTING_STATUSES),
                ProduceListing.quantity_kg > 0,
                (ProduceListing.available_from.is_(None)) | (ProduceListing.available_from <= today),
                (ProduceListing.available_until.is_(None)) | (ProduceListing.available_until >= today),
            )
            .first()
        )

    # ---------------------------------------------------------------- serialise --
    @staticmethod
    def _quality_out(analysis: Optional[QualityAnalysis]) -> Optional[ListingQualityOut]:
        if analysis is None:
            return None
        batch: Dict[str, Any] = {}
        try:
            payload = json.loads(analysis.payload_json or "{}")
            batch = (payload or {}).get("batch_summary", {}) or {}
        except Exception:
            batch = {}
        fresh_count = int(batch.get("fresh_count", 0) or 0)
        rotten_count = int(batch.get("rotten_count", 0) or 0)
        if fresh_count and fresh_count >= rotten_count:
            freshness = "fresh"
        elif rotten_count:
            freshness = "rotten"
        else:
            freshness = None
        recovery = batch.get("marketable_recovery_percentage")
        if recovery is None and analysis.freshness_index is not None:
            recovery = analysis.freshness_index
        return ListingQualityOut(
            analysis_id=analysis.id,
            analysis_code=analysis.analysis_code,
            crop_id=analysis.crop_id,
            status=_text(analysis.status) or "",
            source=_text(analysis.source) or "",
            grade=_text(analysis.batch_grade),
            freshness=freshness,
            detected_count=int(analysis.detection_count or 0),
            fresh_count=fresh_count,
            rotten_count=rotten_count,
            marketable_recovery_percentage=float(recovery) if recovery is not None else None,
            analysis_date=analysis.created_at.isoformat() if analysis.created_at else None,
            model_name=analysis.model_name,
            independently_verified=False,
            disclaimer=QUALITY_DISCLAIMER,
        )

    @staticmethod
    def _is_expired(listing: ProduceListing) -> bool:
        if _text(listing.status) == ListingStatus.EXPIRED.value:
            return True
        return bool(listing.available_until and listing.available_until < date.today())

    @staticmethod
    def to_out(listing: ProduceListing) -> ListingOut:
        return ListingOut(
            id=listing.id,
            listing_code=listing.listing_code,
            farmer_id=listing.farmer_id,
            title=listing.title,
            crop_id=listing.crop_id,
            variety=listing.variety,
            quantity_kg=float(listing.quantity_kg),
            quantity=float(listing.quantity_original) if listing.quantity_original is not None else None,
            unit=listing.unit or "kg",
            grade=_text(listing.grade),
            freshness_score=listing.freshness_score,
            freshness_label=listing.freshness_label,
            harvest_date=listing.harvest_date,
            available_from=listing.available_from,
            available_until=listing.available_until,
            state=listing.state,
            district=listing.district,
            village=listing.village,
            collection_location=listing.collection_location,
            asking_price_per_kg=float(listing.asking_price_per_kg)
            if listing.asking_price_per_kg is not None
            else None,
            price_original=float(listing.price_original) if listing.price_original is not None else None,
            price_unit=listing.price_unit or "INR_per_kg",
            status=_text(listing.status) or ListingStatus.DRAFT.value,
            notes=listing.notes,
            quality_analysis_id=listing.quality_analysis_id,
            quality=ListingsService._quality_out(listing.quality_analysis),
            image_paths=_parse_images(listing.image_paths),
            published_at=listing.published_at.isoformat() if listing.published_at else None,
            withdrawn_at=listing.withdrawn_at.isoformat() if listing.withdrawn_at else None,
            expired_at=listing.expired_at.isoformat() if listing.expired_at else None,
            version=int(listing.version or 1),
            is_expired=ListingsService._is_expired(listing),
            created_at=listing.created_at.isoformat() if listing.created_at else "",
            updated_at=listing.updated_at.isoformat() if listing.updated_at else "",
        )

    @staticmethod
    def to_public(listing: ProduceListing) -> PublicListingOut:
        today = date.today()
        available_now = (
            _text(listing.status) in OPEN_STATUS_VALUES
            and listing.quantity_kg is not None
            and float(listing.quantity_kg) > 0
            and (listing.available_from is None or listing.available_from <= today)
            and (listing.available_until is None or listing.available_until >= today)
        )
        return PublicListingOut(
            id=listing.id,
            listing_code=listing.listing_code,
            title=listing.title,
            crop_id=listing.crop_id,
            variety=listing.variety,
            quantity_kg=float(listing.quantity_kg),
            quantity=float(listing.quantity_original) if listing.quantity_original is not None else None,
            unit=listing.unit or "kg",
            grade=_text(listing.grade),
            freshness_label=listing.freshness_label,
            harvest_date=listing.harvest_date,
            available_from=listing.available_from,
            available_until=listing.available_until,
            state=listing.state,
            district=listing.district,
            village=listing.village,
            collection_location=listing.collection_location,
            asking_price_per_kg=float(listing.asking_price_per_kg)
            if listing.asking_price_per_kg is not None
            else None,
            price_original=float(listing.price_original) if listing.price_original is not None else None,
            price_unit=listing.price_unit or "INR_per_kg",
            status=_text(listing.status) or ListingStatus.DRAFT.value,
            notes=listing.notes,
            quality=ListingsService._quality_out(listing.quality_analysis),
            image_paths=_parse_images(listing.image_paths),
            published_at=listing.published_at.isoformat() if listing.published_at else None,
            available_now=available_now,
        )

    @staticmethod
    def to_event(event: ProduceListingEvent) -> ListingEventOut:
        return ListingEventOut(
            id=event.id,
            action=event.action,
            from_status=event.from_status,
            to_status=event.to_status,
            actor_user_id=event.actor_user_id,
            actor_role=event.actor_role,
            reason=event.reason,
            changes=event.changes,
            created_at=event.created_at.isoformat() if event.created_at else "",
        )
