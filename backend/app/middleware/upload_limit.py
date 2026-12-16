"""Pure-ASGI request-body size limiting middleware.

The limit comes from ``settings.MAX_UPLOAD_BYTES`` (the single configured source of truth),
so the vision upload, quality-analysis upload and the frontend pre-flight mirror all describe
the same number.

Behaviour:
* If ``Content-Length`` is present it is checked before the request is routed; an oversized
  request is answered with HTTP 413 without reading or buffering the body.
* For chunked/streaming requests the incoming ``http.request`` chunks are counted as the
  downstream application consumes them.  As soon as the running total exceeds the limit the
  middleware stops forwarding data by raising an ``HTTPException(413)``; FastAPI re-raises
  HTTP exceptions raised while parsing the form and returns a normal 413 JSON response.
* Non-HTTP scopes (lifespan, websocket) are passed through unchanged.

The middleware never stores the body itself, so an oversized upload is rejected without
buffering the whole request in memory.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("anvaya_nova_upload_limit")


class UploadSizeLimitMiddleware:
    """Reject request bodies larger than ``max_upload_bytes``."""

    def __init__(self, app: ASGIApp, max_upload_bytes: int) -> None:
        self.app = app
        self.max_upload_bytes = max(0, int(max_upload_bytes))

    def _too_large_detail(self) -> dict[str, Any]:
        limit_mb = self.max_upload_bytes / (1024 * 1024)
        return {
            "code": "payload_too_large",
            "message": (
                f"Upload exceeds the maximum allowed size of {limit_mb:g} MB "
                f"({self.max_upload_bytes} bytes)."
            ),
            "max_upload_bytes": self.max_upload_bytes,
        }

    async def _send_too_large(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
        detail: Optional[Any] = None,
    ) -> None:
        response = JSONResponse(
            status_code=413,
            content={"detail": detail if isinstance(detail, dict) else self._too_large_detail()},
        )
        await response(scope, receive, send)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        max_bytes = self.max_upload_bytes
        path = scope.get("path", "")

        # Fast path: reject a declared oversized body before routing or multipart parsing.
        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        declared_header = headers.get(b"content-length")
        if declared_header is not None:
            try:
                declared_length = int(declared_header)
            except (TypeError, ValueError):
                declared_length = None
            if declared_length is not None and declared_length > max_bytes:
                logger.warning(
                    "Rejected oversized request to %s: Content-Length %s exceeds %s bytes",
                    path,
                    declared_length,
                    max_bytes,
                )
                await self._send_too_large(scope, receive, send)
                return

        received_bytes = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received_bytes
            message = await receive()
            if message["type"] == "http.request":
                body = message.get("body", b"")
                received_bytes += len(body)
                if received_bytes > max_bytes:
                    logger.warning(
                        "Rejected oversized streamed request to %s after %s bytes (limit %s)",
                        path,
                        received_bytes,
                        max_bytes,
                    )
                    # FastAPI re-raises HTTPException raised during form parsing, which turns
                    # this into a normal 413 response. The fallback below covers bare ASGI apps.
                    raise HTTPException(status_code=413, detail=self._too_large_detail())
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except HTTPException as exc:
            if exc.status_code == 413 and not response_started:
                await self._send_too_large(scope, receive, send, exc.detail)
                return
            raise
