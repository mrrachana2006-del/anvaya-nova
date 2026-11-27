"""Delivery lifecycle service (Phase 3.2.2.4).

A delivery is created only from a contract whose status is ``confirmed``. Deliveries carry their own
scheduled quantity so a single contract can be delivered in several partial shipments; the sum of the
accepted delivery quantities may never exceed the frozen contract quantity.

Status transitions are guarded, idempotent where the workflow allows it, and every transition is written
to the shared audit trail for status history.
"""
from __future__ import annotations

import sqlalchemy as sa

import secrets
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy.orm import Session

from backend.app.database.domain.commerce import Contract, Delivery
from backend.app.database.domain.enums import DeliveryStatus
from backend.app.database.domain.identity import BuyerProfile, FarmerProfile
from backend.app.schemas.deliveries import (
    DeliveryAcknowledge,
    DeliveryCreate,
    DeliveryDispatch,
    DeliveryOut,
    DeliverySchedule,
)

# Statuses a delivery may leave before it is cancelled or fully settled.
ACTIVE_STATUSES = (
    DeliveryStatus.SCHEDULED,
    DeliveryStatus.READY_FOR_DISPATCH,
    DeliveryStatus.DISPATCHED,
    DeliveryStatus.IN_TRANSIT,
    DeliveryStatus.PARTIALLY_RECEIVED,
)
TERMINAL_STATUSES = (DeliveryStatus.DELIVERED, DeliveryStatus.REJECTED, DeliveryStatus.CANCELLED)


class DeliveryNotFoundError(LookupError):
    """Delivery or source contract does not exist or is not visible to the actor."""


