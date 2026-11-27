"""Demonstration account seeder.

Creates one administrator, one farmer and one **clearly labelled** demonstration buyer so the
role-based UI can be exercised without inventing real organizations.

Guarantees:
  * idempotent — existing accounts are never modified or deleted;
  * the buyer organization and industry are prefixed ``[DEMO]`` and stamped ``DEMONSTRATION``;
  * passwords are hashed with the same scrypt implementation as normal registration.

Usage (from the project root):
    python -m backend.scripts.seed_demo
    python -m backend.scripts.seed_demo --password "MyDemoPass#1"
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

from sqlalchemy import func

from backend.app.core.security import hash_password
from backend.app.database.domain.enums import (
    DataOrigin,
    IndustryCategory,
    UserRole,
    VerificationStatus,
)
from backend.app.database.domain.identity import (
    BuyerProfile,
    FarmerCrop,
    FarmerProfile,
    Industry,
    User,
)
from backend.app.database.init_db import init_db
from backend.app.database.session import SessionLocal

DEFAULT_PASSWORD = "AnvayaDemo#2026"

ACCOUNTS = [
    {
        "email": "admin@anvaya.local",
        "full_name": "Platform Administrator",
        "phone": "9000000001",
        "role": UserRole.ADMIN,
    },
    {
        "email": "farmer@anvaya.local",
        "full_name": "Demo Farmer",
        "phone": "9000000002",
        "role": UserRole.FARMER,
    },
    {
        "email": "buyer@anvaya.local",
        "full_name": "Demo Buyer Contact",
        "phone": "9000000003",
        "role": UserRole.BUYER,
    },
]


def _get_or_create_user(db, spec: dict, password: str) -> tuple[User, bool]:
    existing = (
        db.query(User).filter(func.lower(User.email) == spec["email"].lower()).first()
    )
    if existing is not None:
        return existing, False

    user = User(
        email=spec["email"],
        phone=spec["phone"],
        password_hash=hash_password(password),
        role=spec["role"],
        full_name=spec["full_name"],
        is_active=True,
        is_verified=False,
    )
    db.add(user)
    db.flush()
    return user, True


def seed(password: str = DEFAULT_PASSWORD) -> int:
    init_db()
    db = SessionLocal()
    created = 0
    try:
        admin, admin_created = _get_or_create_user(db, ACCOUNTS[0], password)
        if admin_created:
            created += 1

        # ---- Farmer -------------------------------------------------------
        farmer, farmer_created = _get_or_create_user(db, ACCOUNTS[1], password)
        if farmer_created:
            created += 1
        if farmer.farmer_profile is None:
            profile = FarmerProfile(
                user_id=farmer.id,
                farmer_code="ANVF-DEMO-0001",
                state="Karnataka",
                district="Mandya",
                taluk="Maddur",
                village="Kestur",
                pin_code="571428",
                land_area_acres=4.5,
                farming_type="conventional",
            )
            db.add(profile)
            db.flush()
            db.add(FarmerCrop(farmer_id=profile.id, crop_id="crop_tomato", season="Kharif"))

        # ---- Demonstration buyer ------------------------------------------
        buyer, buyer_created = _get_or_create_user(db, ACCOUNTS[2], password)
        if buyer_created:
            created += 1
        if buyer.buyer_profile is None:
            profile = BuyerProfile(
                user_id=buyer.id,
                buyer_code="ANVB-DEMO-0001",
                organization_name="[DEMO] Sample Processing Pvt Ltd",
                organization_type="private_limited",
                contact_person="Demo Buyer Contact",
                contact_phone="9000000003",
                contact_email="buyer@anvaya.local",
                verification=VerificationStatus.VERIFIED,
                is_approved=True,
                approved_by=admin.id,
                approved_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
            db.add(profile)
            db.flush()
            db.add(
                Industry(
                    buyer_id=profile.id,
                    industry_name="[DEMO] Sample Tomato Processing Unit",
                    category=IndustryCategory.VEGETABLE_PROCESSING,
                    address_line="Demonstration address — not a real facility",
                    state="Karnataka",
                    district="Mandya",
                    pin_code="571401",
                    annual_capacity_mt=1200,
                    data_origin=DataOrigin.DEMONSTRATION,
                    verification=VerificationStatus.PENDING,
                )
            )

        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    print("")
    print("ANVAYA NOVA demonstration accounts")
    print("----------------------------------")
    print(f"  Admin  : admin@anvaya.local  / {password}")
    print(f"  Farmer : farmer@anvaya.local / {password}")
    print(f"  Buyer  : buyer@anvaya.local  / {password}   ([DEMO] organization)")
    print("")
    print(f"New accounts created: {created}")
    print("Existing accounts were left untouched.")
    print("Change these passwords before using the platform with real data.")
    print("")
    return created


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed ANVAYA NOVA demonstration accounts.")
    parser.add_argument(
        "--password",
        default=DEFAULT_PASSWORD,
        help="Password for every seeded account (default: %(default)s)",
    )
    args = parser.parse_args(argv)
    if len(args.password) < 8 or not any(c.isalpha() for c in args.password) or not any(
        c.isdigit() for c in args.password
    ):
        print("Password must be 8+ characters and contain a letter and a digit.", file=sys.stderr)
        return 2
    seed(args.password)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
