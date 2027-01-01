"""Curated in-memory TTL response cache for heavy read-only dashboard GET routes.

Keeps repeat and concurrent dashboard loads fast without altering route semantics
or caching writes, errors, or explicit refresh requests.
"""

from __future__ import annotations

import os
import threading
import time
from collections import OrderedDict
from urllib.parse import parse_qsl

from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Prefix -> TTL seconds. Matched longest-prefix first on GET /api/...
CACHE_TTL_RULES: tuple[tuple[str, float], ...] = (
    ("/api/iwm-gate", 30.0),
    ("/api/ready-bench", 30.0),
    ("/api/bench-health", 60.0),
    ("/api/verdict/", 30.0),
    ("/api/data/health", 60.0),
    ("/api/platform/data-health", 60.0),
    ("/api/platform/refresh/status", 30.0),
    ("/api/os/data-health", 60.0),
    ("/api/os/home", 30.0),
    ("/api/job-heartbeat", 30.0),
    ("/api/data-provider/status", 30.0),
    ("/api/filing-intel/status", 60.0),
    ("/api/filing-intel/floor-screen", 60.0),
    ("/api/filing-intel/watchlist", 60.0),
    ("/api/filing-intel/events", 45.0),
    ("/api/filing-intel/ticker/", 60.0),
    ("/api/ticker-hub/", 30.0),
    ("/api/research-briefs/", 60.0),
    ("/api/catalyst-countdown", 30.0),
    ("/api/catalyst-calendar", 30.0),
    ("/api/catalyst-scorecard", 30.0),
    ("/api/catalyst-journal", 20.0),
    ("/api/catalyst-impact", 60.0),
    ("/api/four-pillar-screener", 60.0),
    ("/api/capital-flow-scanner", 60.0),
    ("/api/data/profile/", 120.0),
    ("/api/data/fundamentals/", 120.0),
    ("/api/data/earnings/", 120.0),
    ("/api/data/insiders/", 60.0),
    ("/api/data/institutions/", 120.0),
    ("/api/chart/", 30.0),
    ("/api/operator-desk/status", 30.0),
    ("/api/tab-agents", 30.0),
    ("/api/tab-agent/", 30.0),
    ("/api/research-desk/alpha-digest", 60.0),
    ("/api/research-desk/alpha-disposition-evidence", 60.0),
    ("/api/backtest-study", 30.0),
    ("/api/signal-lab/signals", 30.0),
    ("/api/government-news", 60.0),
    ("/api/ablation/status", 60.0),
)

_BYPASS_PARAMS = frozenset({"refresh", "force", "nocache", "no_cache"})
_MAX_ENTRIES = 512
_MAX_BODY_BYTES = 2 * 1024 * 1024


def ttl_for_path(path: str) -> float | None:
    """Return TTL seconds for a cacheable GET path, or None."""
    for prefix, ttl in CACHE_TTL_RULES:
        if prefix.endswith("/"):
            if path.startswith(prefix):
                return ttl
        elif path == prefix:
            return ttl
    return None


def _has_bypass_param(query_bytes: bytes) -> bool:
    if not query_bytes:
        return False
    for k, v in parse_qsl(query_bytes.decode("latin-1"), keep_blank_values=True):
        if k.lower() in _BYPASS_PARAMS and v.lower() not in ("", "0", "false"):
            return True
    return False


class _CacheStore:
    def __init__(self, maxsize: int = _MAX_ENTRIES) -> None:
        self._maxsize = maxsize
        self._lock = threading.Lock()
        self._items: OrderedDict[str, tuple[float, int, list[tuple[bytes, bytes]], bytes]] = OrderedDict()

    def get(self, key: str) -> tuple[int, list[tuple[bytes, bytes]], bytes] | None:
        now = time.monotonic()
        with self._lock:
            entry = self._items.get(key)
            if entry is None:
                return None
            exp, status, headers, body = entry
            if exp <= now:
                del self._items[key]
                return None
            self._items.move_to_end(key)
            return status, headers, body

    def set(self, key: str, ttl: float, status: int, headers: list[tuple[bytes, bytes]], body: bytes) -> None:
        now = time.monotonic()
        with self._lock:
            if key in self._items:
                del self._items[key]
            elif len(self._items) >= self._maxsize:
                self._items.popitem(last=False)
            self._items[key] = (now + ttl, status, headers, body)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


API_RESPONSE_CACHE = _CacheStore()


class ApiTTLCacheMiddleware:
    """Short-TTL in-memory cache for read-only dashboard GET JSON endpoints."""

    def __init__(self, app: ASGIApp, *, force_enable: bool | None = None) -> None:
        self.app = app
        self._force_enable = force_enable

    def _is_enabled(self) -> bool:
        if self._force_enable is not None:
            return self._force_enable
        if os.getenv("TB_DISABLE_API_CACHE", "").strip().lower() in ("1", "true", "yes"):
            return False
        if os.getenv("PYTEST_CURRENT_TEST"):
            return False
        return True

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method") != "GET" or not self._is_enabled():
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        ttl = ttl_for_path(path)
        query_bytes = scope.get("query_string", b"")
        if ttl is None or _has_bypass_param(query_bytes):
            await self.app(scope, receive, send)
            return

        key = f"{path}?{query_bytes.decode('latin-1')}"
        cached = API_RESPONSE_CACHE.get(key)
        if cached is not None:
            status, headers, body = cached
            out_headers = [(k, v) for k, v in headers if k.lower() not in (b"x-cache", b"content-length")]
            out_headers.append((b"x-cache", b"HIT"))
            out_headers.append((b"content-length", str(len(body)).encode("ascii")))
            await send({"type": "http.response.start", "status": status, "headers": out_headers})
            await send({"type": "http.response.body", "body": body, "more_body": False})
            return

        status_code = 0
        resp_headers: list[tuple[bytes, bytes]] = []
        chunks: list[bytes] = []
        total_bytes = 0
        cacheable = True

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code, resp_headers, total_bytes, cacheable
            if message["type"] == "http.response.start":
                status_code = int(message.get("status", 0))
                resp_headers = list(message.get("headers") or [])
                ctype = next((v.decode("latin-1").lower() for k, v in resp_headers if k.lower() == b"content-type"), "")
                if status_code != 200 or "application/json" not in ctype:
                    cacheable = False
                else:
                    msg_headers = [(k, v) for k, v in resp_headers if k.lower() != b"x-cache"]
                    msg_headers.append((b"x-cache", b"MISS"))
                    message = {**message, "headers": msg_headers}
            elif message["type"] == "http.response.body" and cacheable:
                chunk = bytes(message.get("body") or b"")
                total_bytes += len(chunk)
                if total_bytes <= _MAX_BODY_BYTES:
                    chunks.append(chunk)
                else:
                    cacheable = False
                    chunks.clear()
                if not message.get("more_body", False) and cacheable:
                    API_RESPONSE_CACHE.set(key, ttl, status_code, resp_headers, b"".join(chunks))
            await send(message)

        await self.app(scope, receive, send_wrapper)
