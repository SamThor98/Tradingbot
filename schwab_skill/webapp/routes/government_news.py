"""Read-only government-news headlines for the local dashboard.

Display only. No orders, no sizing, no scanner changes.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Query

from ..recovery_map import map_failure as _map_failure
from ..schemas import ApiResponse

LOG = logging.getLogger(__name__)

router = APIRouter(tags=["government-news"])

SKILL_DIR = Path(__file__).resolve().parent.parent.parent
_NEWS_TTL_SEC = 120.0
_SNAPSHOT_PATH = SKILL_DIR / ".runtime" / "government_news_snapshot.json"
_news_lock = threading.Lock()
_news_cache: dict[str, Any] = {"at": 0.0, "payload": None, "refreshing": False, "loaded_disk": False}


def _ok(data: Any = None) -> ApiResponse:
    return ApiResponse(ok=True, data=data)


def _err(endpoint: str, exc: Exception) -> ApiResponse:
    mapped = _map_failure(str(exc), source=endpoint)
    headline = f"{mapped.get('title', 'Error')}: {mapped.get('summary', 'Something went wrong.')}"
    raw = str(mapped.get("raw_error") or "").strip()
    summary = str(mapped.get("summary") or "")
    err_out = headline
    if raw and raw.lower() not in summary.lower():
        err_out = f"{headline} — {raw[:220]}"
    return ApiResponse(ok=False, error=err_out, data={"recovery": mapped})


def _pending_payload() -> dict[str, Any]:
    return {
        "items": [],
        "source": "pending",
        "freshness": "pending",
        "cache_age_sec": None,
        "disclaimer": "Headline compute is running in the background. This panel does not trade.",
        "needs": ["Wait for the background headline refresh, then reload this panel."],
    }


def _read_snapshot() -> dict[str, Any] | None:
    try:
        if not _SNAPSHOT_PATH.exists():
            return None
        payload = json.loads(_SNAPSHOT_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None
    return payload if isinstance(payload, dict) else None


def _write_snapshot(payload: dict[str, Any]) -> None:
    try:
        _SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
        _SNAPSHOT_PATH.write_text(json.dumps(payload, default=str), encoding="utf-8")
    except Exception:
        pass


def _hydrate_disk_snapshot() -> None:
    with _news_lock:
        if _news_cache.get("loaded_disk"):
            return
        _news_cache["loaded_disk"] = True
        if isinstance(_news_cache.get("payload"), dict):
            return
    snap = _read_snapshot()
    if not isinstance(snap, dict):
        return
    with _news_lock:
        if not isinstance(_news_cache.get("payload"), dict):
            _news_cache["payload"] = snap
            _news_cache["at"] = 0.0


def _store_payload(payload: dict[str, Any]) -> None:
    with _news_lock:
        _news_cache["payload"] = payload
        _news_cache["at"] = time.monotonic()
    _write_snapshot(payload)


def _refresh_government_news() -> None:
    try:
        from core.government_news import build_government_news

        payload = build_government_news(SKILL_DIR)
        if isinstance(payload, dict):
            _store_payload(payload)
    except Exception as exc:
        LOG.warning("government news background refresh failed: %s", exc)
        with _news_lock:
            if not isinstance(_news_cache.get("payload"), dict):
                _news_cache["payload"] = {
                    "items": [],
                    "source": "error",
                    "freshness": "error",
                    "cache_age_sec": None,
                    "disclaimer": "Headline refresh failed. This panel does not trade.",
                    "needs": ["Retry the headline panel after checking provider credentials."],
                }
                _news_cache["at"] = time.monotonic()
    finally:
        with _news_lock:
            _news_cache["refreshing"] = False


def _start_refresh() -> None:
    with _news_lock:
        if _news_cache.get("refreshing"):
            return
        _news_cache["refreshing"] = True
    threading.Thread(target=_refresh_government_news, daemon=True, name="gov-news-refresh").start()


@router.get("/api/government-news", response_model=ApiResponse)
def government_news(wait: bool = Query(default=False)) -> ApiResponse:
    try:
        from core.government_news import build_government_news

        _hydrate_disk_snapshot()
        now = time.monotonic()
        with _news_lock:
            cached = _news_cache.get("payload")
            age = now - float(_news_cache.get("at") or 0.0)
            refreshing = bool(_news_cache.get("refreshing"))
        if isinstance(cached, dict) and (cached.get("source") == "error" or cached.get("freshness") == "error"):
            if not refreshing:
                _start_refresh()
            out = dict(cached)
            out["freshness"] = "error"
            return _ok(out)
        if isinstance(cached, dict) and age < _NEWS_TTL_SEC and float(_news_cache.get("at") or 0.0) > 0:
            out = dict(cached)
            out["freshness"] = "cached"
            out["cache_age_sec"] = round(age, 3)
            return _ok(out)
        if isinstance(cached, dict):
            if not refreshing:
                _start_refresh()
            out = dict(cached)
            out["freshness"] = "stale"
            out["cache_age_sec"] = round(age, 3) if float(_news_cache.get("at") or 0.0) > 0 else None
            return _ok(out)
        if wait:
            payload = build_government_news(SKILL_DIR)
            if isinstance(payload, dict):
                _store_payload(payload)
                payload = dict(payload)
                payload["freshness"] = "fresh"
            return _ok(payload)
        _start_refresh()
        return _ok(_pending_payload())
    except Exception as exc:
        return _err("government_news", exc)
