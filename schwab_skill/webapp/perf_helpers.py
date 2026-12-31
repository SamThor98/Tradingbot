"""Reusable dashboard performance helpers.

These stay opt-in so existing routes keep their current cache policy until
an integrator wires them. Read-only cached JSON can emit a weak ETag and
``Cache-Control: private, max-age=N`` with ``If-None-Match`` → 304.
``ServerTimingMiddleware`` records only a duration. ``BoundedTTLCache`` is a
thread-safe in-memory store for expensive read-only aggregations.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Mapping
from typing import Any

from fastapi import Request
from fastapi.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send

from .schemas import ApiResponse

_DEFAULT_MAX_AGE = 5
_ETAG_HEX_LEN = 32


def weak_etag(body: bytes) -> str:
    """Return a weak ETag derived from the response body."""
    digest = hashlib.sha256(body).hexdigest()[:_ETAG_HEX_LEN]
    return f'W/"{digest}"'


def _normalize_etag(value: str) -> str:
    token = value.strip()
    if token.startswith("W/"):
        token = token[2:].strip()
    if len(token) >= 2 and token[0] == '"' and token[-1] == '"':
        token = token[1:-1]
    return token


def etag_matches(if_none_match: str | None, etag: str) -> bool:
    """True when ``If-None-Match`` matches ``etag`` under weak comparison."""
    if not if_none_match:
        return False
    target = _normalize_etag(etag)
    if not target:
        return False
    for part in if_none_match.split(","):
        candidate = part.strip()
        if candidate == "*":
            return True
        if _normalize_etag(candidate) == target:
            return True
    return False


def cache_control_private(max_age: int) -> str:
    age = max(0, int(max_age))
    return f"private, max-age={age}"


def _payload_bytes(payload: Any) -> bytes:
    if isinstance(payload, ApiResponse):
        data = payload.model_dump(mode="json")
    elif isinstance(payload, Mapping):
        data = dict(payload)
    else:
        data = payload
    return json.dumps(data, separators=(",", ":"), default=str, ensure_ascii=True).encode("utf-8")


def cached_json_response(
    request: Request,
    payload: Any,
    *,
    max_age: int = _DEFAULT_MAX_AGE,
) -> Response:
    """JSON response with weak ETag, private Cache-Control, and 304 support."""
    body = _payload_bytes(payload)
    etag = weak_etag(body)
    headers = {
        "ETag": etag,
        "Cache-Control": cache_control_private(max_age),
        "Vary": "Authorization, Cookie, X-API-Key",
    }
    if etag_matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=headers)
    return Response(content=body, media_type="application/json", headers=headers)


class ServerTimingMiddleware:
    """ASGI middleware that adds ``Server-Timing: app;dur=<ms>``.

    The header carries only elapsed milliseconds. Paths, query strings,
    headers, and bodies are never copied into it.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()

        async def send_wrapper(message: dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                elapsed_ms = (time.perf_counter() - started) * 1000.0
                headers = list(message.get("headers") or [])
                existing = {name.lower() for name, _value in headers}
                if b"server-timing" not in existing:
                    headers.append((b"server-timing", f"app;dur={elapsed_ms:.1f}".encode("ascii")))
                    message = dict(message)
                    message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


def install_server_timing(app: Any) -> None:
    """Attach ``ServerTimingMiddleware`` to a FastAPI/Starlette app."""
    app.add_middleware(ServerTimingMiddleware)


class BoundedTTLCache:
    """Thread-safe LRU cache with a hard maxsize and per-entry TTL."""

    def __init__(
        self,
        *,
        maxsize: int = 128,
        ttl_seconds: float = 5.0,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if int(maxsize) < 1:
            raise ValueError("maxsize must be >= 1")
        if float(ttl_seconds) <= 0:
            raise ValueError("ttl_seconds must be > 0")
        self.maxsize = int(maxsize)
        self.ttl_seconds = float(ttl_seconds)
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._data: OrderedDict[str, tuple[float, Any]] = OrderedDict()

    def _purge_expired_locked(self, now: float) -> None:
        expired = [key for key, (expires_at, _value) in self._data.items() if expires_at <= now]
        for key in expired:
            del self._data[key]

    def get(self, key: str, default: Any = None) -> Any:
        now = self._clock()
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return default
            expires_at, value = item
            if expires_at <= now:
                del self._data[key]
                return default
            self._data.move_to_end(key)
            return value

    def set(self, key: str, value: Any) -> None:
        now = self._clock()
        with self._lock:
            self._purge_expired_locked(now)
            if key in self._data:
                del self._data[key]
            elif len(self._data) >= self.maxsize:
                self._data.popitem(last=False)
            self._data[key] = (now + self.ttl_seconds, value)

    def delete(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()

    def __len__(self) -> int:
        now = self._clock()
        with self._lock:
            self._purge_expired_locked(now)
            return len(self._data)

    def __contains__(self, key: object) -> bool:
        if not isinstance(key, str):
            return False
        sentinel = object()
        return self.get(key, sentinel) is not sentinel
