"""Nightly SEC SIC profile cache for the capital-flow scanner universe.

Fetches free SEC submissions profiles through the shared EDGAR client, which
sends the configured User-Agent and respects the SEC request-rate cap.
Only tickers whose profile is missing a SIC are fetched, so a nightly pass
picks up new scanner-universe names without refetching the whole universe.
"""

from __future__ import annotations

import json
import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

_LOCK = threading.Lock()
_THREAD: threading.Thread | None = None
_LAST_DAY: str | None = None


def _profile_dir() -> Path:
    return Path.home() / ".tradingbot" / "platform_data" / "secdata" / "profile"


def _profile_has_sic(ticker: str) -> bool:
    path = _profile_dir() / f"{ticker}.json"
    if not path.is_file():
        return False
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        return False
    if not isinstance(payload, dict):
        return False
    return bool(str(payload.get("sic") or "").strip() or str(payload.get("sic_description") or "").strip())


def scanner_universe_tickers() -> list[str]:
    from core.capital_flow_scanner import (
        compact_dir_from_env,
        discover_universe,
        price_cache_dir_from_env,
    )

    rows = discover_universe(compact_dir_from_env(), price_cache_dir_from_env())
    return [str(row.get("ticker") or "").upper() for row in rows if row.get("ticker")]


def refresh_scanner_sic_profiles(
    *,
    skill_dir: Path | None = None,
    tickers: list[str] | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    """Cache SEC submissions profiles for scanner-universe tickers missing SIC."""
    from core.secdata.identity import load_ticker_index
    from core.secdata.profile import build_profile

    names = [t.strip().upper() for t in (tickers if tickers is not None else scanner_universe_tickers()) if str(t).strip()]
    missing = [t for t in names if not _profile_has_sic(t)]
    index = load_ticker_index(skill_dir, allow_fetch=True, force=False)
    fetched = 0
    filled = 0
    not_in_index = 0
    no_sic = 0
    errors = 0
    attempted = 0
    for ticker in missing:
        if limit is not None and attempted >= limit:
            break
        if ticker not in index:
            not_in_index += 1
            continue
        attempted += 1
        try:
            payload = build_profile(ticker, skill_dir=skill_dir, allow_fetch=True, force=False)
        except Exception as exc:
            errors += 1
            LOG.warning("SIC profile refresh failed for %s: %s", ticker, type(exc).__name__)
            continue
        fetched += 1
        if isinstance(payload, dict) and (str(payload.get("sic") or "").strip() or str(payload.get("sic_description") or "").strip()):
            filled += 1
        else:
            no_sic += 1
    return {
        "universe": len(names),
        "missing_before": len(missing),
        "fetched": fetched,
        "filled": filled,
        "not_in_sec_index": not_in_index,
        "no_sic": no_sic,
        "errors": errors,
    }


def tick_scanner_sic_refresh(skill_dir: Path | None = None, now_ct: datetime | None = None) -> dict[str, Any]:
    """Start at most one background SIC refresh per Chicago day, outside the close blackout."""
    global _THREAD, _LAST_DAY
    from core.capital_flow_scanner import chicago_now, in_close_blackout

    current = chicago_now(now_ct)
    if in_close_blackout(current):
        return {"skipped": True, "reason": "close_blackout"}
    day = current.date().isoformat()
    with _LOCK:
        if _LAST_DAY == day:
            return {"skipped": True, "reason": "already_ran", "day": day}
        if _THREAD is not None and _THREAD.is_alive():
            return {"skipped": True, "reason": "already_running"}
        _LAST_DAY = day

        def _go() -> None:
            try:
                result = refresh_scanner_sic_profiles(skill_dir=skill_dir)
                LOG.info("Scanner SIC profile refresh: %s", result)
            except Exception as exc:
                LOG.warning("Scanner SIC profile refresh failed: %s", exc)

        thread = threading.Thread(target=_go, daemon=True, name="scanner-sic-refresh")
        _THREAD = thread
        thread.start()
    return {"skipped": False, "started": True, "day": day}
