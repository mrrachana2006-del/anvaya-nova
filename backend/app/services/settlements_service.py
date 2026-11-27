"""Settlement management service (Phase 3.2.2.5).

A settlement is a financial record derived from a completed delivery and its frozen contract.
It is created manually (never automatically) and records quantity, price, deductions and net payable.
No money is moved; payment_status is bookkeeping only.
"""
from __future__ import annotations

import sqlalchemy as sa

import secrets
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy.orm import Session, object_session

from backend.app.database.domain.commerce import Contract, Delivery, Settlement, Transaction
from backend.app.database.domain.enums import DeliveryStatus
from backend.app.database.domain.identity import BuyerProfile, FarmerProfile
from backend.app.schemas.settlements import SettlementCreate, SettlementOut, SettlementPaymentUpdate, SettlementUpdate


class SettlementNotFoundError(LookupError):
    pass


class SettlementInvalidError(ValueError):
    pass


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


def _code(prefix: str) -> str:
    return f"{prefix}-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"


def _farmer(db: Session, user_id: int) -> Optional[FarmerProfile]:
    return db.query(FarmerProfile).filter(FarmerProfile.user_id == user_id).first()


def _buyer(db: Session, user_id: int) -> Optional[BuyerProfile]:
    return db.query(BuyerProfile).filter(BuyerProfile.user_id == user_id).first()


