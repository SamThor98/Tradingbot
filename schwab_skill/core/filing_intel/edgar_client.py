"""Shared SEC EDGAR HTTP client with rate limits, retries, and host checks."""

from __future__ import annotations

import logging
import threading
import time
from email.utils import parsedate_to_datetime
from typing import Any, Callable
from urllib.parse import urlparse

import requests

LOG = logging.getLogger(__name__)

ALLOWED_HOSTS = frozenset({"www.sec.gov", "data.sec.gov"})
RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
BACKOFF_SEC = (1.0, 2.0, 4.0, 8.0)
MAX_BYTES = 25_000_000
DEFAULT_TIMEOUT = 25.0

JsonFetcher = Callable[[str], dict[str, Any]]
BytesFetcher = Callable[[str], bytes]


class EdgarError(RuntimeError):
    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.code = code
        self.detail = detail or code


class RateLimiter:
    """Minimum-spacing limiter shared across threads."""

    def __init__(
        self, rps: float = 6.0, sleeper: Callable[[float], None] | None = None, clock: Callable[[], float] | None = None
    ) -> None:
        self.min_interval = 1.0 / max(0.5, float(rps))
        self._lock = threading.Lock()
        self._next = 0.0
        self._sleep = sleeper or time.sleep
        self._clock = clock or time.monotonic

    def wait(self) -> None:
        with self._lock:
            now = self._clock()
            delay = self._next - now
            if delay > 0:
                self._sleep(delay)
                now = self._clock()
            self._next = max(now, self._next) + self.min_interval


class EdgarClient:
    def __init__(
        self,
        user_agent: str,
        *,
        rps: float = 6.0,
        session: requests.Session | None = None,
        limiter: RateLimiter | None = None,
        sleeper: Callable[[float], None] | None = None,
    ) -> None:
        self.user_agent = (user_agent or "").strip()
        self.session = session or requests.Session()
        self.limiter = limiter or RateLimiter(rps=rps, sleeper=sleeper)
        self.sleeper = sleeper or time.sleep
        self.requests_made = 0
        self.forbidden = False

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "User-Agent": self.user_agent,
            "Accept-Encoding": "gzip, deflate",
        }
        if extra:
            headers.update(extra)
        return headers

    def _check_url(self, url: str) -> None:
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
            raise EdgarError("host_not_allowed", parsed.hostname or "")

    def _retry_after(self, response: requests.Response, attempt: int) -> float:
        raw = str(response.headers.get("Retry-After") or "").strip()
        if raw:
            try:
                return max(0.0, float(raw))
            except ValueError:
                try:
                    when = parsedate_to_datetime(raw)
                    return max(0.0, when.timestamp() - time.time())
                except (TypeError, ValueError, OverflowError):
                    pass
        return BACKOFF_SEC[min(attempt, len(BACKOFF_SEC) - 1)]

    def request(
        self,
        url: str,
        *,
        extra_headers: dict[str, str] | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> requests.Response:
        if not self.user_agent:
            raise EdgarError("edgar_user_agent_missing")
        if self.forbidden:
            raise EdgarError("forbidden")
        self._check_url(url)
        last_error: Exception | None = None
        for attempt in range(5):
            self.limiter.wait()
            self.requests_made += 1
            try:
                response = self.session.get(
                    url,
                    headers=self._headers(extra_headers),
                    timeout=timeout,
                    allow_redirects=False,
                )
            except requests.RequestException as exc:
                last_error = exc
                if attempt >= 4:
                    raise EdgarError("fetch_failed", str(exc)) from exc
                self.sleeper(BACKOFF_SEC[min(attempt, len(BACKOFF_SEC) - 1)])
                continue
            if response.is_redirect or response.is_permanent_redirect:
                location = response.headers.get("Location") or ""
                self._check_url(location if location.startswith("https://") else f"https://www.sec.gov{location}")
                url = location if location.startswith("https://") else f"https://www.sec.gov{location}"
                continue
            if response.status_code == 403:
                self.forbidden = True
                raise EdgarError("forbidden", "HTTP 403")
            if response.status_code == 404:
                raise EdgarError("not_found", "HTTP 404")
            if response.status_code in RETRY_STATUSES:
                if attempt >= 4:
                    raise EdgarError("retry_exhausted", f"HTTP {response.status_code}")
                self.sleeper(self._retry_after(response, attempt))
                continue
            if response.status_code >= 400:
                raise EdgarError("http_error", f"HTTP {response.status_code}")
            if len(response.content) > MAX_BYTES:
                raise EdgarError("response_too_large")
            return response
        raise EdgarError("fetch_failed", str(last_error or "unknown"))

    def get_bytes(self, url: str, *, extra_headers: dict[str, str] | None = None) -> bytes:
        return self.request(url, extra_headers=extra_headers).content

    def get_json(self, url: str, *, extra_headers: dict[str, str] | None = None) -> dict[str, Any]:
        response = self.request(url, extra_headers=extra_headers)
        data = response.json()
        if not isinstance(data, dict):
            raise EdgarError("malformed", "SEC response was not a JSON object")
        return data

    def get_text(self, url: str) -> str:
        return self.get_bytes(url).decode("utf-8", errors="replace")
