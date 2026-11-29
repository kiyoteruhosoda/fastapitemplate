"""Refuse request bodies larger than a per-path limit with 413 (ADR-0109).

FastAPI reads the whole body before any dependency runs, so a limit checked in the endpoint would
come after the memory is already spent. This wraps ``receive`` instead: a ``Content-Length`` over the
limit is refused before reading anything, and a body without one (chunked) is refused as soon as the
bytes read so far exceed it.

The refusal is an ``HTTPException``: FastAPI re-raises those from the body reading (anything else
becomes a 400), so the usual handler answers and logs it like any other failed request.
"""

from __future__ import annotations

from collections.abc import Mapping

from fastapi import HTTPException, status
from starlette.types import ASGIApp, Message, Receive, Scope, Send

#: Error code of the 413 response
PAYLOAD_TOO_LARGE = "payload_too_large"


def _too_large() -> HTTPException:
    return HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail={"error": PAYLOAD_TOO_LARGE})


def _declared_length(scope: Scope) -> int | None:
    for name, value in scope.get("headers", ()):
        if name == b"content-length":
            text = value.decode("latin-1").strip()
            return int(text) if text.isdigit() else None
    return None


class _LimitedBody:
    """``receive`` that counts the body bytes and raises once they exceed *limit*."""

    def __init__(self, receive: Receive, limit: int, declared: int | None) -> None:
        self._receive = receive
        self._limit = limit
        self._declared = declared
        self._received = 0

    async def __call__(self) -> Message:
        if self._declared is not None and self._declared > self._limit:
            raise _too_large()
        message = await self._receive()
        if message["type"] == "http.request":
            self._received += len(message.get("body", b""))
            if self._received > self._limit:
                raise _too_large()
        return message


class RequestBodyLimitMiddleware:
    """Pure ASGI middleware. *limits* maps an exact request path to its largest body in bytes."""

    def __init__(self, app: ASGIApp, limits: Mapping[str, int]) -> None:
        self.app = app
        self._limits = dict(limits)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        limit = self._limits.get(scope.get("path", "")) if scope["type"] == "http" else None
        if limit is None:
            await self.app(scope, receive, send)
            return
        await self.app(scope, _LimitedBody(receive, limit, _declared_length(scope)), send)


__all__ = ["PAYLOAD_TOO_LARGE", "RequestBodyLimitMiddleware"]