class SettlementService:
    @staticmethod
    def create(db: Session, user_id: int, payload: SettlementCreate) -> Settlement:
        # Serialize concurrent creators (one settlement per delivery).
        if db.bind is not None and db.bind.dialect.name == "sqlite":
            db.execute(sa.text("BEGIN IMMEDIATE"))

        farmer = _farmer(db, user_id)
        if farmer is None:
            raise SettlementNotFoundError("Settlement not found.")

        delivery = db.query(Delivery).filter(Delivery.id == payload.delivery_id).with_for_update().first()
        if delivery is None:
            raise SettlementNotFoundError("Delivery not found.")
        contract = delivery.contract
        if contract is None:
            raise SettlementNotFoundError("Contract not found.")
        if contract.farmer_id is None or int(contract.farmer_id) != int(farmer.id):
            raise SettlementNotFoundError("Settlement not found.")

        status_value = _status_text(delivery.status)
        if status_value not in {"delivered", "partially_received"}:
            raise SettlementInvalidError("Settlements can only be created from delivered deliveries.")

        # One transaction per delivery.
        existing = db.query(Transaction).filter(Transaction.delivery_id == delivery.id).first()
        if existing is not None:
            raise SettlementInvalidError("A settlement already exists for this delivery.")

        from decimal import Decimal, ROUND_HALF_UP

        quantity_received = Decimal(str(delivery.net_received_kg if delivery.net_received_kg is not None else (delivery.quantity_kg or 0)))
        if quantity_received <= 0:
            raise SettlementInvalidError("Received quantity must be greater than zero.")

        agreed_price = Decimal(str(contract.agreed_price_per_kg))
        gross_amount = (quantity_received * agreed_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        transport = Decimal(str(payload.transport_charge))
        processing = Decimal(str(payload.processing_charge))
        other = Decimal(str(payload.other_deductions))
        deductions_total = (transport + processing + other).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        net_payable = (gross_amount - deductions_total).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if net_payable < 0:
            raise SettlementInvalidError("Net payable cannot be negative.")

        transaction = Transaction(
            transaction_code=_code("TXN"),
            contract_id=contract.id,
            delivery_id=delivery.id,
            quantity_kg=quantity_received,
            gross_amount=gross_amount,
            transport_charge=transport,
            processing_charge=processing,
            other_deductions=other,
            deductions_total=deductions_total,
            net_payable=net_payable,
            status="pending",
            created_by_user_id=user_id,
        )
        db.add(transaction)
        db.flush()

        settlement = Settlement(
            settlement_code=_code("STL"),
            transaction_id=transaction.id,
            farmer_id=contract.farmer_id,
            buyer_id=contract.buyer_id,
            quantity_received_kg=quantity_received,
            agreed_price_per_kg=agreed_price,
            gross_amount=gross_amount,
            transport_charge=transport,
            processing_charge=processing,
            other_deductions=other,
            deductions_total=deductions_total,
            net_payable=net_payable,
            payment_status="pending",
            settlement_date=datetime.now(timezone.utc).date(),
            remarks=payload.remarks,
        )
        db.add(settlement)
        db.commit()
        db.refresh(settlement)
        db.refresh(transaction)
        return settlement

    @staticmethod
    def _scope_farmer(db: Session, user_id: int):
        farmer = _farmer(db, user_id)
        if farmer is None:
            return None, None
        return farmer, db.query(Settlement).filter(Settlement.farmer_id == farmer.id)

    @staticmethod
    def _scope_buyer(db: Session, user_id: int):
        buyer = _buyer(db, user_id)
        if buyer is None:
            return None, None
        return buyer, db.query(Settlement).filter(Settlement.buyer_id == buyer.id)

    @staticmethod
    def list_mine(db: Session, user_id: int, page: int = 1, page_size: int = 20):
        farmer, query = SettlementService._scope_farmer(db, user_id)
        if query is None:
            return 0, []
        total = query.count()
        items = query.order_by(Settlement.created_at.desc(), Settlement.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
        return total, items

    @staticmethod
    def list_incoming(db: Session, user_id: int, page: int = 1, page_size: int = 20):
        buyer, query = SettlementService._scope_buyer(db, user_id)
        if query is None:
            return 0, []
        total = query.count()
        items = query.order_by(Settlement.created_at.desc(), Settlement.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
        return total, items

    @staticmethod
    def get_mine(db: Session, user_id: int, code: str) -> Settlement:
        farmer, _ = SettlementService._scope_farmer(db, user_id)
        if farmer is None:
            raise SettlementNotFoundError("Settlement not found.")
        settlement = db.query(Settlement).filter(Settlement.settlement_code == code, Settlement.farmer_id == farmer.id).first()
        if settlement is None:
            raise SettlementNotFoundError("Settlement not found.")
        return settlement

    @staticmethod
    def get_incoming(db: Session, user_id: int, code: str) -> Settlement:
        buyer, _ = SettlementService._scope_buyer(db, user_id)
        if buyer is None:
            raise SettlementNotFoundError("Settlement not found.")
        settlement = db.query(Settlement).filter(Settlement.settlement_code == code, Settlement.buyer_id == buyer.id).first()
        if settlement is None:
            raise SettlementNotFoundError("Settlement not found.")
        return settlement

    @staticmethod
    def update(db: Session, user_id: int, code: str, payload: SettlementUpdate) -> Settlement:
        settlement = SettlementService.get_mine(db, user_id, code)
        _session = object_session(settlement)
        tx = _session.query(Transaction).filter(Transaction.id == settlement.transaction_id).first() if _session is not None else None
        if payload.transport_charge is not None:
            settlement.transport_charge = payload.transport_charge
            tx.transport_charge = payload.transport_charge
        if payload.processing_charge is not None:
            settlement.processing_charge = payload.processing_charge
            tx.processing_charge = payload.processing_charge
        if payload.other_deductions is not None:
            settlement.other_deductions = payload.other_deductions
            tx.other_deductions = payload.other_deductions
        if payload.remarks is not None:
            settlement.remarks = payload.remarks
        # Recompute totals.
        from decimal import Decimal, ROUND_HALF_UP

        transport = Decimal(str(payload.transport_charge if payload.transport_charge is not None else settlement.transport_charge))
        processing = Decimal(str(payload.processing_charge if payload.processing_charge is not None else settlement.processing_charge))
        other = Decimal(str(payload.other_deductions if payload.other_deductions is not None else settlement.other_deductions))
        # Apply overrides already set above on settlement; recompute from current settlement values.
        transport = Decimal(str(settlement.transport_charge))
        processing = Decimal(str(settlement.processing_charge))
        other = Decimal(str(settlement.other_deductions))
        deductions_total = (transport + processing + other).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        gross = Decimal(str(settlement.gross_amount))
        net_payable = (gross - deductions_total).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if net_payable < 0:
            raise SettlementInvalidError("Net payable cannot be negative.")
        settlement.deductions_total = deductions_total
        settlement.net_payable = net_payable
        tx.deductions_total = deductions_total
        tx.net_payable = net_payable
        db.commit()
        db.refresh(settlement)
        return settlement

    @staticmethod
    def update_payment(db: Session, user_id: int, code: str, payload: SettlementPaymentUpdate) -> Settlement:
        settlement = SettlementService.get_mine(db, user_id, code)
        settlement.payment_status = payload.payment_status
        settlement.payment_reference = payload.payment_reference
        if payload.payment_date:
            try:
                settlement.payment_date = datetime.fromisoformat(payload.payment_date)
            except ValueError:
                raise SettlementInvalidError("Invalid payment date.")
        db.commit()
        db.refresh(settlement)
        return settlement

    @staticmethod
    def verify_payment(db: Session, user_id: int, code: str) -> Settlement:
        settlement = SettlementService.get_mine(db, user_id, code)
        settlement.payment_verified = True
        settlement.verified_at = _now()
        settlement.verified_by_user_id = user_id
        db.commit()
        db.refresh(settlement)
        return settlement

    @staticmethod
    def build_slip(settlement: Settlement) -> bytes:
        from io import BytesIO
        from xml.sax.saxutils import escape

        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        _session = object_session(settlement)
        tx = _session.query(Transaction).filter(Transaction.id == settlement.transaction_id).first() if _session is not None else None
        contract = tx.contract if tx is not None else None
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm, title=f"Settlement Slip {settlement.settlement_code}")
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("STitle", parent=styles["Title"], fontSize=18, textColor=colors.HexColor("#0B3D23"))
        heading_style = ParagraphStyle("SHeading", parent=styles["Heading3"], fontSize=11, textColor=colors.HexColor("#0B3D23"), spaceBefore=10, spaceAfter=4)
        body_style = ParagraphStyle("SBody", parent=styles["BodyText"], fontSize=9.5, leading=13)

        def table(pairs):
            tbl = Table([[Paragraph(str(k), body_style), Paragraph(str(v), body_style)] for k, v in pairs], colWidths=[52 * mm, 122 * mm])
            tbl.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F7F3")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D6E5DB")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            return tbl

        story = [
            Paragraph("ANVAYA NOVA — Settlement Slip", title_style),
            Paragraph(f"{settlement.settlement_code}  ·  Payment: {settlement.payment_status}", body_style),
            Spacer(1, 6),
            Paragraph("Parties", heading_style),
            table([("Farmer", settlement.farmer_id), ("Buyer", settlement.buyer_organization if False else settlement.buyer_id)]),
            Paragraph("Frozen contract terms", heading_style),
            table([
                ("Contract", contract.contract_code if contract else "—"),
                ("Crop", contract.crop_name if contract else "—"),
                ("Variety", contract.variety if contract else "—"),
                ("Agreed price (Rs./kg)", f"{float(settlement.agreed_price_per_kg):,.2f}"),
                ("Quantity received (kg)", f"{float(settlement.quantity_received_kg):g}"),
            ]),
            Paragraph("Settlement", heading_style),
            table([
                ("Gross amount (Rs.)", f"{float(settlement.gross_amount):,.2f}"),
                ("Transport charge (Rs.)", f"{float(settlement.transport_charge):,.2f}"),
                ("Processing charge (Rs.)", f"{float(settlement.processing_charge):,.2f}"),
                ("Other deductions (Rs.)", f"{float(settlement.other_deductions):,.2f}"),
                ("Deductions total (Rs.)", f"{float(settlement.deductions_total):,.2f}"),
                ("Net payable (Rs.)", f"{float(settlement.net_payable):,.2f}"),
                ("Payment reference", settlement.payment_reference or "—"),
                ("Payment date", _iso(settlement.payment_date) or "—"),
                ("Settlement date", _iso(settlement.settlement_date) or "—"),
                ("Remarks", settlement.remarks or "—"),
            ]),
        ]
        doc.build(story)
        return buffer.getvalue()

    @staticmethod
    def to_out(settlement: Settlement) -> "SettlementOut":
        _session = object_session(settlement)
        tx = _session.query(Transaction).filter(Transaction.id == settlement.transaction_id).first() if _session is not None else None
        contract = tx.contract if tx is not None else None
        buyer_org = None
        farmer_name = None
        if contract is not None:
            buyer_org = contract.buyer_organization
            farmer_name = contract.farmer_name
        delivery_code = tx.delivery.delivery_code if (tx is not None and tx.delivery is not None) else None
        return SettlementOut(
            id=settlement.id,
            settlement_code=settlement.settlement_code,
            transaction_id=settlement.transaction_id,
            transaction_code=tx.transaction_code if tx is not None else None,
            farmer_id=settlement.farmer_id,
            buyer_id=settlement.buyer_id,
            farmer_name=farmer_name,
            buyer_organization=buyer_org,
            quantity_received_kg=float(settlement.quantity_received_kg),
            grade_breakdown_json=settlement.grade_breakdown_json,
            agreed_price_per_kg=float(settlement.agreed_price_per_kg),
            gross_amount=float(settlement.gross_amount),
            transport_charge=float(settlement.transport_charge),
            processing_charge=float(settlement.processing_charge),
            other_deductions=float(settlement.other_deductions),
            deductions_total=float(settlement.deductions_total),
            net_payable=float(settlement.net_payable),
            payment_status=settlement.payment_status.value if hasattr(settlement.payment_status, "value") else str(settlement.payment_status or ""),
            payment_reference=settlement.payment_reference,
            payment_date=_iso(settlement.payment_date),
            payment_verified=bool(settlement.payment_verified),
            verified_at=_iso(settlement.verified_at),
            settlement_date=_iso(settlement.settlement_date),
            remarks=settlement.remarks,
            contract_code=contract.contract_code if contract is not None else None,
            delivery_code=delivery_code,
            crop_name=contract.crop_name if contract is not None else None,
            created_at=_iso(settlement.created_at) or "",
            updated_at=_iso(settlement.updated_at) or "",
        )