"""
Authentication routes: /api/v1/auth
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Request, status

from backend.app.core.audit import record_audit
from backend.app.core.deps import CurrentUser, DbSession, client_ip, user_agent
from backend.app.core.errors import MessageResponse
from backend.app.schemas.auth import (
    BuyerProfileOut,
    BuyerRegisterRequest,
    ChangePasswordRequest,
    FarmerProfileOut,
    FarmerRegisterRequest,
    LoginRequest,
    MeResponse,
    RefreshRequest,
    TokenResponse,
    UserOut,
)
from backend.app.services import auth_service

logger = logging.getLogger("anvaya_nova_auth_routes")

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register/farmer",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a farmer account",
)
def register_farmer(payload: FarmerRegisterRequest, db: DbSession, request: Request):
    result = auth_service.register_farmer(
        db, payload, ip=client_ip(request), agent=user_agent(request)
    )
    record_audit(
        db,
        action="auth.register.farmer",
        entity_type="user",
        entity_id=result.user.id,
        request=request,
        metadata={"email": result.user.email},
    )
    db.commit()
    return result


@router.post(
    "/register/buyer",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a buyer organisation (requires admin approval to trade)",
)
def register_buyer(payload: BuyerRegisterRequest, db: DbSession, request: Request):
    result = auth_service.register_buyer(
        db, payload, ip=client_ip(request), agent=user_agent(request)
    )
    record_audit(
        db,
        action="auth.register.buyer",
        entity_type="user",
        entity_id=result.user.id,
        request=request,
        metadata={"email": result.user.email, "organization": payload.organization_name},
    )
    db.commit()
    return result


@router.post("/login", response_model=TokenResponse, summary="Sign in")
def login(payload: LoginRequest, db: DbSession, request: Request):
    result = auth_service.authenticate(
        db, payload.email, payload.password, ip=client_ip(request), agent=user_agent(request)
    )
    record_audit(
        db,
        action="auth.login",
        user=None,
        entity_type="user",
        entity_id=result.user.id,
        request=request,
        metadata={"role": result.user.role.value},
    )
    db.commit()
    return result


@router.post("/refresh", response_model=TokenResponse, summary="Rotate a refresh token")
def refresh(payload: RefreshRequest, db: DbSession, request: Request):
    return auth_service.refresh_session(
        db, payload.refresh_token, ip=client_ip(request), agent=user_agent(request)
    )


@router.post("/logout", response_model=MessageResponse, summary="Revoke session(s)")
def logout(
    db: DbSession,
    request: Request,
    user: CurrentUser,
    payload: RefreshRequest | None = None,
):
    revoked = auth_service.revoke_session(db, user, payload.refresh_token if payload else None)
    record_audit(
        db, action="auth.logout", user=user, request=request, metadata={"revoked": revoked}
    )
    db.commit()
    return MessageResponse(message=f"Signed out. {revoked} session(s) revoked.")


@router.get("/me", response_model=MeResponse, summary="Current identity and permissions")
def me(user: CurrentUser, db: DbSession):
    farmer = None
    buyer = None
    if user.farmer_profile is not None:
        farmer = FarmerProfileOut.model_validate(user.farmer_profile)
    if user.buyer_profile is not None:
        buyer = BuyerProfileOut.model_validate(user.buyer_profile)

    return MeResponse(
        user=UserOut.model_validate(user),
        farmer_profile=farmer,
        buyer_profile=buyer,
        permissions=auth_service.permissions_for(user.role),
    )


@router.patch("/me/password", response_model=MessageResponse, summary="Change password")
def change_password(
    payload: ChangePasswordRequest, user: CurrentUser, db: DbSession, request: Request
):
    from backend.app.core.security import hash_password, verify_password

    if not verify_password(payload.current_password, user.password_hash):
        from backend.app.core.errors import bad_request

        raise bad_request("Current password is incorrect.", code="invalid_current_password")

    user.password_hash = hash_password(payload.new_password)
    # Password change invalidates every existing session.
    auth_service.revoke_session(db, user, None)
    record_audit(db, action="auth.password.change", user=user, request=request)
    db.commit()
    return MessageResponse(message="Password updated. Please sign in again.")
