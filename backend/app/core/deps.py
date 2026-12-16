"""
FastAPI dependencies: database session, bearer authentication, role guards, pagination.
"""
from __future__ import annotations

from typing import Annotated, Callable, Iterable

from fastapi import Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.app.core.security import TokenError, decode_token
from backend.app.database.domain.enums import UserRole
from backend.app.database.domain.identity import BuyerProfile, User
from backend.app.database.session import get_db

bearer_scheme = HTTPBearer(auto_error=False, description="JWT access token")

DbSession = Annotated[Session, Depends(get_db)]


def _unauthorized(detail: str = "Authentication required.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": "not_authenticated", "message": detail},
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> User:
    """Resolve the authenticated user from the bearer token."""
    if credentials is None or not credentials.credentials:
        raise _unauthorized("Missing bearer token.")

    try:
        payload = decode_token(credentials.credentials, expected_type="access")
    except TokenError as exc:
        raise _unauthorized(str(exc)) from exc

    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise _unauthorized("Account no longer exists.")
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "account_disabled", "message": "This account has been disabled."},
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_optional_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> User | None:
    """Resolve the caller when a token is present; otherwise return ``None``.

    A malformed or expired token is still rejected so a public endpoint cannot be
    used to downgrade an explicit authentication attempt to anonymous access.
    """
    if credentials is None or not credentials.credentials:
        return None
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
    except TokenError as exc:
        raise _unauthorized(str(exc)) from exc
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise _unauthorized("Account no longer exists.")
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "account_disabled", "message": "This account has been disabled."},
        )
    return user


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_role(*roles: UserRole | str) -> Callable[..., User]:
    """Dependency factory enforcing that the caller holds one of ``roles``."""
    allowed = {str(r.value) if isinstance(r, UserRole) else str(r) for r in roles}

    def _guard(user: CurrentUser) -> User:
        if str(user.role.value if isinstance(user.role, UserRole) else user.role) not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "insufficient_role",
                    "message": f"This action requires one of the roles: {', '.join(sorted(allowed))}.",
                },
            )
        return user

    return _guard


FarmerUser = Annotated[User, Depends(require_role(UserRole.FARMER))]
BuyerUser = Annotated[User, Depends(require_role(UserRole.BUYER))]
AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]
StaffUser = Annotated[User, Depends(require_role(UserRole.FARMER, UserRole.BUYER, UserRole.ADMIN))]


def _approved_buyer_guard(user: User, db: Session) -> User:
    if str(user.role.value if isinstance(user.role, UserRole) else user.role) != "buyer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "insufficient_role", "message": "Buyer role required."},
        )
    profile = db.query(BuyerProfile).filter(BuyerProfile.user_id == user.id).first()
    if profile is None or not profile.is_approved:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "buyer_not_approved", "message": "Administrator approval is required before performing buyer operations."},
        )
    return user


def get_approved_buyer(db: DbSession, user: CurrentUser) -> User:
    return _approved_buyer_guard(user, db)


ApprovedBuyerUser = Annotated[User, Depends(get_approved_buyer)]


class PageParams:
    """Reusable pagination parameters (1-based page numbers)."""

    def __init__(
        self,
        page: int = Query(1, ge=1, description="1-based page number"),
        page_size: int = Query(20, ge=1, le=100, description="Rows per page (max 100)"),
    ) -> None:
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size


Pagination = Annotated[PageParams, Depends(PageParams)]


def client_ip(request: Request) -> str:
    """Best-effort client IP, honouring a single reverse-proxy hop."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def user_agent(request: Request) -> str:
    return (request.headers.get("user-agent") or "")[:255]


__all__ = [
    "ApprovedBuyerUser",
    "AdminUser",
    "BuyerUser",
    "CurrentUser",
    "DbSession",
    "FarmerUser",
    "PageParams",
    "Pagination",
    "OptionalUser",
    "StaffUser",
    "bearer_scheme",
    "client_ip",
    "get_current_user",
    "require_role",
    "user_agent",
]
