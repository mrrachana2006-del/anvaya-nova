"""
Append-only audit trail helper.

Every state-changing endpoint calls :func:`record_audit`. The helper never raises: an audit failure
must not break a legitimate business operation, but it is always logged.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from backend.app.database.domain.platform import AuditLog

logger = logging.getLogger("anvaya_nova_audit")


def record_audit(
    db: Session,
    *,
    action: str,
    user: Any | None = None,
    actor_role: str | None = None,
    entity_type: str | None = None,
    entity_id: Any | None = None,
    request: Request | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Add an audit row to the session (caller controls the commit)."""
    try:
        ip = None
        agent = None
        if request is not None:
            forwarded = request.headers.get("x-forwarded-for")
            ip = forwarded.split(",")[0].strip() if forwarded else (
                request.client.host if request.client else None
            )
            agent = (request.headers.get("user-agent") or "")[:255]

        role = actor_role
        if role is None and user is not None:
            role_value = getattr(user, "role", None)
            role = getattr(role_value, "value", role_value)

        db.add(
            AuditLog(
                user_id=getattr(user, "id", None),
                actor_role=role,
                action=action[:64],
                entity_type=(entity_type or "")[:64] or None,
                entity_id=str(entity_id)[:64] if entity_id is not None else None,
                ip_address=ip,
                user_agent=agent,
                metadata_json=json.dumps(metadata, default=str) if metadata else None,
            )
        )
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("Audit write failed for action=%s: %s", action, exc)
