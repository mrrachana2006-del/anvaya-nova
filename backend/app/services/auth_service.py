"""
Authentication service: registration, login, token lifecycle.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    token_hash,
    verify_password,
)
from backend.app.database.domain.enums import UserRole
from backend.app.database.domain.identity import (
    BuyerProfile,
    FarmerCrop,
    FarmerProfile,
    Industry,
    RefreshToken,
    User,
)
from backend.app.database.models import CropModel
from backend.app.schemas.auth import (
    BuyerRegisterRequest,
    FarmerRegisterRequest,
    TokenResponse,
    UserOut,
)

logger = logging.getLogger("anvaya_nova_auth")

ROLE_PERMISSIONS: dict[str, list[str]] = {
    UserRole.FARMER.value: [
        "listing:create",
        "analysis:create",
        "market:read",
        "decision:create",
        "procurement:create",
        "contract:read",
        "settlement:read",
    ],
    UserRole.BUYER.value: [
        "industry:manage",
        "requirement:manage",
        "procurement:read",
        "offer:create",
        "contract:read",
        "settlement:read",
        "settlement:create",
    ],
    UserRole.ADMIN.value: [
        "user:manage",
        "buyer:approve",
        "crop:manage",
        "market:ingest",
        "audit:read",
        "system:read",
        "reference:manage",
    ],
}


def _next_code(db: Session, prefix: str, model, column) -> str:
    """Generate a sequential, human-readable business code (retry-safe caller)."""
    year = datetime.now(timezone.utc).year
    count = db.query(func.count(model.id)).scalar() or 0
    return f"{prefix}-{year}-{count + 1:04d}"


def _email_taken(db: Session, email: str) -> bool:
    return db.query(User.id).filter(func.lower(User.email) == email.lower()).first() is not None


def _issue_tokens(db: Session, user: User, *, ip: str | None = None, agent: str | None = None) -> TokenResponse:
    access = create_access_token(
        subject=str(user.id), role=user.role.value, extra={"name": user.full_name}
    )
    refresh, jti, expires = create_refresh_token(subject=str(user.id))
    db.add(
        RefreshToken(
            user_id=user.id,
            jti=jti,
            token_fingerprint=token_hash(refresh),
            expires_at=expires.replace(tzinfo=None),
            user_agent=(agent or "")[:255] or None,
            ip_address=ip,
        )
    )
    user.last_login_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    db.refresh(user)

    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.ACCESS_TOKEN_TTL_MINUTES * 60,
        user=UserOut.model_validate(user),
    )


def register_farmer(
    db: Session,
    payload: FarmerRegisterRequest,
    *,
    ip: str | None = None,
    agent: str | None = None,
) -> TokenResponse:
    if _email_taken(db, payload.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "email_taken", "message": "An account with this email already exists."},
        )

    # Validate crop ids against the reference catalogue (never invent crops).
    requested = [c for c in dict.fromkeys(payload.crop_ids) if c]
    if requested:
        known = {
            row.crop_id
            for row in db.query(CropModel.crop_id).filter(CropModel.crop_id.in_(requested)).all()
        }
        unknown = [c for c in requested if c not in known]
        if unknown:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "code": "unknown_crop",
                    "message": "Unknown crop identifier(s) supplied.",
                    "details": unknown,
                },
            )

    for attempt in range(5):
        try:
            user = User(
                email=payload.email,
                phone=payload.phone,
                password_hash=hash_password(payload.password),
                role=UserRole.FARMER,
                full_name=payload.full_name.strip(),
                is_active=True,
                is_verified=False,
            )
            db.add(user)
            db.flush()

            profile = FarmerProfile(
                user_id=user.id,
                farmer_code=_next_code(db, "ANVF", FarmerProfile, FarmerProfile.id),
                state=payload.state,
                district=payload.district,
                taluk=payload.taluk,
                village=payload.village,
                pin_code=payload.pin_code,
                land_area_acres=payload.land_area_acres,
            )
            db.add(profile)
            db.flush()

            for crop_id in requested:
                db.add(FarmerCrop(farmer_id=profile.id, crop_id=crop_id, season="Kharif"))
            db.commit()
            db.refresh(user)
            logger.info("Registered farmer account %s (%s)", user.email, profile.farmer_code)
            return _issue_tokens(db, user, ip=ip, agent=agent)
        except IntegrityError:
            db.rollback()
            if attempt == 4:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "code": "registration_conflict",
                        "message": "Registration could not be completed. Please retry.",
                    },
                )
    raise AssertionError("unreachable")


def register_buyer(
    db: Session,
    payload: BuyerRegisterRequest,
    *,
    ip: str | None = None,
    agent: str | None = None,
) -> TokenResponse:
    if _email_taken(db, payload.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "email_taken", "message": "An account with this email already exists."},
        )

    for attempt in range(5):
        try:
            user = User(
                email=payload.email,
                phone=payload.phone,
                password_hash=hash_password(payload.password),
                role=UserRole.BUYER,
                full_name=payload.full_name.strip(),
                is_active=True,
                is_verified=False,
            )
            db.add(user)
            db.flush()

            profile = BuyerProfile(
                user_id=user.id,
                buyer_code=_next_code(db, "ANVB", BuyerProfile, BuyerProfile.id),
                organization_name=payload.organization_name.strip(),
                organization_type=payload.organization_type,
                gstin=payload.gstin,
                contact_person=payload.full_name.strip(),
                contact_phone=payload.phone,
                contact_email=payload.email,
                is_approved=False,
            )
            db.add(profile)
            db.flush()

            db.add(
                Industry(
                    buyer_id=profile.id,
                    industry_name=payload.industry_name.strip(),
                    category=payload.category,
                    address_line=payload.address_line,
                    state=payload.state,
                    district=payload.district,
                    pin_code=payload.pin_code,
                    annual_capacity_mt=payload.annual_capacity_mt,
                )
            )
            db.commit()
            db.refresh(user)
            logger.info("Registered buyer account %s (%s)", user.email, profile.buyer_code)
            return _issue_tokens(db, user, ip=ip, agent=agent)
        except IntegrityError:
            db.rollback()
            if attempt == 4:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "code": "registration_conflict",
                        "message": "Registration could not be completed. Please retry.",
                    },
                )
    raise AssertionError("unreachable")


def authenticate(
    db: Session,
    email: str,
    password: str,
    *,
    ip: str | None = None,
    agent: str | None = None,
) -> TokenResponse:
    user = (
        db.query(User)
        .filter(or_(func.lower(User.email) == email.lower(), User.phone == email))
        .first()
    )
    # Uniform failure message: never reveal whether the address exists.
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "invalid_credentials", "message": "Incorrect email or password."},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "account_disabled", "message": "This account has been disabled."},
        )
    return _issue_tokens(db, user, ip=ip, agent=agent)


def refresh_session(db: Session, refresh_token: str, *, ip: str | None = None, agent: str | None = None) -> TokenResponse:
    try:
        payload = decode_token(refresh_token, expected_type="refresh")
    except TokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "invalid_refresh_token", "message": str(exc)},
        ) from exc

    record = db.query(RefreshToken).filter(RefreshToken.jti == payload.get("jti")).first()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if record is None or record.revoked_at is not None or record.expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "refresh_revoked", "message": "This session is no longer valid. Please sign in again."},
        )
    if record.token_fingerprint != token_hash(refresh_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "refresh_mismatch", "message": "Refresh token mismatch."},
        )

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "account_unavailable", "message": "Account is unavailable."},
        )

    # Rotate: revoke the presented token before issuing a new pair.
    record.revoked_at = now
    db.commit()
    return _issue_tokens(db, user, ip=ip, agent=agent)


def revoke_session(db: Session, user: User, refresh_token: str | None) -> int:
    """Revoke one token (if provided) or every active token for the user."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    query = db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)
    )
    if refresh_token:
        try:
            payload = decode_token(refresh_token, expected_type="refresh")
            query = query.filter(RefreshToken.jti == payload.get("jti"))
        except TokenError:
            return 0
    count = 0
    for record in query.all():
        record.revoked_at = now
        count += 1
    db.commit()
    return count


def permissions_for(role: UserRole | str) -> list[str]:
    value = role.value if isinstance(role, UserRole) else str(role)
    return ROLE_PERMISSIONS.get(value, [])
