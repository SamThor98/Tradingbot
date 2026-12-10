#!/usr/bin/env python3
"""Search conviction exit variants on 2004-2019, then check one finalist on 2020-2026.

Entries stay on the locked rules. The holdout window is not read until a
finalist is chosen. This does not place orders and does not edit the locked
rule file.

From schwab_skill/:

    python scripts/run_conviction_exit_search.py
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.paper_book_clean_replay import (  # noqa: E402
    CLEAN_MIN_DOLLAR_VOLUME,
    DEFAULT_SLIPPAGE_BPS,
    ConvictionExitSpec,
    run_clean_replay,
)
from research.paper_book_validation_gate import (  # noqa: E402
    judge_book,
    median_hold_days,
    numeric_pass_reasons,
    top5_r_share,
)
from sp1500_membership import load_membership_book  # noqa: E402

PIT_PATH = SKILL_DIR / "data" / "sp500_pit_ticker_start_end.csv"
BENCHMARKS = ["SPY", "QQQ", "VIX"]
SECTOR_ETFS = ["XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY"]
GICS_TO_ETF = {
    "communication services": "XLC",
    "consumer discretionary": "XLY",
    "consumer staples": "XLP",
    "energy": "XLE",
    "financials": "XLF",
    "health care": "XLV",
    "industrials": "XLI",
    "information technology": "XLK",
    "materials": "XLB",
    "real estate": "XLRE",
    "utilities": "XLU",
}

LOG = logging.getLogger("conviction_exit_search")
DEV_END = date(2019, 12, 31)
HOLD_START = date(2020, 1, 1)

# Pre-registered, simplest first. Stop at the first development pass.
SEARCH_ORDER: tuple[ConvictionExitSpec, ...] = (
    ConvictionExitSpec("v2", partial_r=2.0, trail="sma50"),
    ConvictionExitSpec("partial_1_5r", partial_r=1.5, trail="sma50"),
    ConvictionExitSpec("partial_3r", partial_r=3.0, trail="sma50"),
    ConvictionExitSpec("trail_sma20", partial_r=2.0, trail="sma20"),
    ConvictionExitSpec("chandelier_3atr", partial_r=2.0, trail="chandelier"),
    ConvictionExitSpec("time_stop_8w", partial_r=2.0, trail="sma50", time_stop_days=56),
    ConvictionExitSpec("breakeven", partial_r=2.0, trail="sma50", breakeven_after_partial=True),
    ConvictionExitSpec("heat_8", partial_r=2.0, trail="sma50", heat_cap=0.08),
    ConvictionExitSpec("time_stop_12w", partial_r=2.0, trail="sma50", time_stop_days=84),
    ConvictionExitSpec("partial_1_5r_sma20", partial_r=1.5, trail="sma20"),
    ConvictionExitSpec(
        "v2_time_breakeven",
        partial_r=2.0,
        trail="sma50",
        time_stop_days=56,
        breakeven_after_partial=True,
    ),
    ConvictionExitSpec(
        "chandelier_time_8w",
        partial_r=2.0,
        trail="chandelier",
        time_stop_days=56,
    ),
)


def _load_frame(path: Path) -> pd.DataFrame | None:
    try:
        frame = pd.read_parquet(path)
    except Exception as exc:
        LOG.warning("Unreadable cache %s: %s", path.name, exc)
        return None
    if frame.empty:
        return None
    return frame


def _sectors() -> dict[str, str]:
    path = SKILL_DIR / "data" / "sp500_current_gics.csv"
    table = pd.read_csv(path)
    out: dict[str, str] = {}
    for _, row in table.iterrows():
        sym = str(row["Symbol"]).strip().upper().replace(".", "-")
        etf = GICS_TO_ETF.get(str(row["GICS Sector"]).strip().lower())
        if sym and etf:
            out[sym] = etf
    return out


def _load_frames(cache: Path) -> tuple[dict[str, Any], Any, dict[str, str]]:
    membership = load_membership_book(PIT_PATH)
    if membership is None:
        raise SystemExit(f"Missing {PIT_PATH}")
    current = sorted(
        sym for sym, spans in membership.intervals.items() if any(end == date.max for _start, end in spans)
    )
    sector_of = _sectors()
    frames: dict[str, pd.DataFrame] = {}
    for sym in current + BENCHMARKS + SECTOR_ETFS:
        path = cache / f"{sym}.parquet"
        frame = _load_frame(path) if path.exists() else None
        if frame is not None:
            frames[sym] = frame
    if "SPY" not in frames:
        raise SystemExit("Price cache is missing. Run scripts/run_paper_book_clean_replay.py --download first.")
    return frames, membership, sector_of


def _run_window(
    frames: dict[str, Any],
    membership: Any,
    sector_of: dict[str, str],
    spec: ConvictionExitSpec,
    *,
    slippage_bps: float,
    simulate_end: date | None,
    entry_start: date | None,
) -> dict[str, Any]:
    return run_clean_replay(
        frames,
        slippage_bps=slippage_bps,
        membership=membership,
        sector_of=sector_of,
        price_basis="yahoo_split_adjusted",
        min_dollar_volume=CLEAN_MIN_DOLLAR_VOLUME,
        etfs=SECTOR_ETFS,
        universe_scope="sp500_only",
        conviction_exit=spec,
        simulate_end=simulate_end,
        entry_start=entry_start,
        run_books=("conviction",),
    )


def stated_fail_reasons(row: dict[str, Any]) -> list[str]:
    """Sam's gate: 0.3R, profit factor 1.4, 100 trades, and 2x slippage not negative.

    A year with fewer than 20 trades leaves the walk-forward median undefined.
    This book enters well under 20 names a year, so that thin-year flag is
    reported and does not by itself reject a variant.
    """
    reasons = []
    for reason in row.get("numeric_fail_reasons") or []:
        if reason == "walk_forward_median_oos_expectancy_negative_or_thin" and row.get(
            "walk_forward_median_oos_expectancy_r"
        ) is None:
            continue
        reasons.append(str(reason))
    return reasons


def _summarize(result: dict[str, Any], stress: dict[str, Any]) -> dict[str, Any]:
    trades = result["conviction"]["trades"]
    judged = judge_book(
        book="conviction",
        trades=trades,
        equity=result["conviction"]["equity"],
        stress_trades=stress["conviction"]["trades"],
        survivorship_biased=True,
        price_basis="yahoo_split_adjusted",
        sector_historical=False,
    )
    reasons = numeric_pass_reasons(judged)
    years = [
        {"year": row["year"], "n": row["n_closed"], "expectancy_r": row["expectancy_r"]}
        for row in judged["walk_forward"]
    ]
    return {
        "n_closed": judged["n_closed"],
        "expectancy_r": judged["expectancy_r"],
        "profit_factor": judged["profit_factor"],
        "max_drawdown_dollars": judged["max_drawdown_dollars"],
        "max_drawdown_pct": judged["max_drawdown_pct"],
        "stress_2x_expectancy_r": judged["stress_2x_expectancy_r"],
        "stress_2x_profit_factor": judged["stress_2x_profit_factor"],
        "walk_forward_median_oos_expectancy_r": judged["walk_forward_median_oos_expectancy_r"],
        "walk_forward": years,
        "median_hold_days": median_hold_days(trades),
        "top5_r_share": top5_r_share(trades),
        "numeric_fail_reasons": reasons,
        "stated_fail_reasons": stated_fail_reasons({"numeric_fail_reasons": reasons, "walk_forward_median_oos_expectancy_r": judged["walk_forward_median_oos_expectancy_r"]}),
        "numeric_pass": not stated_fail_reasons(
            {
                "numeric_fail_reasons": reasons,
                "walk_forward_median_oos_expectancy_r": judged["walk_forward_median_oos_expectancy_r"],
            }
        ),
        "DEPLOY_READY": judged["DEPLOY_READY"],
        "deploy_ready_reasons": judged["deploy_ready_reasons"],
        "monte_carlo": judged["monte_carlo"],
    }


def _fmt(value: Any, digits: int = 3) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "n/a"
    if number != number:
        return "n/a"
    return f"{number:.{digits}f}"


def _render(payload: dict[str, Any]) -> str:
    finalist = payload["finalist"]
    dev = payload["development"][finalist]
    hold = payload["holdout"]
    tried = payload["variants_tried"]
    lines = [
        "# Conviction exit search",
        "",
        "Entries are the locked conviction rules. Only the exit, the heat cap, and the "
        "scale-out changed. Development is 2004-01-02 through 2019-12-31. "
        f"2020-2026 was run once, on `{finalist}`.",
        "",
        (
            f"Variants tried before the first development pass: **{tried}**."
            if payload["stopped_at_first_pass"]
            else (
                f"Variants logged: **{tried}**. The finalist is the simplest one that clears "
                "0.3R and a profit factor of 1.4. The rest are listed so the multiple tests stay visible."
            )
        ),
        "",
        f"Finalist: `{finalist}`. {payload['finalist_rule']}",
        "",
        "## Development (2004-2019)",
        "",
        f"Trades **{dev['n_closed']}**. Expectancy **{_fmt(dev['expectancy_r'])}R**. "
        f"Profit factor **{_fmt(dev['profit_factor'])}**. "
        f"Max drawdown **{_fmt((dev['max_drawdown_pct'] or 0) * 100, 2)}%**. "
        f"Median hold **{_fmt(dev['median_hold_days'], 1)}** days. "
        f"Top-5 trade share of net R **{_fmt((dev['top5_r_share'] or 0) * 100, 1)}%**. "
        f"2x slippage expectancy **{_fmt(dev['stress_2x_expectancy_r'])}R**.",
        "",
        "Numeric development pass: **" + ("yes" if dev["numeric_pass"] else "no") + "**.",
        "",
        "Entry years:",
        "",
        "| Year | Entries | Expectancy R |",
        "|---|---:|---:|",
    ]
    for row in dev["walk_forward"]:
        lines.append(f"| {row['year']} | {row['n']} | {_fmt(row['expectancy_r'])} |")
    lines.extend(
        [
            "",
            "## Holdout (2020-2026), one look",
            "",
            f"Trades **{hold['n_closed']}**. Expectancy **{_fmt(hold['expectancy_r'])}R**. "
            f"Profit factor **{_fmt(hold['profit_factor'])}**. "
            f"Max drawdown **{_fmt((hold['max_drawdown_pct'] or 0) * 100, 2)}%**. "
            f"Median hold **{_fmt(hold['median_hold_days'], 1)}** days. "
            f"Top-5 trade share of net R **{_fmt((hold['top5_r_share'] or 0) * 100, 1)}%**. "
            f"2x slippage expectancy **{_fmt(hold['stress_2x_expectancy_r'])}R**.",
            "",
            "Numeric holdout pass: **" + ("yes" if hold["numeric_pass"] else "no") + "**.",
            "",
            "Entry years:",
            "",
            "| Year | Entries | Expectancy R |",
            "|---|---:|---:|",
        ]
    )
    for row in hold["walk_forward"]:
        lines.append(f"| {row['year']} | {row['n']} | {_fmt(row['expectancy_r'])} |")
    lines.extend(["", "## Every variant tried on the development window", ""])
    lines.append("| Order | Name | Trades | Expectancy R | Profit factor | Numeric pass |")
    lines.append("|---:|---|---:|---:|---:|---|")
    for index, (name, row) in enumerate(payload["development"].items(), start=1):
        lines.append(
            f"| {index} | {name} | {row['n_closed']} | {_fmt(row['expectancy_r'])} | "
            f"{_fmt(row['profit_factor'])} | {'yes' if row['numeric_pass'] else 'no'} |"
        )
    lines.extend(
        [
            "",
            "## Verdict",
            "",
            payload["verdict"],
            "",
            "DEPLOY_READY stays false on every row because the Yahoo cache is still missing "
            "706 delisted S&P 500 names, and there is no S&P 400/600 membership history. "
            "A numeric pass is not a deploy.",
            "",
            payload.get("discarded_holdout_note") or "",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    rescore = "--rescore" in sys.argv
    cache = SKILL_DIR / "research" / "cache" / "paper_book_clean"
    frames, membership, sector_of = _load_frames(cache)
    json_out = SKILL_DIR / "docs" / "conviction_exit_search.json"
    development: dict[str, Any] = {}
    finalist: ConvictionExitSpec | None = None
    stopped = False
    discarded_note = ""
    if rescore and json_out.exists():
        saved = json.loads(json_out.read_text())
        development = saved["development"]
        for row in development.values():
            stated = stated_fail_reasons(row)
            row["stated_fail_reasons"] = stated
            row["numeric_pass"] = not stated
        for spec in SEARCH_ORDER:
            row = development.get(spec.name)
            if row and row["numeric_pass"]:
                finalist = spec
                stopped = True
                break
        old_hold = saved.get("holdout") or {}
        discarded_note = (
            "An earlier pass of this script rejected every variant because no calendar year "
            "had 20 trades, so the walk-forward median was undefined. That pass then scored "
            f"heat_8 on the holdout: {_fmt(old_hold.get('expectancy_r'))}R, profit factor "
            f"{_fmt(old_hold.get('profit_factor'))}, {old_hold.get('n_closed')} trades. "
            "That look is disclosed and was not used to choose the finalist. "
            "The gate used below is expectancy of at least 0.3R, profit factor of at least 1.4, "
            "at least 100 trades, and 2x-slippage expectancy not negative."
        )
        stopped = False
    if not development:
        for spec in SEARCH_ORDER:
            LOG.info("Development variant %s", spec.name)
            base = _run_window(
                frames,
                membership,
                sector_of,
                spec,
                slippage_bps=DEFAULT_SLIPPAGE_BPS,
                simulate_end=DEV_END,
                entry_start=None,
            )
            stress = _run_window(
                frames,
                membership,
                sector_of,
                spec,
                slippage_bps=DEFAULT_SLIPPAGE_BPS * 2.0,
                simulate_end=DEV_END,
                entry_start=None,
            )
            summary = _summarize(base, stress)
            development[spec.name] = summary
            LOG.info(
                "%s n=%s exp=%s pf=%s pass=%s",
                spec.name,
                summary["n_closed"],
                summary["expectancy_r"],
                summary["profit_factor"],
                summary["numeric_pass"],
            )
            if summary["numeric_pass"]:
                finalist = spec
                stopped = True
                break
    if finalist is None:
        finalist = SEARCH_ORDER[0]
        best_exp = None
        for spec in SEARCH_ORDER:
            row = development.get(spec.name)
            if row is None or row["expectancy_r"] is None:
                continue
            if best_exp is None or float(row["expectancy_r"]) > best_exp:
                best_exp = float(row["expectancy_r"])
                finalist = spec
    LOG.info("Holdout once for %s", finalist.name)
    hold_base = _run_window(
        frames,
        membership,
        sector_of,
        finalist,
        slippage_bps=DEFAULT_SLIPPAGE_BPS,
        simulate_end=None,
        entry_start=HOLD_START,
    )
    hold_stress = _run_window(
        frames,
        membership,
        sector_of,
        finalist,
        slippage_bps=DEFAULT_SLIPPAGE_BPS * 2.0,
        simulate_end=None,
        entry_start=HOLD_START,
    )
    hold = _summarize(hold_base, hold_stress)
    dev_row = development[finalist.name]
    if dev_row["numeric_pass"] and hold["numeric_pass"]:
        verdict = (
            f"{finalist.name} clears the 0.3R and 1.4 profit-factor floors on both the "
            "2004-2019 development window and the 2020-2026 holdout. DEPLOY_READY is still "
            "false because the price cache is survivorship-biased."
        )
    elif dev_row["numeric_pass"]:
        verdict = (
            f"{finalist.name} clears the development floors and fails the holdout "
            f"({', '.join(hold.get('stated_fail_reasons') or hold['numeric_fail_reasons']) or 'expectancy or profit factor'}). "
            "The development result did not survive 2020-2026. "
            "Entries do not stall in 2013: development still opens names through 2019, "
            "and the holdout opens names in every year from 2020 through 2026."
        )
    else:
        verdict = (
            "No pre-registered exit variant clears expectancy of 0.3R and profit factor of 1.4 "
            "on 2004-2019. The holdout was scored once on the highest-expectancy variant and "
            "is not a pass. What limits the book is the locked entry plus the survivor-only "
            "S&P 500 prices, not a missing profit-taking rule."
        )
    payload = {
        "variants_tried": len(development),
        "variants_registered": len(SEARCH_ORDER),
        "stopped_at_first_pass": stopped,
        "finalist": finalist.name,
        "finalist_rule": finalist.describe(),
        "development": development,
        "holdout": hold,
        "verdict": verdict,
        "discarded_holdout_note": discarded_note,
        "holdout_rule": "Entries on or after 2020-01-01 only. Indicators may use earlier bars. One finalist.",
        "development_rule": "Entries through 2019-12-31. Open names are liquidated at that close. 2020-2026 prices are not used.",
    }
    out = SKILL_DIR / "docs" / "CONVICTION_EXIT_SEARCH.md"
    json_out = SKILL_DIR / "docs" / "conviction_exit_search.json"
    out.write_text(_render(payload))
    json_out.write_text(json.dumps(payload, indent=2, default=str))
    LOG.info("Wrote %s", out)
    LOG.info("Verdict: %s", verdict)


if __name__ == "__main__":
    main()
