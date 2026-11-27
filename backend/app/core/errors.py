"""
Consistent API error helpers and response envelopes.

Every error raised by the platform carries a machine-readable ``code`` so the frontend can react
without string-matching English text.
"""
from __future__ import annotations

from typing import Any, Generic, Sequence, TypeVar

from fastapi import HTTPException, status
from pydantic import BaseModel, Field

T = TypeVar("T")


def api_error(
    status_code: int,
    code: str,
    message: str,
    *,
    details: Any | None = None,
) -> HTTPException:
    payload: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        payload["details"] = details
    return HTTPException(status_code=status_code, detail=payload)


def bad_request(message: str, code: str = "bad_request", details: Any | None = None) -> HTTPException:
    return api_error(status.HTTP_400_BAD_REQUEST, code, message, details=details)


def not_found(resource: str, identifier: Any = None) -> HTTPException:
    suffix = f" '{identifier}'" if identifier is not None else ""
    return api_error(
        status.HTTP_404_NOT_FOUND, "not_found", f"{resource}{suffix} was not found."
    )


def conflict(message: str, code: str = "conflict", details: Any | None = None) -> HTTPException:
    return api_error(status.HTTP_409_CONFLICT, code, message, details=details)


def forbidden(message: str = "You do not have access to this resource.") -> HTTPException:
    return api_error(status.HTTP_403_FORBIDDEN, "forbidden", message)


def unprocessable(message: str, code: str = "unprocessable", details: Any | None = None) -> HTTPException:
    return api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, code, message, details=details)


def service_unavailable(message: str, code: str = "service_unavailable") -> HTTPException:
    return api_error(status.HTTP_503_SERVICE_UNAVAILABLE, code, message)


class Page(BaseModel, Generic[T]):
    """Uniform pagination envelope."""

    items: Sequence[T]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    pages: int = Field(ge=0)

    @classmethod
    def build(cls, items: Sequence[T], total: int, page: int, page_size: int) -> "Page[T]":
        pages = (total + page_size - 1) // page_size if page_size else 0
        return cls(items=items, total=total, page=page, page_size=page_size, pages=pages)


class MessageResponse(BaseModel):
    """Simple acknowledgement body for actions that return no entity."""

    message: str
    code: str = "ok"
