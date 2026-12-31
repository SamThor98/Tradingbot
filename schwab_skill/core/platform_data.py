"""Shared cache, clocks, and fail-closed envelopes for free platform data streams.

Reads and writes stay under ``TRADINGBOT_PLATFORM_DATA_DIR`` (default outside
the repo). Dashboard GET handlers read cache only and never invent numbers.
Missing cache returns ``no_data_yet``. Network refresh belongs to the offline
refresh script.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from core.point_in_time import market_today

LOG = logging.getLogger(__name__)

TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SEC_USER_AGENT = "Sam Thoresen samthoresen1@gmail.com"
PUBLIC_USER_AGENT = SEC_USER_AGENT
STATUS_OK = "ok"
STATUS_NO_DATA = "no_data_yet"
STATUS_INVALID = "invalid"
HTTP_TIMEOUT_SEC = 30.0
MAX_DOWNLOAD_BYTES = 8_000_000


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_as_of(value: str | None) -> str | None:
    if value is None or str(value).strip() == "":
        return market_today()
    text = str(value).strip()
    if not ISO_DATE_RE.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return None


def normalize_ticker(value: str | None) -> str | None:
    text = str(value or "").strip().upper()
    if not TICKER_RE.fullmatch(text):
        return None
    return text


def platform_data_dir(skill_dir: Path | None = None) -> Path:
    from config import get_platform_data_dir

    path = Path(get_platform_data_dir(skill_dir))
    path.mkdir(parents=True, exist_ok=True)
    return path


def allow_fetch(skill_dir: Path | None = None) -> bool:
    from config import get_platform_data_allow_fetch

    return bool(get_platform_data_allow_fetch(skill_dir))


def cache_path(*parts: str, skill_dir: Path | None = None) -> Path:
    root = platform_data_dir(skill_dir).resolve()
    candidate = root.joinpath(*parts).resolve()
    if root not in candidate.parents and candidate != root:
        raise ValueError("cache path escaped platform data root")
    return candidate


def read_json(path: Path) -> Any | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Platform cache read failed for %s: %s", path.name, exc)
        return None


def write_json(path: Path, payload: Any) -> None:
    from _io_utils import atomic_write_json

    atomic_write_json(path, payload)


def write_text(path: Path, text: str) -> None:
    from _io_utils import atomic_write_text

    atomic_write_text(path, text)


def no_data(
    *,
    stream: str,
    as_of: str | None,
    source: str,
    reason: str = STATUS_NO_DATA,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "status": STATUS_NO_DATA if reason == STATUS_NO_DATA else reason,
        "reason": reason,
        "stream": stream,
        "as_of": as_of,
        "source": source,
        "retrieved_at": None,
        "message": "no data yet",
    }
    if extra:
        payload.update(extra)
    return payload


def invalid(*, stream: str, reason: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "status": STATUS_INVALID,
        "reason": reason,
        "stream": stream,
        "as_of": None,
        "source": None,
        "retrieved_at": None,
        "message": reason,
    }
    if extra:
        payload.update(extra)
    return payload


def http_get(url: str, *, user_agent: str = PUBLIC_USER_AGENT, timeout: float = HTTP_TIMEOUT_SEC) -> bytes:
    req = Request(url, headers={"User-Agent": user_agent, "Accept": "*/*"})
    try:
        with urlopen(req, timeout=timeout) as resp:
            data = resp.read(MAX_DOWNLOAD_BYTES + 1)
    except HTTPError as exc:
        raise RuntimeError(f"http_{exc.code}") from exc
    except URLError as exc:
        raise RuntimeError("fetch_failed") from exc
    if len(data) > MAX_DOWNLOAD_BYTES:
        raise RuntimeError("response_too_large")
    return data


def stamp(
    payload: dict[str, Any],
    *,
    as_of: str,
    source: str,
    retrieved_at: str | None,
    status: str = STATUS_OK,
) -> dict[str, Any]:
    payload["status"] = status
    payload["as_of"] = as_of
    payload["source"] = source
    payload["retrieved_at"] = retrieved_at
    payload.setdefault("reason", None)
    return payload
