"""Refresh adapters that connect the wave-6 refresh runner and dataops jobs
to the free SEC and market-data streams. Research only; $0 sources; no orders.

The runner looks for refresh_* callables. The SEC stream builders are named
build_* and live under core.secdata; the market streams expose
refresh_short_interest, refresh_series and submission loaders. These adapters
translate one into the other.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Callable

SKILL_DIR = Path(__file__).resolve().parents[1]


def _as_of_text(as_of: Any) -> str | None:
    if as_of is None:
        return None
    if isinstance(as_of, datetime):
        return as_of.date().isoformat()
    text = str(as_of).strip()
    return text[:10] or None


def _tickers(tickers: Any, skill_dir: Path | None) -> list[str]:
    if tickers:
        return [str(t).strip().upper() for t in tickers if str(t).strip()]
    try:
        from platform_refresh import load_bench_tickers

        return list(load_bench_tickers(skill_dir or SKILL_DIR))
    except Exception:
        return []


def _status_of(payload: Any) -> str:
    if not isinstance(payload, dict):
        return "error"
    return str(payload.get("status") or "ok").strip().lower()


def _pick(kwargs: dict[str, Any]) -> dict[str, Any]:
    return {
        "tickers": kwargs.get("tickers"),
        "skill_dir": kwargs.get("skill_dir"),
        "as_of": kwargs.get("as_of"),
        "dry_run": bool(kwargs.get("dry_run", False)),
    }


def _run_ticker_builder(
    stream: str,
    builder: Callable[..., Any],
    *,
    tickers: Any = None,
    skill_dir: Path | None = None,
    as_of: Any = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    root = skill_dir or SKILL_DIR
    names = _tickers(tickers, root)
    cutoff = _as_of_text(as_of)
    if not names:
        return {"status": "unavailable", "reason": "empty_universe", "items_updated": 0, "as_of": cutoff, "cost_usd": 0.0}
    if dry_run:
        return {"status": "ok", "reason": "dry_run", "items_updated": 0, "as_of": cutoff, "cost_usd": 0.0}
    updated = 0
    missing = 0
    errors: list[str] = []
    for ticker in names:
        try:
            payload = builder(ticker, skill_dir=root, as_of=cutoff, allow_fetch=True, force=True)
        except TypeError:
            try:
                payload = builder(ticker, skill_dir=root, as_of=cutoff, allow_fetch=True)
            except Exception as exc:
                errors.append(f"{ticker}:{type(exc).__name__}")
                continue
        except Exception as exc:  # one bad ticker must not stop the stream
            errors.append(f"{ticker}:{type(exc).__name__}")
            continue
        status = _status_of(payload)
        if status in {"ok", "partial"}:
            updated += 1
        elif status in {"no_data", "no data yet", "unavailable"}:
            missing += 1
        else:
            errors.append(f"{ticker}:{status}")
    if updated:
        status = "ok"
    elif errors and not missing:
        status = "error"
    else:
        status = "unavailable"
    return {
        "status": status,
        "stream": stream,
        "items_updated": updated,
        "missing": missing,
        "as_of": cutoff,
        "cost_usd": 0.0,
        "error": "; ".join(errors[:5]) or None,
        "reason": None if updated else ("no data yet" if missing else "refresh_failed"),
    }


def refresh_form4(**kwargs: Any) -> dict[str, Any]:
    from core.secdata.insiders import build_insiders

    return _run_ticker_builder("form4", build_insiders, **_pick(kwargs))


def refresh_13f(**kwargs: Any) -> dict[str, Any]:
    from core.secdata.institutions import build_institutions

    return _run_ticker_builder("13f", build_institutions, **_pick(kwargs))


def refresh_xbrl_fundamentals(**kwargs: Any) -> dict[str, Any]:
    from core.secdata.fundamentals import build_fundamentals

    return _run_ticker_builder("xbrl", build_fundamentals, **_pick(kwargs))


refresh_xbrl = refresh_xbrl_fundamentals


def refresh_sic(**kwargs: Any) -> dict[str, Any]:
    from core.secdata.profile import build_profile

    picked = _pick(kwargs)
    if picked.get("tickers"):
        return _run_ticker_builder("sic", build_profile, **picked)
    if picked.get("dry_run"):
        return {"status": "ok", "reason": "dry_run", "items_updated": 0, "cost_usd": 0.0}
    from core.scanner_sic_refresh import refresh_scanner_sic_profiles

    result = refresh_scanner_sic_profiles(skill_dir=picked.get("skill_dir"))
    filled = int(result.get("filled") or 0)
    return {
        "status": "ok" if filled or int(result.get("missing_before") or 0) == 0 else "unavailable",
        "stream": "sic",
        "items_updated": filled,
        "missing": int(result.get("not_in_sec_index") or 0) + int(result.get("no_sic") or 0),
        "as_of": _as_of_text(picked.get("as_of")),
        "cost_usd": 0.0,
        "error": None,
        "reason": None,
    }


def refresh_short_interest(**kwargs: Any) -> dict[str, Any]:
    from core.platform_short_interest import refresh_short_interest as _refresh

    root = kwargs.get("skill_dir") or SKILL_DIR
    cutoff = _as_of_text(kwargs.get("as_of"))
    if kwargs.get("dry_run"):
        return {"status": "ok", "reason": "dry_run", "items_updated": 0, "cost_usd": 0.0}
    payload = _refresh(as_of=cutoff, skill_dir=root)
    if not payload:
        return {"status": "unavailable", "reason": "no data yet", "items_updated": 0, "cost_usd": 0.0}
    rows = payload.get("row_count")
    return {
        "status": "ok",
        "items_updated": int(rows or 0),
        "as_of": payload.get("settlement_date") or cutoff,
        "cost_usd": 0.0,
    }


refresh_finra = refresh_short_interest


def refresh_fred_macro(**kwargs: Any) -> dict[str, Any]:
    from core.platform_macro_supplement import SERIES, refresh_series

    root = kwargs.get("skill_dir") or SKILL_DIR
    if kwargs.get("dry_run"):
        return {"status": "ok", "reason": "dry_run", "items_updated": 0, "cost_usd": 0.0}
    updated = 0
    for spec in SERIES:
        try:
            rec = refresh_series(spec["id"], skill_dir=root)
        except Exception:
            rec = None
        if rec is not None:
            updated += 1
    return {
        "status": "ok" if updated else "unavailable",
        "items_updated": updated,
        "cost_usd": 0.0,
        "reason": None if updated else "no data yet",
    }


refresh_fred = refresh_fred_macro


def refresh_earnings_dates(**kwargs: Any) -> dict[str, Any]:
    from core.platform_earnings import load_company_tickers, load_submissions

    root = kwargs.get("skill_dir") or SKILL_DIR
    names = _tickers(kwargs.get("tickers"), root)
    if not names:
        return {"status": "unavailable", "reason": "empty_universe", "items_updated": 0, "cost_usd": 0.0}
    if kwargs.get("dry_run"):
        return {"status": "ok", "reason": "dry_run", "items_updated": 0, "cost_usd": 0.0}
    load_company_tickers(skill_dir=root, fetch=True)
    updated = 0
    for ticker in names:
        try:
            payload, _origin = load_submissions(ticker, skill_dir=root, fetch=True)
        except Exception:
            payload = None
        if payload:
            updated += 1
    return {"status": "ok" if updated else "unavailable", "items_updated": updated, "cost_usd": 0.0}


refresh_earnings = refresh_earnings_dates


def refresh_sector_strength(**kwargs: Any) -> dict[str, Any]:
    from core.platform_sector_strength import build_sector_strength

    root = kwargs.get("skill_dir") or SKILL_DIR
    if kwargs.get("dry_run"):
        return {"status": "ok", "reason": "dry_run", "items_updated": 0, "cost_usd": 0.0}
    payload = build_sector_strength(skill_dir=root, as_of=_as_of_text(kwargs.get("as_of")))
    ok = _status_of(payload) in {"ok", "partial"}
    return {"status": "ok" if ok else "unavailable", "items_updated": 1 if ok else 0, "cost_usd": 0.0}


def refresh_universe_features(**kwargs: Any) -> dict[str, Any]:
    """Feature precompute is a batch job; report the stored feature-store status."""
    from core.feature_store import store_status

    try:
        status = store_status()
    except Exception:
        status = None
    if not isinstance(status, dict) or str(status.get("status") or "").lower() not in {"ok", "partial", "ready"}:
        return {"status": "unavailable", "reason": "no data yet", "items_updated": 0, "cost_usd": 0.0}
    count = status.get("ticker_count") or status.get("tickers") or 0
    try:
        count = int(count)
    except (TypeError, ValueError):
        count = 0
    return {"status": "ok", "items_updated": count, "cost_usd": 0.0}
