#!/usr/bin/env python3
"""Cap37 VCP-exit autopsy and grace vs skip-VCP replay.

Reads stored ``stage2_pts52w_cap37`` trades and the local price cache.
Does not change live exits, config, plugin modes, or ``.env``.
Does not call Schwab.

Usage (from schwab_skill/):
  python scripts/replay_cap37_vcp_exit.py
  python scripts/replay_cap37_vcp_exit.py --limit 200
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.counterfactual import _era_pf_mean_worst, _safe_pf  # noqa: E402
from research.open_research import arm_stats  # noqa: E402
from research.vcp_exit import MIN_LIFT, WORST_FLOOR  # noqa: E402
from scripts.analyze_vcp_invalidation_exit import replay_book  # noqa: E402
from scripts.phase2_common import ERA_BOUNDS, load_trades  # noqa: E402
from scripts.run_open_research import CAPPED, _load_scores  # noqa: E402

OUT_JSON = SKILL_DIR / "validation_artifacts" / "cap37_vcp_exit_replay.json"
VCP_REASON = "vcp_invalidation"


def _mean(series: pd.Series) -> float | None:
    vals = pd.to_numeric(series, errors="coerce").dropna()
    if vals.empty:
        return None
    return round(float(vals.mean()), 6)


def _cohort_row(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {"n": 0, "mean_net_return": None, "pf": None}
    return {
        "n": int(len(df)),
        "mean_net_return": _mean(df["net_return"]),
        "pf": _safe_pf(df["net_return"]),
    }


def _stored_frame(run_id: str) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for trade in load_trades(run_id):
        rows.append(
            {
                "era": trade.era,
                "ticker": str(trade.ticker or "").upper(),
                "entry_date": trade.entry_date,
                "exit_date": trade.exit_date,
                "exit_reason": trade.exit_reason,
                "net_return": trade.net_ret,
                "mfe": trade.mfe,
                "mae": trade.mae,
            }
        )
    if not rows:
        raise FileNotFoundError(run_id)
    return pd.DataFrame(rows)


def stored_autopsy(df: pd.DataFrame) -> dict[str, Any]:
    reasons = df["exit_reason"].fillna("missing").astype(str)
    vcp = df.loc[reasons == VCP_REASON]
    other = df.loc[reasons != VCP_REASON]
    by_era: list[dict[str, Any]] = []
    for era in ERA_BOUNDS:
        era_df = df.loc[df["era"].astype(str) == era]
        era_reasons = era_df["exit_reason"].fillna("missing").astype(str)
        era_vcp = era_df.loc[era_reasons == VCP_REASON]
        era_other = era_df.loc[era_reasons != VCP_REASON]
        by_era.append(
            {
                "era": era,
                "n": int(len(era_df)),
                "vcp_invalidation": {
                    **_cohort_row(era_vcp),
                    "mean_mfe": _mean(era_vcp["mfe"]) if not era_vcp.empty else None,
                    "mean_mae": _mean(era_vcp["mae"]) if not era_vcp.empty else None,
                },
                "other_exits": _cohort_row(era_other),
            }
        )
    stored_mean, stored_worst = _era_pf_mean_worst(df)
    return {
        "n_trades": int(len(df)),
        "n_with_mfe": int(pd.to_numeric(df["mfe"], errors="coerce").notna().sum()),
        "n_with_mae": int(pd.to_numeric(df["mae"], errors="coerce").notna().sum()),
        "exit_reason_counts": reasons.value_counts().to_dict(),
        "stored_book": {
            "n": int(len(df)),
            "pf_mean": stored_mean,
            "worst_era_pf": stored_worst,
        },
        "vcp_invalidation": {
            **_cohort_row(vcp),
            "mean_mfe": _mean(vcp["mfe"]) if not vcp.empty else None,
            "mean_mae": _mean(vcp["mae"]) if not vcp.empty else None,
            "mfe_mae_units": "fractional_return_post_entry",
        },
        "other_exits": _cohort_row(other),
        "by_era": by_era,
    }


def cap37_verdict(*, grace_pf_mean: float | None, skip_pf_mean: float | None, skip_worst: float | None) -> str:
    if grace_pf_mean is None or skip_pf_mean is None or skip_worst is None:
        return "no"
    lift = float(skip_pf_mean) - float(grace_pf_mean)
    if lift >= MIN_LIFT and float(skip_worst) >= WORST_FLOOR:
        return "shadow_ready"
    return "no"


def main() -> int:
    parser = argparse.ArgumentParser(description="Cap37 VCP exit autopsy and skip-VCP replay.")
    parser.add_argument("--limit", type=int, default=0, help="Max cap37 trades for replay (0 = all).")
    parser.add_argument("--skip-replay", action="store_true", help="Stored autopsy only.")
    args = parser.parse_args()

    stored = _stored_frame(CAPPED)
    autopsy = stored_autopsy(stored)
    scores = _load_scores(CAPPED)
    stored_arm = arm_stats(scores)

    payload: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run_id": CAPPED,
        "live_exit_unchanged": True,
        "schwab_calls": False,
        "stored_autopsy": autopsy,
        "stored_arm": stored_arm,
    }

    if not args.skip_replay:
        print(f"Replaying {CAPPED} n={len(scores)} limit={int(args.limit or 0)}", flush=True)
        replay = replay_book(scores, limit=int(args.limit or 0))
        replay["run_id"] = CAPPED
        grace = replay["arms"]["replay_grace_15_40"]
        skip = replay["arms"]["replay_grace_skip_vcp"]
        lift = None
        if grace.get("pf_mean") is not None and skip.get("pf_mean") is not None:
            lift = round(float(skip["pf_mean"]) - float(grace["pf_mean"]), 4)
        payload["replay"] = replay
        payload["coverage"] = {
            "n_trades": replay["n_trades"],
            "n_with_price_cache": replay["n_with_price_cache"],
            "n_with_bar_after_exit": replay["n_with_bar_after_exit"],
            "n_with_pre_entry_history": replay["n_with_pre_entry_history"],
        }
        payload["pf_compare"] = {
            "stored": {
                "n": stored_arm["n"],
                "pf_mean": stored_arm["pf_mean"],
                "worst_era_pf": stored_arm["worst_era_pf"],
            },
            "replay_grace_15_40": {
                "n": grace["n"],
                "pf_mean": grace["pf_mean"],
                "worst_era_pf": grace["worst_era_pf"],
            },
            "replay_grace_skip_vcp": {
                "n": skip["n"],
                "pf_mean": skip["pf_mean"],
                "worst_era_pf": skip["worst_era_pf"],
            },
            "skip_minus_grace_pf_mean": lift,
        }
        payload["verdict"] = cap37_verdict(
            grace_pf_mean=grace.get("pf_mean"),
            skip_pf_mean=skip.get("pf_mean"),
            skip_worst=skip.get("worst_era_pf"),
        )
        payload["verdict_rule"] = (
            "shadow_ready if skip-VCP PF mean minus grace 15/40 PF mean >= 0.03 "
            "and skip-VCP worst-era PF >= 1.00; otherwise no."
        )

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in payload if k != "stored_autopsy"}, indent=2, default=str))
    print(f"Wrote {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
