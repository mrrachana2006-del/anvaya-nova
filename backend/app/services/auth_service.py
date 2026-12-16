"""
Authentication service: registration, login, token lifecycle.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, or_, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.core.audit import record_audit
from backend.app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    new_refresh_family_id,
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
from backend.app.database.schema import is_valid_family_id
from backend.app.schemas.auth import (
    BuyerRegisterRequest,
    FarmerRegisterRequest,
    TokenResponse,
    UserOut,
)
from backend.app.services.notifications_service import NotificationService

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


def _issue_tokens(
    db: Session,
    user: User,
    *,
    family_id: str | None = None,
    ip: str | None = None,
    agent: str | None = None,
) -> TokenResponse:
    """Issue an access/refresh pair. A login starts a new family; rotation reuses the existing one.

    The caller owns the surrounding transaction: this function commits the current unit of work, so
    an atomic rotation's conditional UPDATE and replacement INSERT land in the same commit.
    """
    family = family_id or new_refresh_family_id()
    access = create_access_token(
        subject=str(user.id), role=user.role.value, extra={"name": user.full_name}
    )
    refresh, jti, expires = create_refresh_token(subject=str(user.id), family_id=family)
    db.add(
        RefreshToken(
            user_id=user.id,
            family_id=family,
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

            commodities = []
            for raw in payload.supported_commodities or []:
                value = str(raw).strip()
                if value and value not in commodities:
                    commodities.append(value)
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
                    business_registration_number=payload.business_registration_number,
                    business_registration_type=payload.business_registration_type,
                    gstin=payload.gstin,
                    supported_commodities=",".join(commodities) or None,
                    processing_capacity_note=payload.processing_capacity_note,
                )
            )
            db.flush()
            industry = (
                db.query(Industry)
                .filter(Industry.buyer_id == profile.id)
                .first()
            )
            if industry is not None:
                NotificationService.notify_industry_review_pending(
                    db, industry, actor=None, source="registration"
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


_LEGACY_FAMILY_PREFIX = "legacy-"


def _refresh_error(code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": code, "message": message},
    )


def _audit_refresh(
    db: Session,
    *,
    action: str,
    user: User,
    family_id: str,
    outcome: str,
    **extra: object,
) -> None:
    """Append a security audit row. Only opaque identifiers are recorded, never token values."""
    metadata = {"family_id": family_id, "outcome": outcome}
    metadata.update(extra)
    record_audit(
        db,
        action=action,
        user=user,
        entity_type="refresh_token_family",
        entity_id=family_id,
        metadata=metadata,
    )


def _family_for_refresh(record: RefreshToken, payload: dict) -> str | None:
    """Return the effective family ID, or None when the token cannot be trusted.

    Two formats are legitimate: a ``fam_`` family minted by ``new_refresh_family_id``
    (always accompanied by a matching ``fam`` JWT claim) and a backfilled
    ``legacy-<user_id>-`` family whose JWT predates SEC-04 and therefore has no
    claim. Anything else - a missing, malformed, user-mismatched or non-
    canonical value - is rejected. This deliberately never fabricates a family
    identifier, so an unbackfilled or corrupt row cannot create a token family
    that would later fail the 0019 data invariant.
    """
    stored = record.family_id
    claim = payload.get("fam")

    if not is_valid_family_id(stored, record.user_id):
        return None

    if claim is None:
        # Only a genuine backfilled legacy family may omit the claim.
        return stored if stored.startswith(_LEGACY_FAMILY_PREFIX) else None

    if not isinstance(claim, str) or claim != stored:
        return None
    return stored


def _reject_replay(
    db: Session, record: RefreshToken, user: User, family_id: str, now: datetime
) -> None:
    """Revoke every still-active token in the family, audit the event, then reject with 401."""
    result = db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.family_id == family_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
        .execution_options(synchronize_session=False)
    )
    revoked = result.rowcount or 0

    _audit_refresh(
        db,
        action="auth.refresh.replay",
        user=user,
        family_id=family_id,
        outcome="rejected",
        revoked_tokens=revoked,
    )
    if revoked:
        _audit_refresh(
            db,
            action="auth.refresh.family_revoked",
            user=user,
            family_id=family_id,
            outcome="revoked",
            revoked_tokens=revoked,
        )
    db.commit()
    raise _refresh_error(
        "refresh_replay", "This session has been invalidated. Please sign in again."
    )


def refresh_session(db: Session, refresh_token: str, *, ip: str | None = None, agent: str | None = None) -> TokenResponse:
    try:
        payload = decode_token(refresh_token, expected_type="refresh")
    except TokenError as exc:
        raise _refresh_error("invalid_refresh_token", str(exc)) from exc

    jti = payload.get("jti")
    record = db.query(RefreshToken).filter(RefreshToken.jti == jti).first()
    if record is None:
        raise _refresh_error(
            "invalid_refresh_token", "This session is no longer valid. Please sign in again."
        )

    if str(record.user_id) != str(payload.get("sub")):
        raise _refresh_error("refresh_mismatch", "Refresh token mismatch.")

    if record.token_fingerprint != token_hash(refresh_token):
        raise _refresh_error("refresh_mismatch", "Refresh token mismatch.")

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise _refresh_error("account_unavailable", "Account is unavailable.")

    family_id = _family_for_refresh(record, payload)
    if family_id is None:
        _audit_refresh(
            db,
            action="auth.refresh.reject",
            user=user,
            family_id=record.family_id or "unknown",
            outcome="rejected",
            reason="family_claim_mismatch",
        )
        db.commit()
        raise _refresh_error(
            "refresh_family_mismatch",
            "This session is no longer valid. Please sign in again.",
        )

    # ``_family_for_refresh`` never returns a fabricated family, so there is
    # nothing to lazily repair here: an unbackfilled row is rejected above.

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    if record.revoked_at is not None:
        _reject_replay(db, record, user, family_id, now)

    if record.expires_at <= now:
        raise _refresh_error("refresh_expired", "This session has expired. Please sign in again.")

    # Atomic rotation: only one concurrent request can flip revoked_at from NULL. The replacement
    # row and audit entry are written in the same transaction/commit as this conditional update.
    try:
        result = db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.id == record.id,
                RefreshToken.user_id == user.id,
                RefreshToken.revoked_at.is_(None),
                RefreshToken.expires_at > now,
            )
            .values(revoked_at=now)
            .execution_options(synchronize_session=False)
        )
        rotated = (result.rowcount or 0) == 1
    except OperationalError:
        # SQLite write contention: another request holds the writer lock. Roll back so no partial
        # replacement survives, then decide from the now-committed state.
        db.rollback()
        fresh = db.query(RefreshToken).filter(RefreshToken.jti == jti).first()
        if fresh is not None and fresh.revoked_at is not None:
            _reject_replay(db, fresh, user, fresh.family_id or family_id, now)
        raise _refresh_error(
            "refresh_contended",
            "This session could not be refreshed. Please sign in again.",
        )

    if not rotated:
        db.rollback()
        fresh = db.query(RefreshToken).filter(RefreshToken.jti == jti).first()
        if fresh is None:
            raise _refresh_error(
                "invalid_refresh_token", "This session is no longer valid. Please sign in again."
            )
        if fresh.revoked_at is not None:
            _reject_replay(db, fresh, user, fresh.family_id or family_id, now)
        if fresh.expires_at <= now:
            raise _refresh_error(
                "refresh_expired", "This session has expired. Please sign in again."
            )
        raise _refresh_error(
            "refresh_contended",
            "This session could not be refreshed. Please sign in again.",
        )

    _audit_refresh(
        db,
        action="auth.refresh.rotate",
        user=user,
        family_id=family_id,
        outcome="rotated",
    )
    return _issue_tokens(
        db, user, family_id=family_id, ip=ip, agent=agent
    )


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