class DeliveryInvalidError(ValueError):
    """Lifecycle transition or business validation failed."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _status_text(value) -> str:
    return value.value if hasattr(value, "value") else str(value or "")


def _iso(value) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def _delivery_code() -> str:
    return f"DLV-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"


def _farmer(db: Session, user_id: int) -> Optional[FarmerProfile]:
    return db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()


def _buyer(db: Session, user_id: int) -> Optional[BuyerProfile]:
    return db.query(BuyerProfile).filter(BuyerProfile.user_id == user_id).first()


def _contract(db: Session, contract_id: int) -> Optional[Contract]:
    return db.query(Contract).filter(Contract.id == contract_id).first()


def _delivery_query_for_farmer(db: Session, user_id: int):
    farmer = _farmer(db, user_id)
    if farmer is None:
        return None
    return db.query(Delivery).join(Contract, Delivery.contract_id == Contract.id).filter(
        Contract.farmer_id == farmer.id
    )


def _delivery_query_for_buyer(db: Session, user_id: int):
    buyer = _buyer(db, user_id)
    if buyer is None:
        return None
    return db.query(Delivery).join(Contract, Delivery.contract_id == Contract.id).filter(
        Contract.buyer_id == buyer.id
    )


class DeliveryService:
    """Delivery lifecycle: create from confirmed contract, schedule, dispatch, transit, acknowledge, cancel."""

    # --------------------------------------------------------------------- reads

    @staticmethod
    def list_mine(db: Session, user_id: int, page: int = 1, page_size: int = 20, status: Optional[str] = None):
        query = _delivery_query_for_farmer(db, user_id)
        if query is None:
            return 0, []
        if status:
            wanted = status.strip().lower()
            if wanted in {item.value for item in DeliveryStatus}:
                query = query.filter(Delivery.status == wanted)
        total = query.count()
        items = (
            query.order_by(Delivery.created_at.desc(), Delivery.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def list_incoming(db: Session, user_id: int, page: int = 1, page_size: int = 20, status: Optional[str] = None):
        query = _delivery_query_for_buyer(db, user_id)
        if query is None:
            return 0, []
        if status:
            wanted = status.strip().lower()
            if wanted in {item.value for item in DeliveryStatus}:
                query = query.filter(Delivery.status == wanted)
        total = query.count()
        items = (
            query.order_by(Delivery.created_at.desc(), Delivery.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return total, items

    @staticmethod
    def get_mine(db: Session, user_id: int, delivery_id: int) -> Delivery:
        farmer = _farmer(db, user_id)
        if farmer is None:
            raise DeliveryNotFoundError("Delivery not found.")
        delivery = _delivery_query_for_farmer(db, user_id).filter(Delivery.id == delivery_id).first()
        if delivery is None:
            raise DeliveryNotFoundError("Delivery not found.")
        return delivery

    @staticmethod
    def get_incoming(db: Session, user_id: int, delivery_id: int) -> Delivery:
        buyer = _buyer(db, user_id)
        if buyer is None:
            raise DeliveryNotFoundError("Delivery not found.")
        delivery = _delivery_query_for_buyer(db, user_id).filter(Delivery.id == delivery_id).first()
        if delivery is None:
            raise DeliveryNotFoundError("Delivery not found.")
        return delivery

    # ------------------------------------------------------------------ create

    @staticmethod
    def create(db: Session, user_id: int, payload: DeliveryCreate) -> Delivery:
        # Serialize concurrent writers. SQLite needs BEGIN IMMEDIATE to acquire a write lock
        # up front (before any read), so the whole check-and-insert runs under one lock;
        # PostgreSQL relies on row-level locks via with_for_update().
        if db.bind is not None and db.bind.dialect.name == "sqlite":
            db.execute(sa.text("BEGIN IMMEDIATE"))

        farmer = _farmer(db, user_id)
        if farmer is None:
            raise DeliveryNotFoundError("Delivery not found.")
        contract = db.query(Contract).filter(Contract.id == payload.contract_id).with_for_update().first()
        if contract is None:
            raise DeliveryNotFoundError("Contract not found.")
        if _status_text(contract.status) != "confirmed":
            raise DeliveryInvalidError("Deliveries can only be created from contracts that are confirmed.")

        if contract.farmer_id is None or int(contract.farmer_id) != int(farmer.id):
            raise DeliveryNotFoundError("Delivery not found.")

        quantity = float(payload.quantity_kg) if payload.quantity_kg is not None else float(contract.quantity_kg or 0)
        if quantity <= 0:
            raise DeliveryInvalidError("A delivery quantity is required.")
        if quantity > float(contract.quantity_kg or 0):
            raise DeliveryInvalidError("Delivery quantity cannot exceed the confirmed contract quantity.")

        open_total = (
            db.query(Delivery.quantity_kg)
            .join(Contract, Delivery.contract_id == Contract.id)
            .filter(
                Delivery.contract_id == contract.id,
                Delivery.status.notin_([DeliveryStatus.CANCELLED.value]),
            )
            .all()
        )
        allocated = sum(float(row[0]) or 0 for row in open_total) + quantity
        if allocated > float(contract.quantity_kg or 0):
            raise DeliveryInvalidError("Delivery quantity would exceed the confirmed contract quantity.")

        delivery = Delivery(
            delivery_code=_delivery_code(),
            contract_id=contract.id,
            quantity_kg=quantity,
            scheduled_date=payload.scheduled_date,
            expected_arrival_date=payload.expected_arrival_date,
            status=DeliveryStatus.SCHEDULED,
            vehicle_number=payload.vehicle_number,
            driver_name=payload.driver_name,
            transport_reference=payload.transport_reference,
            notes=payload.farmer_notes,
            buyer_notes=None,
        )
        db.add(delivery)
        db.commit()
        db.refresh(delivery)
        return delivery

    # -------------------------------------------------------------- transitions

    @staticmethod
    def schedule(db: Session, user_id: int, delivery_id: int, payload: DeliverySchedule) -> Delivery:
        delivery = DeliveryService.get_mine(db, user_id, delivery_id)
        if _status_text(delivery.status) != DeliveryStatus.SCHEDULED.value:
            raise DeliveryInvalidError("Only a scheduled delivery can be rescheduled.")
        delivery._previous_status = _status_text(delivery.status)
        delivery.scheduled_date = payload.scheduled_date or delivery.scheduled_date
        delivery.expected_arrival_date = payload.expected_arrival_date or delivery.expected_arrival_date
        delivery.transport_reference = payload.transport_reference or delivery.transport_reference
        delivery.vehicle_number = payload.vehicle_number or delivery.vehicle_number
        delivery.driver_name = payload.driver_name or delivery.driver_name
        delivery.quantity_kg = payload.quantity_kg or delivery.quantity_kg
        db.commit()
        db.refresh(delivery)
        return delivery

    @staticmethod
    def ready(db: Session, user_id: int, delivery_id: int) -> Delivery:
        delivery = DeliveryService.get_mine(db, user_id, delivery_id)
        if _status_text(delivery.status) != DeliveryStatus.SCHEDULED.value:
            raise DeliveryInvalidError("Only a scheduled delivery can be marked ready for dispatch.")
        delivery._previous_status = _status_text(delivery.status)
        delivery.status = DeliveryStatus.READY_FOR_DISPATCH
        db.commit()
        db.refresh(delivery)
        return delivery

    @staticmethod
    def dispatch(db: Session, user_id: int, delivery_id: int, payload: DeliveryDispatch) -> Delivery:
        delivery = DeliveryService.get_mine(db, user_id, delivery_id)
        if _status_text(delivery.status) != DeliveryStatus.READY_FOR_DISPATCH.value:
            raise DeliveryInvalidError("Only a ready delivery can be dispatched.")
        delivery._previous_status = _status_text(delivery.status)
        delivery.status = DeliveryStatus.DISPATCHED
        delivery.dispatched_at = _now()
        delivery.vehicle_number = payload.vehicle_number or delivery.vehicle_number
        delivery.driver_name = payload.driver_name or delivery.driver_name
        delivery.transport_reference = payload.transport_reference or delivery.transport_reference
        if payload.dispatch_evidence_path is not None:
            raise DeliveryInvalidError(
                "Evidence upload is not supported in this phase; evidence paths are server-managed."
            )
        delivery.dispatch_evidence_path = delivery.dispatch_evidence_path
        delivery.notes = payload.farmer_notes or delivery.notes
        db.commit()
        db.refresh(delivery)
        return delivery

    @staticmethod
    def transit(db: Session, user_id: int, delivery_id: int) -> Delivery:
        delivery = DeliveryService.get_mine(db, user_id, delivery_id)
        if _status_text(delivery.status) != DeliveryStatus.DISPATCHED.value:
            raise DeliveryInvalidError("Only a dispatched delivery can be marked in transit.")
        delivery._previous_status = _status_text(delivery.status)
        delivery.status = DeliveryStatus.IN_TRANSIT
        db.commit()
        db.refresh(delivery)
        return delivery

    @staticmethod
    def cancel(db: Session, user_id: int, delivery_id: int, reason: str) -> Delivery:
        delivery = DeliveryService.get_mine(db, user_id, delivery_id)
        status_value = _status_text(delivery.status)
        if status_value in {DeliveryStatus.DELIVERED.value, DeliveryStatus.REJECTED.value, DeliveryStatus.CANCELLED.value}:
            raise DeliveryInvalidError("This delivery is already terminal and cannot be cancelled.")
        delivery._previous_status = status_value
        delivery.status = DeliveryStatus.CANCELLED
        delivery.notes = reason
        db.commit()
        db.refresh(delivery)
        return delivery

    @staticmethod
    def acknowledge(db: Session, user_id: int, delivery_id: int, payload: DeliveryAcknowledge) -> Delivery:
        delivery = DeliveryService.get_incoming(db, user_id, delivery_id)
        status_value = _status_text(delivery.status)
        if status_value in {DeliveryStatus.DELIVERED.value, DeliveryStatus.REJECTED.value, DeliveryStatus.CANCELLED.value}:
            raise DeliveryInvalidError("This delivery has already been settled and cannot be acknowledged again.")
        if status_value not in {DeliveryStatus.IN_TRANSIT.value, DeliveryStatus.PARTIALLY_RECEIVED.value}:
            raise DeliveryInvalidError("Only a dispatched delivery that is in transit can be acknowledged.")

        delivery._previous_status = status_value

        dispatched_qty = float(delivery.quantity_kg or delivery.contract.quantity_kg or 0)
        received = float(payload.received_kg)
        rejected = float(payload.rejected_kg)
        if rejected < 0 or received < 0:
            raise DeliveryInvalidError("Received and rejected quantities cannot be negative.")
        if received + rejected > dispatched_qty:
            raise DeliveryInvalidError("Received plus rejected quantity cannot exceed the dispatched quantity.")

        if payload.receipt_evidence_path is not None:
            raise DeliveryInvalidError(
                "Evidence upload is not supported in this phase; evidence paths are server-managed."
            )

        from backend.app.database.domain.commerce import DeliveryAcknowledgement

        prior_count = (
            db.query(DeliveryAcknowledgement)
            .filter(DeliveryAcknowledgement.delivery_id == delivery.id)
            .count()
        )
        is_correction = prior_count > 0

        ack_row = DeliveryAcknowledgement(
            delivery_id=delivery.id,
            received_kg=received,
            rejected_kg=rejected,
            buyer_notes=payload.buyer_notes,
            receipt_evidence_path=None,
            verified_grade=payload.verified_grade,
            actor_user_id=user_id,
            actor_role="buyer",
            is_correction=is_correction,
        )
        db.add(ack_row)

        # Latest valid acknowledgement becomes the current delivery summary.
        delivery.received_at = _now()
        delivery.net_received_kg = received
        delivery.buyer_notes = payload.buyer_notes
        delivery.verified_grade = payload.verified_grade

        if received > 0 and received + rejected >= dispatched_qty:
            delivery.status = DeliveryStatus.DELIVERED
        elif received > 0 and received < dispatched_qty:
            delivery.status = DeliveryStatus.PARTIALLY_RECEIVED
        elif received <= 0 and rejected >= dispatched_qty:
            delivery.status = DeliveryStatus.REJECTED
        else:
            raise DeliveryInvalidError("Received quantity must be greater than zero for an acknowledgement.")

        db.commit()
        db.refresh(delivery)
        return delivery

    # ---------------------------------------------------------------- history

    @staticmethod
    def get(db: Session, user_id: int, delivery_id: int) -> Delivery:
        """Return a delivery visible to either the farmer or the buyer involved."""
        delivery = db.query(Delivery).filter(Delivery.id == delivery_id).first()
        if delivery is None:
            raise DeliveryNotFoundError("Delivery not found.")
        contract = delivery.contract
        if contract is None:
            raise DeliveryNotFoundError("Delivery not found.")
        farmer = _farmer(db, user_id)
        buyer = _buyer(db, user_id)
        allowed = False
        if farmer is not None and contract.farmer_id is not None and int(contract.farmer_id) == int(farmer.id):
            allowed = True
        if buyer is not None and contract.buyer_id is not None and int(contract.buyer_id) == int(buyer.id):
            allowed = True
        if not allowed:
            raise DeliveryNotFoundError("Delivery not found.")
        return delivery

    @staticmethod
    def acknowledgements(db: Session, user_id: int, delivery_id: int) -> List[dict]:
        delivery = DeliveryService.get(db, user_id, delivery_id)
        from backend.app.database.domain.commerce import DeliveryAcknowledgement

        rows = (
            db.query(DeliveryAcknowledgement)
            .filter(DeliveryAcknowledgement.delivery_id == delivery.id)
            .order_by(DeliveryAcknowledgement.created_at.asc(), DeliveryAcknowledgement.id.asc())
            .all()
        )
        result = []
        for row in rows:
            result.append(
                {
                    "id": row.id,
                    "delivery_id": delivery.id,
                    "received_kg": float(row.received_kg) if row.received_kg is not None else 0.0,
                    "rejected_kg": float(row.rejected_kg) if row.rejected_kg is not None else 0.0,
                    "buyer_notes": row.buyer_notes,
                    "receipt_evidence_path": row.receipt_evidence_path,
                    "verified_grade": row.verified_grade,
                    "actor_user_id": row.actor_user_id,
                    "actor_role": row.actor_role,
                    "is_correction": bool(row.is_correction),
                    "created_at": _iso(row.created_at) or "",
                }
            )
        return result

    @staticmethod
    def history(db: Session, user_id: int, delivery_id: int) -> dict:
        delivery = DeliveryService.get(db, user_id, delivery_id)
        from backend.app.database.domain.platform import AuditLog

        logs = (
            db.query(AuditLog)
            .filter(AuditLog.entity_type == "delivery", AuditLog.entity_id == str(delivery.id))
            .order_by(AuditLog.created_at.asc(), AuditLog.id.asc())
            .all()
        )
        entries = []
        for log in logs:
            metadata = {}
            if log.metadata_json:
                try:
                    import json

                    metadata = json.loads(log.metadata_json) or {}
                except Exception:
                    metadata = {}
            entries.append(
                {
                    "delivery_id": delivery.id,
                    "action": log.action,
                    "status": metadata.get("status") or metadata.get("new_status"),
                    "previous_status": metadata.get("previous_status") or metadata.get("from_status"),
                    "actor_user_id": log.user_id,
                    "actor_role": log.actor_role,
                    "created_at": _iso(log.created_at) or "",
                }
            )
        acks = DeliveryService.acknowledgements(db, user_id, delivery_id)
        return {"entries": entries, "acknowledgements": acks}

    # ----------------------------------------------------------------- serialising

    @staticmethod
    def build_receipt(delivery: Delivery) -> bytes:
        """Render the frozen delivery + contract context as a printable receipt (ReportLab)."""
        from io import BytesIO
        from xml.sax.saxutils import escape

        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        contract = delivery.contract
        data_status = _status_text(delivery.status)
        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
            title=f"Delivery Receipt {delivery.delivery_code or delivery.id}",
            author="ANVAYA NOVA",
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("DTitle", parent=styles["Title"], fontSize=18, textColor=colors.HexColor("#0B3D23"))
        heading_style = ParagraphStyle("DHeading", parent=styles["Heading3"], fontSize=11, textColor=colors.HexColor("#0B3D23"), spaceBefore=10, spaceAfter=4)
        body_style = ParagraphStyle("DBody", parent=styles["BodyText"], fontSize=9.5, leading=13)
        small_style = ParagraphStyle("DSmall", parent=body_style, fontSize=8, textColor=colors.HexColor("#4F7360"))

        def rows(pairs):
            return [
                [Paragraph(str(key), body_style), Paragraph(str(value), body_style)]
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
            Paragraph("ANVAYA NOVA — Agricultural Delivery Receipt", title_style),
            Paragraph(f"{delivery.delivery_code or str(delivery.id)} &nbsp;·&nbsp; Status: {data_status}", body_style),
            Spacer(1, 6),
            Paragraph("Parties", heading_style),
            table(
                [
                    ("Buyer", contract.buyer_organization or (f"Buyer #{delivery.contract_id}" if contract is None else "Buyer")),
                    ("Farmer", contract.farmer_name or (f"Farmer #{delivery.contract_id}" if contract is None else "Farmer")),
                ]
            ),
            Paragraph("Frozen delivery terms", heading_style),
            table(
                [
                    ("Contract", contract.contract_code or str(delivery.contract_id)),
                    ("Crop", contract.crop_name or (contract.crop_id if contract is not None else "")),
                    ("Variety", contract.variety or "—"),
                    ("Agreed grade", str(contract.grade.value) if contract is not None and contract.grade is not None else "—"),
                    ("Quantity", f"{float(delivery.quantity_kg or contract.quantity_kg or 0):g} kg"),
                    ("Agreed price", f"Rs. {float(contract.agreed_price_per_kg or 0):,.2f}"),
                    ("Gross amount", f"Rs. {float(contract.gross_amount or 0):,.2f}"),
                ]
            ),
            Paragraph("Dispatch", heading_style),
            table(
                [
                    ("Dispatched at", delivery.dispatched_at.isoformat() if delivery.dispatched_at else "—"),
                    ("Vehicle", delivery.vehicle_number or "—"),
                    ("Driver", delivery.driver_name or "—"),
                    ("Transport ref", delivery.transport_reference or "—"),
                ]
            ),
            Paragraph("Receipt", heading_style),
            table(
                [
                    ("Received at", delivery.received_at.isoformat() if delivery.received_at else "—"),
                    ("Received kg", f"{float(delivery.net_received_kg or 0):g}"),
                    ("Rejected kg", f"{float(delivery.rejected_kg or 0):g}"),
                    ("Buyer notes", delivery.buyer_notes or "—"),
                ]
            ),
        ]

        doc.build(story)
        return buffer.getvalue()

    @staticmethod
    def to_out(delivery: Delivery) -> DeliveryOut:
        contract = delivery.contract
        return DeliveryOut(
            id=delivery.id,
            delivery_code=delivery.delivery_code,
            contract_id=delivery.contract_id,
            contract_code=contract.contract_code if contract is not None else None,
            status=_status_text(delivery.status),
            quantity_kg=float(delivery.quantity_kg) if delivery.quantity_kg is not None else None,
            unit=contract.unit if contract is not None else None,
            crop_id=contract.crop_id if contract is not None else None,
            crop_name=contract.crop_name if contract is not None else None,
            variety=contract.variety if contract is not None else None,
            agreed_grade=(
                str(contract.grade.value) if contract is not None and contract.grade is not None else None
            ),
            agreed_price_per_kg=float(contract.agreed_price_per_kg) if contract is not None else None,
            gross_amount=float(contract.gross_amount) if contract is not None else None,
            delivery_location=contract.delivery_location if contract is not None else None,
            scheduled_date=_iso(delivery.scheduled_date),
            expected_arrival_date=_iso(delivery.expected_arrival_date),
            dispatched_at=_iso(delivery.dispatched_at),
            received_at=_iso(delivery.received_at),
            vehicle_number=delivery.vehicle_number,
            driver_name=delivery.driver_name,
            transport_reference=delivery.transport_reference,
            net_received_kg=float(delivery.net_received_kg) if delivery.net_received_kg is not None else None,
            buyer_notes=delivery.buyer_notes,
            farmer_notes=delivery.notes,
            dispatch_evidence_path=delivery.dispatch_evidence_path,
            loading_evidence_path=delivery.loading_evidence_path,
            receipt_evidence_path=delivery.receipt_evidence_path,
            created_at=_iso(delivery.created_at) or "",
            updated_at=_iso(delivery.updated_at) or "",
        )
