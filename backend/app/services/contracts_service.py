"""Contract generation and two-party confirmation (Phase 3.2.2.3).

A contract is created only from an ``accepted`` buyer offer. Generation freezes the agreed
commercial terms and the descriptive context into snapshot columns, so later listing or profile
edits cannot silently rewrite an existing agreement. Both parties then confirm independently;
neither party can confirm on behalf of the other.
"""
from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.database.domain.agriculture import ProduceListing
from backend.app.database.domain.commerce import BuyerOffer, Contract, ProcurementRequest
from backend.app.database.domain.enums import ContractStatus, OfferStatus
from backend.app.database.domain.identity import BuyerProfile, FarmerProfile
from backend.app.database.models import CropModel
from backend.app.schemas.contracts import ContractGenerate, ContractListResponse, ContractOut

CONFIRMABLE_STATUSES = (ContractStatus.PENDING_CONFIRMATION, ContractStatus.PARTIALLY_CONFIRMED)
CANCELLABLE_STATUSES = (
    ContractStatus.GENERATED,
    ContractStatus.PENDING_CONFIRMATION,
    ContractStatus.PARTIALLY_CONFIRMED,
    ContractStatus.CONFIRMED,
    ContractStatus.DRAFT,
    ContractStatus.ACTIVE,
)

STATUS_LABELS = {
    "generated": "Generated",
    "pending_confirmation": "Pending confirmation",
    "partially_confirmed": "Partially confirmed",
    "confirmed": "Confirmed",
    "cancelled": "Cancelled",
    "draft": "Draft",
    "active": "Active",
    "in_transit": "In transit",
    "delivered": "Delivered",
    "settled": "Settled",
}


class ContractNotFoundError(LookupError):
    """Contract or source offer does not exist or is not visible to the authenticated actor."""


class ContractInvalidError(ValueError):
    """Lifecycle transition or business validation failed."""


class ContractExistsError(RuntimeError):
    """An accepted offer already has a contract; duplicates are refused."""

    def __init__(self, contract: Contract) -> None:
        super().__init__(f"A contract already exists for this accepted offer ({contract.contract_code}).")
        self.contract = contract


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _code() -> str:
    return f"CTR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"


def _status_text(value) -> str:
    return value.value if hasattr(value, "value") else str(value or "")


def _iso(value) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _money(value) -> float:
    return 0.0 if value is None else float(value)


def _buyer(db: Session, user_id: int) -> Optional[BuyerProfile]:
    return db.query(BuyerProfile).filter(BuyerProfile.user_id == user_id).first()


def _farmer(db: Session, user_id: int) -> Optional[FarmerProfile]:
    return db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()


def _scoped_offer(db: Session, offer_id: int, scope: str, user_id: int) -> BuyerOffer:
    query = db.query(BuyerOffer).join(
        ProcurementRequest, BuyerOffer.request_id == ProcurementRequest.id
    )
    if scope == "buyer":
        buyer = _buyer(db, user_id)
        if buyer is None:
            raise ContractNotFoundError("Offer not found.")
        query = query.filter(
            ProcurementRequest.buyer_id == buyer.id, BuyerOffer.buyer_id == buyer.id
        )
    else:
        farmer = _farmer(db, user_id)
        if farmer is None:
            raise ContractNotFoundError("Offer not found.")
        query = query.filter(ProcurementRequest.farmer_id == farmer.id)

    offer = query.filter(BuyerOffer.id == offer_id).first()
    if offer is None:
        raise ContractNotFoundError("Offer not found.")
    return offer


def _scoped_contract(db: Session, contract_id: int, scope: str, user_id: int) -> Contract:
    query = db.query(Contract)
    if scope == "buyer":
        buyer = _buyer(db, user_id)
        if buyer is None:
            raise ContractNotFoundError("Contract not found.")
        query = query.filter(Contract.buyer_id == buyer.id)
    else:
        farmer = _farmer(db, user_id)
        if farmer is None:
            raise ContractNotFoundError("Contract not found.")
        query = query.filter(Contract.farmer_id == farmer.id)

    contract = query.filter(Contract.id == contract_id).first()
    if contract is None:
        raise ContractNotFoundError("Contract not found.")
    return contract


def _listing(db: Session, request: ProcurementRequest) -> Optional[ProduceListing]:
    if request.listing_id is None:
        return None
    return db.query(ProduceListing).filter(ProduceListing.id == request.listing_id).first()


