"""HOLD_QUAL_60D shadow lead. Live path is DATA_BLOCKED. Observation only."""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from calendar_nyse import decision_session_for
from ledger import Ledger, utc_now_iso
from shadow_common import append_unique, last_completed_session

SOURCE = "holdqual60_shadow"
PARENT = "PROM-EXP001-FUND-COMBINED"
ARM = "HOLD_QUAL_60D"

BLOCK_REASON = (
    "HOLD_QUAL_60D is DATA_BLOCKED for live forward tracking. The frozen combined-lab "
    "definition in run_combined_lab_dev.py builds fund_quality_pct by ranking GP/A, OP/A, "
    "FCF/A, accruals, and share dilution with groupby('ym').rank(pct=True) across every "
    "Stage 2 breakout in the calendar month. A breakout on day D therefore receives a "
    "quality percentile that uses later same-month breakouts and their fundamentals. "
    "The original preregistration PROM-EXP001-FUND-COMBINED lists fund_quality_pct and "
    "states PIT XBRL/Form 4 inputs, but it does not specify an as-of-date, expanding-month, "
    "or prior-month-end alternative ranking. Substituting a same-day universe rank would "
    "be a different strategy, so this lead will not emit live picks. Additional live gap: "
    "pit_extra_facts_exp001.parquet ends 2020-03-31 because extract_xbrl_extra.py filtered "
    "development dates; that cache was not refreshed because the frozen rank itself is not PIT."
)

QUALITY_COLS = [
    "f_gross_profitability",
    "f_operating_profitability",
    "f_cash_flow_quality",
    "f_accruals",
    "f_share_dilution",
]


def monthly_rank_uses_future_month_events(events: pd.DataFrame) -> dict[str, Any]:
    """Show whether frozen monthly ranks change when later same-month events are added."""
    work = events.copy()
    work["signal_date"] = pd.to_datetime(work["signal_date"])
    work["ym"] = work["signal_date"].dt.to_period("M")
    first_month = work["ym"].min()
    month = work[work["ym"] == first_month].sort_values("signal_date")
    if month.empty:
        return {"lookahead": False, "reason": "no_events"}
    cutoff = month["signal_date"].min()
    early = month[month["signal_date"] <= cutoff]
    full = month
    def ranks(df: pd.DataFrame) -> pd.Series:
        parts = []
        for col in QUALITY_COLS:
            parts.append(df[col].rank(pct=True))
        return pd.concat(parts, axis=1).mean(axis=1)
    early_rank = ranks(early)
    full_rank = ranks(full).reindex(early.index)
    changed = bool((early_rank.round(10) != full_rank.round(10)).any()) if len(early) else False
    return {
        "lookahead": changed or (len(full) > len(early)),
        "early_n": len(early),
        "month_n": len(full),
        "rank_changed_for_early_events": changed,
        "cutoff": str(pd.Timestamp(cutoff).date()),
    }


def quality_pct_asof(events: pd.DataFrame, asof: date) -> pd.Series:
    """PIT alternative used only in tests to prove exclusion; not the frozen live definition."""
    work = events.copy()
    work["signal_date"] = pd.to_datetime(work["signal_date"])
    known = work[work["signal_date"] <= pd.Timestamp(asof)].copy()
    parts = []
    for col in QUALITY_COLS:
        parts.append(known[col].rank(pct=True))
    known["fund_quality_pct"] = pd.concat(parts, axis=1).mean(axis=1)
    return known.set_index("ticker")["fund_quality_pct"]


def simulate_hold_stop(
    bars: pd.DataFrame,
    entry_session: date,
    hold_sessions: int = 60,
    stop_pct: float = 0.12,
) -> dict[str, Any]:
    """Match build_fund_panel_dev.py sim_rule(60): next-open entry, -12% intraday-low stop, 60-session hold."""
    dates = list(pd.to_datetime(bars.index).date)
    if entry_session not in dates:
        return {"status": "pending", "reason": "missing_entry_bar"}
    ent = dates.index(entry_session)
    entry_px = float(bars["open"].iloc[ent])
    if not np.isfinite(entry_px) or entry_px <= 0:
        return {"status": "pending", "reason": "bad_entry"}
    stop_px = entry_px * (1.0 - stop_pct)
    exit_idx = min(ent + hold_sessions, len(dates) - 1)
    for j in range(ent, exit_idx + 1):
        op = float(bars["open"].iloc[j])
        lo = float(bars["low"].iloc[j])
        if j == ent:
            if lo <= stop_px:
                fill = min(entry_px, stop_px)
                return {"status": "exited", "exit_price": fill, "exit_session": dates[j].isoformat(), "reason": "stop"}
        else:
            if op <= stop_px:
                return {"status": "exited", "exit_price": op, "exit_session": dates[j].isoformat(), "reason": "gap_stop"}
            if lo <= stop_px:
                return {"status": "exited", "exit_price": stop_px, "exit_session": dates[j].isoformat(), "reason": "stop"}
    if exit_idx < ent + hold_sessions:
        return {"status": "pending", "reason": "hold_incomplete", "entry_price": entry_px}
    exit_px = float(bars["close"].iloc[exit_idx])
    return {
        "status": "exited",
        "exit_price": exit_px,
        "exit_session": dates[exit_idx].isoformat(),
        "reason": "time",
        "entry_price": entry_px,
    }


def fill_slots(
    candidates: pd.DataFrame,
    held: list[dict[str, Any]],
    signal_date: date,
    max_slots: int = 5,
) -> list[dict[str, Any]]:
    """5-slot fill: free names whose exit_date > signal_date stay held; rank remaining by rs_126d."""
    active = [h for h in held if date.fromisoformat(str(h["exit_session"])) > signal_date]
    free = max_slots - len(active)
    taken = list(active)
    if free <= 0 or candidates.empty:
        return taken
    held_tickers = {h["ticker"] for h in active}
    ranked = candidates.sort_values(["rs_126d", "ticker"], ascending=[False, True])
    for row in ranked.itertuples(index=False):
        if free <= 0:
            break
        if row.ticker in held_tickers:
            continue
        taken.append({"ticker": row.ticker, "rs_126d": float(row.rs_126d), "exit_session": None})
        held_tickers.add(row.ticker)
        free -= 1
    return taken


def run_holdqual60(
    ledger_path: Path,
    now: datetime | None = None,
    dry_run: bool = False,
    config_hash: str | None = None,
) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    asof = last_completed_session(now)
    result = {
        "ok": True,
        "lead": ARM,
        "parent": PARENT,
        "status": "DATA_BLOCKED",
        "reason": BLOCK_REASON,
        "asof": asof.isoformat(),
        "picks": [],
        "places_order": False,
        "dry_run": dry_run,
        "wrote_ledger": False,
        "entry_session": decision_session_for(now).isoformat(),
    }
    if dry_run:
        return result
    ledger = Ledger(ledger_path)
    rows = ledger.load_verified()
    saved = append_unique(
        ledger,
        rows,
        {
            "record_type": "holdqual60_blocked",
            "source": SOURCE,
            "arm": ARM,
            "status": "DATA_BLOCKED",
            "reason": BLOCK_REASON,
            "signal_session": asof.isoformat(),
            "config_hash": config_hash,
            "logged_at": utc_now_iso(),
        },
        ("signal_session", "status"),
    )
    result["wrote_ledger"] = saved is not None
    result["blocked_row_appended"] = saved is not None
    return result
