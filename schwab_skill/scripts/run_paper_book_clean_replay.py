#!/usr/bin/env python3
"""Clean replay of the locked conviction and swing paper books.

Reads a local split-adjusted cache. Optional ``--download`` fetches Yahoo
daily bars with ``auto_adjust=False`` (split-adjusted OHLC, not dividend
adjusted). It does not call Schwab, does not send orders, and does not rewrite
``paper_book_rules_v1.json``.

From schwab_skill/:

    python scripts/run_paper_book_clean_replay.py --download
"""

from __future__ import annotations

import argparse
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

from core.paper_risk_envelope import RiskEnvelopeSettings  # noqa: E402
from research.paper_book_clean_replay import (  # noqa: E402
    CLEAN_MIN_DOLLAR_VOLUME,
    DEFAULT_SLIPPAGE_BPS,
    run_clean_replay,
)
from research.paper_book_validation_gate import judge_book  # noqa: E402
from sp1500_membership import load_membership_book  # noqa: E402

LOG = logging.getLogger("paper_book_clean_replay")
PIT_PATH = SKILL_DIR / "data" / "sp500_pit_ticker_start_end.csv"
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
BENCHMARKS = ["SPY", "QQQ", "VIX"]


def _load_frame(path: Path) -> pd.DataFrame | None:
    try:
        frame = pd.read_parquet(path)
    except Exception as exc:
        LOG.warning("Unreadable cache %s: %s", path.name, exc)
        return None
    if frame.empty:
        return None
    return frame


def _download(cache: Path, symbols: list[str], start: str) -> None:
    import yfinance as yf

    cache.mkdir(parents=True, exist_ok=True)
    missing = [sym for sym in symbols if not (cache / f"{sym}.parquet").exists()]
    LOG.info("Downloading %s missing symbols from Yahoo auto_adjust=False", len(missing))
    for offset in range(0, len(missing), 40):
        batch = missing[offset : offset + 40]
        yahoo = ["^VIX" if sym == "VIX" else sym for sym in batch]
        try:
            raw = yf.download(
                yahoo,
                start=start,
                auto_adjust=False,
                group_by="ticker",
                threads=True,
                progress=False,
            )
        except Exception as exc:
            LOG.warning("Yahoo batch failed (%s): %s", batch[0], exc)
            continue
        if raw is None or raw.empty:
            continue
        for sym, yahoo_sym in zip(batch, yahoo):
            frame = raw[yahoo_sym] if isinstance(raw.columns, pd.MultiIndex) and yahoo_sym in raw.columns.get_level_values(0) else raw
            if not isinstance(frame, pd.DataFrame) or frame.empty:
                continue
            frame = frame.rename(columns=str.lower)
            keep = [col for col in ("open", "high", "low", "close", "volume") if col in frame.columns]
            if len(keep) < 5:
                continue
            out = frame.loc[:, keep].dropna(subset=["close"])
            if out.empty:
                continue
            out.to_parquet(cache / f"{sym}.parquet")
        LOG.info("Cached through %s", batch[-1])


def _wikipedia_sectors() -> dict[str, str]:
    """Today's GICS sector from the vendored S&P 500 list. Not a historical map."""
    path = SKILL_DIR / "data" / "sp500_current_gics.csv"
    if not path.exists():
        return {}
    table = pd.read_csv(path)
    symbol_col = "Symbol" if "Symbol" in table.columns else table.columns[0]
    sector_col = "GICS Sector" if "GICS Sector" in table.columns else None
    if sector_col is None:
        return {}
    out: dict[str, str] = {}
    for _, row in table.iterrows():
        sym = str(row[symbol_col]).strip().upper().replace(".", "-")
        etf = GICS_TO_ETF.get(str(row[sector_col]).strip().lower())
        if sym and etf:
            out[sym] = etf
    return out


def _fmt(value: Any, digits: int = 3) -> str:
    if value is None:
        return "n/a"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "n/a"
    if number == float("inf"):
        return "inf"
    return f"{number:.{digits}f}"