def _list_query(db: Session, scope: str, user_id: int, status: Optional[str]):
    query = db.query(Contract)
    if scope == "buyer":
        buyer = _buyer(db, user_id)
        if buyer is None:
            return None
        query = query.filter(Contract.buyer_id == buyer.id)
    else:
        farmer = _farmer(db, user_id)
        if farmer is None:
            return None
        query = query.filter(Contract.farmer_id == farmer.id)

    if status:
        wanted = status.strip().lower()
        if wanted in STATUS_LABELS:
            query = query.filter(Contract.status == wanted)
    return query


class ContractService:
    """Contract lifecycle: generate from an accepted offer, confirm, cancel, export."""

    # ------------------------------------------------------------------ reads --

    @staticmethod
    def list_mine(
        db: Session,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
    ) -> Tuple[int, List[Contract]]:
        query = _list_query(db, "buyer", user_id, status)
        if query is None:
            return 0, []
        total = query.count()
        items = (
            query.order_by(Contract.created_at.desc(), Contract.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def list_incoming(
        db: Session,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
    ) -> Tuple[int, List[Contract]]:
        query = _list_query(db, "farmer", user_id, status)
        if query is None:
            return 0, []
        total = query.count()
        items = (
            query.order_by(Contract.created_at.desc(), Contract.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def get_mine(db: Session, user_id: int, contract_id: int) -> Contract:
        return _scoped_contract(db, contract_id, "buyer", user_id)

    @staticmethod
    def get_incoming(db: Session, user_id: int, contract_id: int) -> Contract:
        return _scoped_contract(db, contract_id, "farmer", user_id)

    # ------------------------------------------------------------- generation --

    @staticmethod
    def generate_from_offer(
        db: Session,
        user_id: int,
        offer_id: int,
        scope: str,
        payload: Optional[ContractGenerate] = None,
    ) -> Contract:
        offer = _scoped_offer(db, offer_id, scope, user_id)
        if _status_text(offer.status) != OfferStatus.ACCEPTED.value:
            raise ContractInvalidError(
                "Only an accepted offer can be turned into a contract. "
                "Pending, countered, declined and withdrawn offers cannot be used."
            )

        existing = db.query(Contract).filter(Contract.offer_id == offer.id).first()
        if existing is not None:
            raise ContractExistsError(existing)

        request = offer.request
        if request is None:
            raise ContractInvalidError("The linked procurement request is no longer available.")

        listing = _listing(db, request)
        buyer = db.query(BuyerProfile).filter(BuyerProfile.id == offer.buyer_id).first()
        farmer = db.query(FarmerProfile).filter(FarmerProfile.id == request.farmer_id).first()
        crop = db.query(CropModel).filter(CropModel.crop_id == request.crop_id).first()

        grade = None
        if listing is not None and listing.grade is not None:
            grade = listing.grade
        elif request.required_grade is not None:
            grade = request.required_grade

        terms: List[str] = []
        if offer.delivery_terms:
            terms.append(str(offer.delivery_terms).strip())
        if offer.pickup_arranged:
            terms.append("Buyer arranges pickup.")

        contract = Contract(
            contract_code=_code(),
            request_id=request.id,
            offer_id=offer.id,
            farmer_id=request.farmer_id,
            buyer_id=offer.buyer_id,
            industry_id=offer.industry_id,
            crop_id=request.crop_id,
            quantity_kg=float(offer.quantity_kg),
            grade=grade,
            agreed_price_per_kg=float(offer.offered_price_per_kg),
            gross_amount=round(float(offer.offered_price_per_kg) * float(offer.quantity_kg), 2),
            terms="\n".join(part for part in terms if part) or None,
            status=ContractStatus.PENDING_CONFIRMATION,
            notes=(payload.note.strip() if payload and payload.note and payload.note.strip() else None),
            crop_name=crop.common_name if crop is not None else request.crop_id,
            variety=listing.variety if listing is not None else None,
            unit=(listing.unit if listing is not None and listing.unit else "kg"),
            freshness_label=listing.freshness_label if listing is not None else None,
            freshness_score=(
                float(listing.freshness_score)
                if listing is not None and listing.freshness_score is not None
                else None
            ),
            delivery_location=request.delivery_location,
            delivery_window=request.delivery_window,
            delivery_date=request.delivery_date,
            listing_code=listing.listing_code if listing is not None else None,
            request_code=request.request_code,
            offer_code=offer.offer_code,
            buyer_organization=buyer.organization_name if buyer is not None else None,
            farmer_name=(
                farmer.user.full_name
                if farmer is not None and getattr(farmer, "user", None) is not None
                else None
            ),
        )
        db.add(contract)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            existing = db.query(Contract).filter(Contract.offer_id == offer.id).first()
            if existing is not None:
                raise ContractExistsError(existing) from exc
            raise ContractInvalidError("The contract could not be generated. Please retry.") from exc
        db.refresh(contract)
        return contract

    # ------------------------------------------------------------ transitions --

    @staticmethod
    def confirm(db: Session, user_id: int, contract_id: int, scope: str) -> Contract:
        contract = _scoped_contract(db, contract_id, scope, user_id)
        status = _status_text(contract.status)

        if status == ContractStatus.CANCELLED.value:
            raise ContractInvalidError("A cancelled contract cannot be confirmed.")
        if status == ContractStatus.CONFIRMED.value:
            return contract
        if status not in {item.value for item in CONFIRMABLE_STATUSES}:
            raise ContractInvalidError("This contract is not awaiting confirmation.")

        now = _now()
        if scope == "buyer":
            if contract.buyer_confirmed_at is not None:
                return contract
            contract.buyer_confirmed_at = now
            contract.buyer_confirmed_by_user_id = user_id
        else:
            if contract.farmer_confirmed_at is not None:
                return contract
            contract.farmer_confirmed_at = now
            contract.farmer_confirmed_by_user_id = user_id

        if contract.buyer_confirmed_at is not None and contract.farmer_confirmed_at is not None:
            contract.status = ContractStatus.CONFIRMED
            contract.signed_at = now
        else:
            contract.status = ContractStatus.PARTIALLY_CONFIRMED

        db.commit()
        db.refresh(contract)
        return contract

    @staticmethod
    def cancel(db: Session, user_id: int, contract_id: int, scope: str, reason: str) -> Contract:
        contract = _scoped_contract(db, contract_id, scope, user_id)
        status = _status_text(contract.status)
        if status == ContractStatus.CANCELLED.value:
            raise ContractInvalidError("This contract is already cancelled.")
        if status not in {item.value for item in CANCELLABLE_STATUSES}:
            raise ContractInvalidError("This contract can no longer be cancelled.")

        cleaned = (reason or "").strip()
        if not cleaned:
            raise ContractInvalidError("A cancellation reason is required.")

        contract.status = ContractStatus.CANCELLED
        contract.cancelled_at = _now()
        contract.cancelled_by_user_id = user_id
        contract.cancelled_by_role = scope
        contract.cancellation_reason = cleaned[:500]
        db.commit()
        db.refresh(contract)
        return contract

    # ------------------------------------------------------------- serialising --

    @staticmethod
    def to_out(contract: Contract) -> ContractOut:
        return ContractOut(
            id=contract.id,
            contract_code=contract.contract_code,
            request_id=contract.request_id,
            request_code=contract.request_code,
            offer_id=contract.offer_id,
            offer_code=contract.offer_code,
            buyer_id=contract.buyer_id,
            buyer_organization=contract.buyer_organization,
            farmer_id=contract.farmer_id,
            farmer_name=contract.farmer_name,
            crop_id=contract.crop_id,
            crop_name=contract.crop_name,
            variety=contract.variety,
            grade=_status_text(contract.grade) or None,
            freshness_label=contract.freshness_label,
            freshness_score=(
                float(contract.freshness_score) if contract.freshness_score is not None else None
            ),
            quantity_kg=_money(contract.quantity_kg),
            unit=contract.unit or "kg",
            agreed_price_per_kg=_money(contract.agreed_price_per_kg),
            gross_amount=_money(contract.gross_amount),
            delivery_location=contract.delivery_location,
            delivery_window=contract.delivery_window,
            delivery_date=_iso(contract.delivery_date),
            terms=contract.terms,
            notes=contract.notes,
            status=_status_text(contract.status),
            buyer_confirmed=contract.buyer_confirmed_at is not None,
            farmer_confirmed=contract.farmer_confirmed_at is not None,
            buyer_confirmed_at=_iso(contract.buyer_confirmed_at),
            farmer_confirmed_at=_iso(contract.farmer_confirmed_at),
            cancelled_at=_iso(contract.cancelled_at),
            cancelled_by_role=contract.cancelled_by_role,
            cancellation_reason=contract.cancellation_reason,
            signed_at=_iso(contract.signed_at),
            created_at=_iso(contract.created_at) or "",
            updated_at=_iso(contract.updated_at) or "",
        )

    @staticmethod
    def to_list_response(
        total: int, page: int, page_size: int, items: List[Contract]
    ) -> ContractListResponse:
        return ContractListResponse(
            total=total,
            page=page,
            page_size=page_size,
            items=[ContractService.to_out(item) for item in items],
        )

    # --------------------------------------------------------------------- pdf --

    @staticmethod
    def build_pdf(contract: Contract) -> bytes:
        """Render the frozen snapshot as a printable PDF (no live joins)."""
        from io import BytesIO
        from xml.sax.saxutils import escape

        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        data = ContractService.to_out(contract)
        label = STATUS_LABELS.get(data.status, data.status.replace("_", " ").title())

        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
            title=f"Contract {data.contract_code}",
            author="ANVAYA NOVA",
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ContractTitle", parent=styles["Title"], fontSize=18, textColor=colors.HexColor("#0B3D23")
        )
        heading_style = ParagraphStyle(
            "ContractHeading",
            parent=styles["Heading3"],
            fontSize=11,
            textColor=colors.HexColor("#0B3D23"),
            spaceBefore=10,
            spaceAfter=4,
        )
        body_style = ParagraphStyle("ContractBody", parent=styles["BodyText"], fontSize=9.5, leading=13)
        small_style = ParagraphStyle(
            "ContractSmall", parent=body_style, fontSize=8, textColor=colors.HexColor("#4F7360")
        )

        def rows(pairs):
            return [
                [Paragraph(f"<b>{escape(str(key))}</b>", body_style), Paragraph(escape(str(value)), body_style)]
                for key, value in pairs
            ]

        def table(pairs):
            tbl = Table(rows(pairs), colWidths=[52 * mm, 122 * mm])
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F7F3")),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D6E5DB")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            return tbl

        story = [
            Paragraph("ANVAYA NOVA — Agricultural Contract", title_style),
            Paragraph(
                f"{escape(data.contract_code)} &nbsp;·&nbsp; Status: <b>{escape(label)}</b>", body_style
            ),
            Spacer(1, 6),
            Paragraph("Parties", heading_style),
            table(
                [
                    ("Buyer", data.buyer_organization or f"Buyer #{data.buyer_id}"),
                    ("Farmer", data.farmer_name or f"Farmer #{data.farmer_id}"),
                ]
            ),
            Paragraph("Frozen commercial terms", heading_style),
            table(
                [
                    ("Procurement request", data.request_code or data.request_id or "—"),
                    ("Accepted offer", data.offer_code or data.offer_id or "—"),
                    ("Crop", data.crop_name or data.crop_id),
                    ("Variety", data.variety or "—"),
                    ("Agreed grade", data.grade or "—"),
                    (
                        "Freshness",
                        f"{data.freshness_label or '—'}"
                        + (f" ({data.freshness_score:g}/100)" if data.freshness_score is not None else ""),
                    ),
                    (
                        "Quantity",
                        f"{data.quantity_kg:g} {data.unit or 'kg'}",
                    ),
                    ("Agreed price", f"Rs. {data.agreed_price_per_kg:,.2f} per {data.unit or 'kg'}"),
                    ("Total contract value", f"Rs. {data.gross_amount:,.2f}"),
                ]
            ),
            Paragraph("Delivery", heading_style),
            table(
                [
                    ("Location", data.delivery_location or "—"),
                    ("Window", data.delivery_window or "—"),
                    ("Date", data.delivery_date or "—"),
                ]
            ),
            Paragraph("Additional agreed terms", heading_style),
            Paragraph(escape(data.terms or "None recorded.").replace("\n", "<br/>"), body_style),
            Paragraph("Confirmations", heading_style),
            table(
                [
                    (
                        "Buyer",
                        (
                            f"Confirmed {data.buyer_confirmed_at}"
                            if data.buyer_confirmed_at
                            else "Not confirmed yet"
                        ),
                    ),
                    (
                        "Farmer",
                        (
                            f"Confirmed {data.farmer_confirmed_at}"
                            if data.farmer_confirmed_at
                            else "Not confirmed yet"
                        ),
                    ),
                ]
            ),
        ]

        if data.status == "cancelled":
            story += [
                Paragraph("Cancellation", heading_style),
                table(
                    [
                        ("Cancelled at", data.cancelled_at or "—"),
                        ("Cancelled by", (data.cancelled_by_role or "—").title()),
                        ("Reason", data.cancellation_reason or "—"),
                    ]
                ),
            ]

        story += [
            Spacer(1, 10),
            Paragraph(
                "This document is a snapshot of the terms agreed when the accepted offer was converted "
                "into a contract. Later listing, profile or price changes do not alter it. Any amendment "
                "requires a separate workflow that preserves this original agreement.",
                small_style,
            ),
            Spacer(1, 3),
            Paragraph(f"Generated at {escape(data.created_at)}", small_style),
        ]

        doc.build(story)
        return buffer.getvalue()
