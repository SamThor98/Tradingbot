"""Pre-trade portfolio risk and overlap check. Read-only. Never places orders."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from core.trading_os.bar import load_bar
from core.trading_os.bars import THEME_TICKERS
from core.trading_os.local_bars import load_local_bars
from core.trading_os.paths import SKILL_DIR

ALLOWED_SLOTS = (3, 4, 5)
PENDING = "Pending"


def _num(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:
        return None
    return number


def themes_for(ticker: str) -> list[str]:
    symbol = ticker.upper().strip()
    return [name for name, names in THEME_TICKERS.items() if symbol in names]


def cached_sector_etf(ticker: str, skill_dir: Path | None = None) -> str | None:
    """Sector ETF from the local cache only. Never calls a live lookup."""
    from sector_strength import SECTOR_ETFS, _load_sector_cache

    symbol = ticker.upper().strip()
    if symbol in SECTOR_ETFS:
        return symbol
    cache = _load_sector_cache(skill_dir or SKILL_DIR)
    mapping = cache.get("sector_etf_by_ticker") or {}
    value = mapping.get(symbol)
    text = str(value or "").strip().upper()
    return text or None


def load_snapshot_book(db: Session) -> dict[str, Any]:
    """Latest local equity snapshot. Empty when no snapshot has been stored."""
    from webapp.models import PortfolioEquitySnapshot

    row = (
        db.query(PortfolioEquitySnapshot)
        .filter(PortfolioEquitySnapshot.user_id == "local")
        .order_by(PortfolioEquitySnapshot.snapshot_date.desc())
        .first()
    )
    if row is None:
        return {
            "available": False,
            "equity": None,
            "cash": None,
            "as_of": None,
            "positions": [],
            "reason": "No local portfolio snapshot yet.",
        }
    try:
        positions = json.loads(row.positions_json or "[]")
    except json.JSONDecodeError:
        positions = []
    if not isinstance(positions, list):
        positions = []
    clean: list[dict[str, Any]] = []
    for item in positions:
        if not isinstance(item, dict):
            continue
        ticker = str(item.get("ticker") or "").strip().upper()
        if not ticker:
            continue
        clean.append(
            {
                "ticker": ticker,
                "qty": _num(item.get("qty")),
                "market_value": _num(item.get("market_value")),
                "weight_pct": _num(item.get("weight_pct")),
                "sector_etf": str(item.get("sector_etf") or "").strip().upper() or None,
            }
        )
    return {
        "available": True,
        "equity": float(row.equity),
        "cash": row.cash,
        "as_of": row.snapshot_date.isoformat(),
        "positions": clean,
        "reason": None,
        "source": row.source,
    }


def _pair_corr(left: Any, right: Any) -> float | None:
    if left is None or right is None:
        return None
    joined = left[["close"]].join(right[["close"]], lsuffix="_l", rsuffix="_r", how="inner")
    if len(joined) < 20:
        return None
    rets = joined.pct_change().dropna()
    if len(rets) < 15:
        return None
    value = float(rets["close_l"].corr(rets["close_r"]))
    if value != value:
        return None
    return round(value, 4)


def run_risk_check(
    db: Session,
    *,
    ticker: str,
    slots: int = 5,
    gap_pct: float | None = None,
    skill_dir: Path | None = None,
) -> dict[str, Any]:
    symbol = str(ticker or "").strip().upper()
    if not symbol:
        raise ValueError("ticker is required")
    slot_count = int(slots)
    if slot_count not in ALLOWED_SLOTS:
        raise ValueError("slots must be 3, 4, or 5")
    gap = _num(gap_pct)
    if gap is not None and gap <= 0:
        raise ValueError("gap_pct must be positive")

    bar = load_bar()
    cap = float(bar["max_risk_wide_gap_pct"])
    pain = float(bar["max_drawdown_pct"])
    book = load_snapshot_book(db)
    root = skill_dir or SKILL_DIR

    positions = book["positions"]
    open_names = [row["ticker"] for row in positions]
    weight_sum = sum(float(row["weight_pct"]) for row in positions if row.get("weight_pct") is not None)
    slot_weight_pct = 100.0 / float(slot_count)
    candidate_themes = themes_for(symbol)
    candidate_sector = cached_sector_etf(symbol, root)

    theme_hits: list[dict[str, Any]] = []
    sector_hits: list[str] = []
    for row in positions:
        held = row["ticker"]
        held_themes = themes_for(held)
        overlap = sorted(set(candidate_themes) & set(held_themes))
        if overlap:
            theme_hits.append({"ticker": held, "themes": overlap})
        held_sector = row.get("sector_etf") or cached_sector_etf(held, root)
        if candidate_sector and held_sector and held_sector == candidate_sector:
            sector_hits.append(held)

    wide_gap_risk_pct = None
    wide_gap_ok = None
    if gap is not None:
        wide_gap_risk_pct = round((slot_weight_pct / 100.0) * gap, 4)
        wide_gap_ok = wide_gap_risk_pct <= cap + 1e-9

    simulated_dd_pct = None
    pain_ok = None
    if gap is not None:
        existing_exposure = weight_sum / 100.0 if positions else 0.0
        candidate_weight = slot_weight_pct / 100.0
        simulated_dd_pct = round((existing_exposure + candidate_weight) * gap, 4)
        pain_ok = simulated_dd_pct <= pain + 1e-9

    correlations: list[dict[str, Any]] = []
    candidate_bars = load_local_bars(symbol, root)
    corr_pending = candidate_bars is None
    if candidate_bars is not None:
        for held in open_names:
            held_bars = load_local_bars(held, root)
            value = _pair_corr(candidate_bars, held_bars)
            correlations.append(
                {
                    "ticker": held,
                    "corr": value,
                    "display": PENDING if value is None else f"{value:.2f}",
                }
            )
            if value is None:
                corr_pending = True

    already_held = symbol in open_names
    slots_used = len(positions)
    return {
        "ticker": symbol,
        "slots": slot_count,
        "gap_pct": gap,
        "book": {
            "available": book["available"],
            "as_of": book["as_of"],
            "equity": book["equity"],
            "reason": book["reason"],
            "open_positions": slots_used,
            "open_tickers": open_names,
            "weight_sum_pct": round(weight_sum, 4) if positions else 0.0,
        },
        "open_risk": {
            "slots_used": slots_used,
            "slots": slot_count,
            "slot_weight_pct": round(slot_weight_pct, 4),
            "already_held": already_held,
            "would_exceed_slots": (not already_held) and slots_used >= slot_count,
        },
        "overlap": {
            "candidate_themes": candidate_themes,
            "candidate_sector": candidate_sector,
            "theme_hits": theme_hits,
            "sector_hits": sector_hits,
            "has_overlap": bool(theme_hits or sector_hits),
        },
        "wide_gap": {
            "cap_pct": cap,
            "risk_pct": wide_gap_risk_pct,
            "ok": wide_gap_ok,
            "display": PENDING if wide_gap_risk_pct is None else f"{wide_gap_risk_pct:.2f}%",
        },
        "gap_drawdown": {
            "pain_limit_pct": pain,
            "simulated_pct": simulated_dd_pct,
            "ok": pain_ok,
            "display": PENDING if simulated_dd_pct is None else f"{simulated_dd_pct:.2f}%",
        },
        "correlation": {
            "pairs": correlations,
            "pending": corr_pending or not correlations,
        },
        "places_orders": False,
    }