def _render(payload: dict[str, Any]) -> str:
    meta = payload["meta"]
    lines = [
        "# Clean replay of the conviction and swing paper books",
        "",
        "This is not the filter ablation. Signals use the locked rules. Fills are the next traded open, with a stop that gaps through filled at that open. Dollar volume is the prior 50 sessions, excluding the signal day, at a $10M floor. Each side pays 15 bps, and a second run pays 30 bps. Residual names are liquidated at the last close and included in the closed-trade mean.",
        "",
        f"Price basis: `{meta.get('price_basis')}`. Point-in-time file: `{meta.get('membership_source')}`.",
        f"Survivorship-biased: **{meta.get('survivorship_biased')}**. Sector map: `{meta.get('sector_limitation')}`.",
        "",
        meta.get("limitation") or "",
        "",
        "DEPLOY_READY is false when expectancy is below 0.3R, profit factor is below 1.4, there are fewer than 100 closed trades, the 2x slippage expectancy is negative, the median out-of-sample year (20 or more trades) is negative, the replay is survivorship-biased, the prices are not traded or split-only, or the swing sector map is not historical.",
        "",
    ]
    for book in ("conviction", "swing"):
        row = payload[book]
        lines.extend(
            [
                f"## {book.title()}",
                "",
                f"Closed trades, including liquidations: **{row['n_closed']}**.",
                f"Closed-trade expectancy: **{_fmt(row['expectancy_r'])}R**.",
                f"Profit factor: **{_fmt(row['profit_factor'])}**.",
                f"Max drawdown: **{_fmt(row['max_drawdown_dollars'], 0)}** dollars, **{_fmt((row['max_drawdown_pct'] or 0) * 100, 2)}%** of the running equity peak.",
                f"2x slippage expectancy: **{_fmt(row['stress_2x_expectancy_r'])}R** on {row['stress_2x_n_closed']} trades (profit factor {_fmt(row['stress_2x_profit_factor'])}).",
                "Walk-forward median out-of-sample expectancy: **{median}**.".format(
                    median=(
                        "n/a"
                        if row.get("walk_forward_median_oos_expectancy_r") is None
                        else f"{_fmt(row['walk_forward_median_oos_expectancy_r'])}R"
                    )
                ),
                f"DEPLOY_READY: **{row['DEPLOY_READY']}**.",
                "",
                "Reasons: " + (", ".join(row["deploy_ready_reasons"]) if row["deploy_ready_reasons"] else "none") + ".",
                "",
            ]
        )
        mc = row.get("monte_carlo") or {}
        dd = mc.get("drawdown_r_percentiles") or {}
        ex = mc.get("expectancy_r_percentiles") or {}
        if dd:
            lines.append(
                "Monte Carlo trade-order drawdown in R (5th, 50th, 95th): "
                f"{_fmt(dd.get('p5'))}, {_fmt(dd.get('p50'))}, {_fmt(dd.get('p95'))}."
            )
            lines.append(
                "Bootstrap expectancy in R (5th, 50th, 95th): "
                f"{_fmt(ex.get('p5'))}, {_fmt(ex.get('p50'))}, {_fmt(ex.get('p95'))}."
            )
            lines.append("")
        lines.append("| Year | Trades | Expectancy R | Profit factor |")
        lines.append("|---|---:|---:|---:|")
        for window in row.get("walk_forward") or []:
            lines.append(
                f"| {window['year']} | {window['n_closed']} | {_fmt(window['expectancy_r'])} | {_fmt(window['profit_factor'])} |"
            )
        lines.append("")
    lines.extend(
        [
            "## Plain reading",
            "",
            _plain(payload),
            "",
            "## What is still missing",
            "",
            meta.get("limitation") or "",
            "",
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


def _plain(payload: dict[str, Any]) -> str:
    conviction = payload["conviction"]
    swing = payload["swing"]
    kinds = conviction.get("exit_kinds") or {}
    years = [int(row["year"]) for row in conviction.get("walk_forward") or []]
    last_entry = max(years) if years else None
    swing_kinds = swing.get("exit_kinds") or {}
    median = swing.get("walk_forward_median_oos_expectancy_r")
    median_text = "n/a" if median is None else f"{float(median):.3f}R"
    return (
        f"Conviction closed {conviction['n_closed']} trades. "
        f"{kinds.get('gap_stop', 0)} were stops the next open gapped through, "
        f"{kinds.get('max_pain', 0)} were max-pain closes filled at the next open, "
        f"{kinds.get('never_worked', 0)} never worked, and "
        f"{kinds.get('liquidate_at_end', 0)} were still open and sold at the last close. "
        f"The last entry year in the table is {last_entry}. "
        "Names that never hit the locked stop stayed open, the 6% heat cap then blocked new entries, "
        f"and the {_fmt(conviction['expectancy_r'])}R mean is those long holds on names that still have Yahoo bars, "
        "liquidated at the sample end. No entry year has 20 trades, so the walk-forward median is not defined. "
        "DEPLOY_READY is false.\n\n"
        f"Swing closed {swing['n_closed']} trades. "
        f"Expectancy is {_fmt(swing['expectancy_r'])}R and the profit factor is {_fmt(swing['profit_factor'])}. "
        f"Doubling slippage (30 bps a side) makes expectancy {_fmt(swing['stress_2x_expectancy_r'])}R. "
        f"The median calendar year that has at least 20 trades is {median_text}. "
        f"Exits were {swing_kinds.get('time_stop', 0)} time stops, "
        f"{swing_kinds.get('gap_stop', 0)} gap-through stops, "
        f"{swing_kinds.get('trailed_out', 0)} trails, and "
        f"{swing_kinds.get('stopped', 0)} stops filled at the next open. "
        "DEPLOY_READY is false."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean replay of the locked paper books.")
    parser.add_argument("--cache-dir", type=Path, default=SKILL_DIR / "research" / "cache" / "paper_book_clean")
    parser.add_argument("--output", type=Path, default=SKILL_DIR / "docs" / "PAPER_BOOK_CLEAN_REPLAY.md")
    parser.add_argument("--json-out", type=Path, default=SKILL_DIR / "docs" / "paper_book_clean_replay.json")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--start", default="2004-01-01")
    parser.add_argument("--max-symbols", type=int, default=0)
    parser.add_argument("--slippage-bps", type=float, default=DEFAULT_SLIPPAGE_BPS)
    parser.add_argument(
        "--legacy-ffill",
        action="store_true",
        help="Unlimited feature carry-forward. Default carries at most 3 trading sessions.",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    membership = load_membership_book(PIT_PATH)
    if membership is None:
        raise SystemExit(f"Missing point-in-time file {PIT_PATH}")
    current = sorted(
        sym
        for sym, spans in membership.intervals.items()
        if any(end == date.max for _start, end in spans)
    )
    if args.max_symbols:
        current = current[: args.max_symbols]
    sector_of: dict[str, str] = {}
    try:
        sector_of = _wikipedia_sectors()
    except Exception as exc:
        LOG.warning("Wikipedia sector map unavailable: %s", exc)
    needed = current + BENCHMARKS + SECTOR_ETFS
    if args.download:
        _download(args.cache_dir, needed, args.start)
    frames: dict[str, pd.DataFrame] = {}
    missing: list[str] = []
    for sym in needed:
        path = args.cache_dir / f"{sym}.parquet"
        if not path.exists():
            missing.append(sym)
            continue
        frame = _load_frame(path)
        if frame is None:
            missing.append(sym)
            continue
        frames[sym] = frame
    if "SPY" not in frames or "QQQ" not in frames or "VIX" not in frames:
        raise SystemExit("SPY, QQQ, and VIX parquet files are required. Re-run with --download.")
    settings = RiskEnvelopeSettings(enabled=True)
    common = dict(
        settings=settings,
        membership=membership,
        sector_of=sector_of,
        price_basis="yahoo_split_adjusted",
        min_dollar_volume=CLEAN_MIN_DOLLAR_VOLUME,
        etfs=SECTOR_ETFS,
        universe_scope="sp500_only",
        legacy_ffill=bool(args.legacy_ffill),
    )
    LOG.info("Replaying %s cached symbols", len(frames))
    base = run_clean_replay(frames, slippage_bps=float(args.slippage_bps), **common)
    stress = run_clean_replay(frames, slippage_bps=float(args.slippage_bps) * 2.0, **common)
    meta = dict(base["meta"])
    meta["membership_source"] = "schwab_skill/data/sp500_pit_ticker_start_end.csv"
    meta["membership_note"] = (
        "S&P 500 intervals from the MIT-licensed fja05680/sp500 file sp500_ticker_start_end.csv, "
        "vendored with its license. Open end dates mean still a member as of that file (through 2026-08-18). "
        "S&P 400 and S&P 600 historical membership is not in the file. "
        "Delisted and renamed symbols are in the file and are not in the Yahoo cache, so their bars are missing."
    )
    meta["price_note"] = (
        "Yahoo Chart bars with auto_adjust=False. Close is split-adjusted and not dividend-adjusted. "
        "Volume is split-adjusted. Dollar volume is close times volume. This is not a raw unadjusted print and not a total-return series."
    )
    meta["missing_symbols"] = missing
    meta["sector_limitation"] = "today_gics_static" if sector_of else "sector_map_missing"
    meta["limitation"] = (
        "The biggest remaining hole is delisted price history. The point-in-time file lists "
        f"{meta.get('membership_closed_symbols')} S&P 500 names that left the index, and "
        f"{meta.get('membership_closed_symbols_missing_prices')} of those names have no Yahoo bars in this cache. "
        "S&P 400 and S&P 600 membership history is also absent, and the swing sector map is today's GICS, not the sector on the signal date. "
        "The result is survivorship-biased. It is not evidence that either book should be deployed."
    )
    payload: dict[str, Any] = {"meta": meta}
    for book in ("conviction", "swing"):
        payload[book] = judge_book(
            book=book,
            trades=base[book]["trades"],
            equity=base[book]["equity"],
            stress_trades=stress[book]["trades"],
            survivorship_biased=True,
            price_basis="yahoo_split_adjusted",
            sector_historical=False,
        )
        kinds: dict[str, int] = {}
        for trade in base[book]["trades"]:
            kinds[str(trade["kind"])] = kinds.get(str(trade["kind"]), 0) + 1
        payload[book]["exit_kinds"] = kinds
    text = _render(payload)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text)
    slim = json.loads(json.dumps(payload, default=str))
    for book in ("conviction", "swing"):
        slim[book]["equity_points"] = len(base[book]["equity"])
    args.json_out.write_text(json.dumps(slim, indent=2))
    LOG.info("Wrote %s and %s", args.output, args.json_out)
    for book in ("conviction", "swing"):
        row = payload[book]
        LOG.info(
            "%s n=%s expectancy=%s pf=%s DEPLOY_READY=%s",
            book,
            row["n_closed"],
            row["expectancy_r"],
            row["profit_factor"],
            row["DEPLOY_READY"],
        )


if __name__ == "__main__":
    main()
