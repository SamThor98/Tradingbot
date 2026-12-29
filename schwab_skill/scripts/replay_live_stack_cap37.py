#!/usr/bin/env python3
"""Replay the current live stack on frozen stage2_pts52w_cap37 trades.

Live settings this scores: 1% breakout buffer, exit grace 15/40, rank-v2 p76,
daily top 3 by signal_score. Bars come from the local price cache. Does not
change SCAN_LIVE_SORT_KEY, SIGNAL_TOP_N, or exit modes. No Schwab calls.

    python scripts/replay_live_stack_cap37.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.counterfactual import select_by_percentile, select_top_n_by_day  # noqa: E402
from research.open_research import arm_stats  # noqa: E402
from research.report import bootstrap_pf_ci_blocked  # noqa: E402
from scripts.analyze_vcp_invalidation_exit import MIN_HISTORY_BARS, _replay_arm  # noqa: E402
from scripts.run_open_research import LOOKBACK, POST_EXIT_PAD, _cache_frame, _load_scores  # noqa: E402
from stage_analysis import add_indicators, compute_entry_timing_metrics  # noqa: E402

RUN_ID = "stage2_pts52w_cap37"
OUT_JSON = SKILL_DIR / "validation_artifacts" / "live_stack_cap37_replay.json"
BUFFER_MIN = 0.01
P76 = 76.0
TOP_N = 3


def _load_rank_fields() -> pd.DataFrame:
    root = SKILL_DIR / "validation_artifacts" / "multi_era_chunks" / RUN_ID
    rows: list[dict[str, Any]] = []
    for era_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        for chunk in era_dir.glob("chunk_*.json"):
            if chunk.name.endswith("_tickers.json"):
                continue
            payload = json.loads(chunk.read_text(encoding="utf-8"))
            for raw in payload.get("trades") or []:
                rows.append(
                    {
                        "era": era_dir.name,
                        "ticker": str(raw.get("ticker") or "").upper(),
                        "entry_date": pd.Timestamp(raw.get("entry_date")).normalize(),
                        "rank_score_v2": raw.get("rank_score_v2"),
                        "signal_score": raw.get("signal_score"),
                        "pts_52w": raw.get("pts_52w"),
                    }
                )
    frame = pd.DataFrame(rows)
    frame["entry_date"] = pd.to_datetime(frame["entry_date"]).dt.normalize()
    for col in ("rank_score_v2", "signal_score", "pts_52w"):
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    return frame


def _arm(frame: pd.DataFrame) -> dict[str, Any]:
    stats = arm_stats(frame)
    if frame.empty:
        stats["pf_pooled_ci"] = {"pf_mean": None, "pf_lo": None, "pf_hi": None}
        stats["per_era_pf"] = {}
        return stats
    weeks = pd.to_datetime(frame["entry_date"]).dt.to_period("W").astype(str)
    stats["pf_pooled_ci"] = bootstrap_pf_ci_blocked(frame["net_return"], weeks, n_boot=400, seed=42)
    stats["per_era_pf"] = {
        str(era): arm_stats(group.assign(era=era))["pf_mean"] for era, group in frame.groupby("era")
    }
    stats["per_era_n"] = {str(era): int(len(group)) for era, group in frame.groupby("era")}
    return stats


def replay() -> dict[str, Any]:
    scores = _load_scores(RUN_ID)
    ranks = _load_rank_fields()
    rows: list[dict[str, Any]] = []
    n_cache = 0
    n_history = 0
    n_buffer = 0
    for ticker, grp in scores.groupby("ticker"):
        raw = _cache_frame(str(ticker))
        if raw is None:
            continue
        n_cache += int(len(grp))
        try:
            indicated = add_indicators(raw)
        except Exception:
            continue
        for row in grp.itertuples(index=False):
            entry = pd.Timestamp(row.entry_date).normalize()
            exit_dt = pd.Timestamp(row.exit_date).normalize() if pd.notna(row.exit_date) else entry
            window_src = indicated.loc[
                (indicated.index >= entry - LOOKBACK) & (indicated.index <= entry + POST_EXIT_PAD)
            ]
            if window_src.empty or window_src.index.max() <= exit_dt:
                continue
            entry_pos = int(window_src.index.searchsorted(entry))
            if entry_pos >= len(window_src) or entry_pos < MIN_HISTORY_BARS:
                continue
            try:
                stop_f = float(row.stop_pct)
            except (TypeError, ValueError):
                continue
            if stop_f != stop_f or stop_f <= 0:
                continue
            through = indicated.loc[indicated.index <= entry]
            metrics = compute_entry_timing_metrics(through, SKILL_DIR) if len(through) >= 2 else {}
            buffer = metrics.get("breakout_buffer_pct")
            original_ret = float(getattr(row, "return", 0.0) or 0.0)
            original_net = float(row.net_return)
            grace = _replay_arm(
                window_src.copy(),
                entry_idx=entry_pos,
                stop_pct=stop_f,
                original_ret=original_ret,
                original_net=original_net,
                skip_vcp=False,
            )
            if grace is None:
                continue
            n_history += 1
            if buffer is None or float(buffer) < BUFFER_MIN:
                n_buffer += 1
                continue
            rows.append(
                {
                    "era": row.era,
                    "ticker": str(row.ticker).upper(),
                    "entry_date": entry,
                    "net_return": float(grace[0]),
                    "exit_reason": grace[1],
                    "breakout_buffer_pct": float(buffer),
                    "stored_net": original_net,
                }
            )
    replayed = pd.DataFrame(rows)
    if replayed.empty:
        raise SystemExit("no replay rows")
    merged = replayed.merge(ranks, on=["era", "ticker", "entry_date"], how="left")
    p76 = select_by_percentile(merged, score_col="rank_score_v2", min_percentile=P76)
    top3 = select_top_n_by_day(p76, score_col="signal_score", top_n=TOP_N)
    top5 = select_top_n_by_day(p76, score_col="signal_score", top_n=5)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run_id": RUN_ID,
        "bars": "validation_artifacts/fast_slope/price_cache",
        "live_settings": {
            "breakout_buffer_min": BUFFER_MIN,
            "exit": "grace_15_40",
            "rank_v2_percentile": P76,
            "signal_top_n": TOP_N,
            "sort": "signal_score",
        },
        "coverage": {
            "stored_trades": int(len(scores)),
            "with_price_cache": n_cache,
            "grace_replayed": n_history,
            "failed_1pct_buffer": n_buffer,
            "buffer_kept": int(len(merged)),
        },
        "arms": {
            "grace_buffer": _arm(merged),
            "grace_buffer_p76": _arm(p76),
            "grace_buffer_p76_top3": _arm(top3),
            "grace_buffer_p76_top5": _arm(top5),
        },
        "live_unchanged": True,
        "schwab_calls": False,
    }


def main() -> int:
    payload = replay()
    OUT_JSON.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    print(f"Wrote {OUT_JSON}")
    for name, arm in payload["arms"].items():
        print(
            f"{name}: n={arm['n']} pf_mean={arm['pf_mean']} worst={arm['worst_era_pf']} "
            f"clears={arm['clears_floors']} ci={arm['pf_pooled_ci']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
