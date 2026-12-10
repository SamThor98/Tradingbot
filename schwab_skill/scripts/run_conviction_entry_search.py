#!/usr/bin/env python3
"""Search conviction v3 entry thresholds on 2004-2019, then check one finalist on 2020-2026.

The chart trigger stays the locked conviction setup. The exit stays conviction v2.
2020-2026 is not read until a finalist is chosen. This does not place orders and
does not edit the locked rule file.

From schwab_skill/:

    python scripts/run_conviction_entry_search.py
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

from research.conviction_entry import (  # noqa: E402
    ConvictionEntrySpec,
    FundamentalBook,
    build_book_from_frames,
)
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
FACTS_PATH = Path("/tmp/sec_hf/facts.parquet")
COMPANIES_PATH = Path("/tmp/sec_hf/companies.parquet")
STATE_CACHE = SKILL_DIR / "research" / "cache" / "sec_fundamentals" / "states.parquet"
COVERAGE_PATH = SKILL_DIR / "research" / "cache" / "sec_fundamentals" / "coverage.json"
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
FACTS_SOURCE = (
    "Hugging Face dataset ZanderL1337/financial-fundamentals (facts.parquet and companies.parquet, "
    "built from SEC EDGAR XBRL). This host gets HTTP 403 from sec.gov and data.sec.gov, so the "
    "replay uses that extract. Every metric still requires a filed date on or before the signal date. "
    "CIK and entity checks match the live alert identity rule."
)
V2_EXIT = ConvictionExitSpec("v2", partial_r=2.0, trail="sma50")

LOG = logging.getLogger("conviction_entry_search")
DEV_END = date(2019, 12, 31)
HOLD_START = date(2020, 1, 1)

# Pre-registered, simplest first. Stop at the first development pass.
SEARCH_ORDER: tuple[ConvictionEntrySpec, ...] = (
    ConvictionEntrySpec("v3", rs_days=126, revenue_min=0.0, dilution_max=0.05, max_extension=0.15),
    ConvictionEntrySpec("rs_63", rs_days=63, revenue_min=0.0, dilution_max=0.05, max_extension=0.15),
    ConvictionEntrySpec("dilution_3", rs_days=126, revenue_min=0.0, dilution_max=0.03, max_extension=0.15),
    ConvictionEntrySpec("revenue_gt_10", rs_days=126, revenue_min=0.10, dilution_max=0.05, max_extension=0.15),
    ConvictionEntrySpec("rs_both", rs_days=126, rs_both=True, revenue_min=0.0, dilution_max=0.05, max_extension=0.15),
    ConvictionEntrySpec("extension_10", rs_days=126, revenue_min=0.0, dilution_max=0.05, max_extension=0.10),
    ConvictionEntrySpec("ttm_required", rs_days=126, revenue_min=0.0, dilution_max=0.05, ttm_required=True),
    ConvictionEntrySpec("revenue_10_dilution_3", rs_days=126, revenue_min=0.10, dilution_max=0.03, max_extension=0.15),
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


def _load_frames(cache: Path) -> tuple[dict[str, Any], Any, dict[str, str], list[str]]:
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
    return frames, membership, sector_of, current


def _coverage(book: FundamentalBook) -> dict[str, Any]:
    first: date | None = None
    by_year: dict[str, int] = {}
    for states in book._states.values():
        if not states:
            continue
        filed = states[0].filed
        if first is None or filed < first:
            first = filed
        by_year[str(filed.year)] = by_year.get(str(filed.year), 0) + 1
    return {
        "source": FACTS_SOURCE,
        "symbols_requested": book.symbols_requested,
        "symbols_with_cik": book.symbols_with_cik,
        "symbols_with_facts": book.symbols_with_facts,
        "symbols_missing_facts": book.symbols_missing_facts,
        "first_state_filed": None if first is None else first.isoformat(),
        "tickers_by_first_state_year": by_year,
        "sector_note": (
            "Sector is today's GICS mapped to the sector SPDR. There is no point-in-time sector "
            "assignment and no equal-weight historical sector basket. XLRE starts 2015-10-08 and "
            "XLC starts 2018-06-18, so names in those sectors cannot pass the tailwind test before "
            "the ETF has a 50-day average and a 3- or 6-month return."
        ),
        "universe_note": (
            "Widening to the S&P 400 or 600 needs point-in-time membership that includes delistings, "
            "price bars for those names, and a CIK map. This cache has current S&P 500 survivors only. "
            "Nothing was purchased."
        ),
    }


def load_fundamentals(tickers: list[str]) -> tuple[FundamentalBook, dict[str, Any]]:
    if STATE_CACHE.exists() and COVERAGE_PATH.exists():
        table = pd.read_parquet(STATE_CACHE)
        coverage = json.loads(COVERAGE_PATH.read_text())
        book = FundamentalBook.from_records(
            table.to_dict("records"), symbols_requested=int(coverage["symbols_requested"])
        )
        book.symbols_with_cik = int(coverage.get("symbols_with_cik") or book.symbols_with_facts)
        LOG.info("Loaded fundamental cache %s (%s names)", STATE_CACHE, book.symbols_with_facts)
        return book, coverage
    if not FACTS_PATH.exists() or not COMPANIES_PATH.exists():
        raise SystemExit(f"Missing SEC extract at {FACTS_PATH} and {COMPANIES_PATH}")
    LOG.info("Building point-in-time fundamentals from %s", FACTS_PATH)
    columns = [
        "symbol",
        "cik",
        "entity_name",
        "metric",
        "concept",
        "value",
        "period_end",
        "duration_days",
        "filed",
        "form",
    ]
    facts = pd.read_parquet(FACTS_PATH, columns=columns)
    wanted = {ticker.upper().replace(".", "-") for ticker in tickers}
    facts["symbol"] = facts["symbol"].fillna("").astype(str).str.upper().str.replace(".", "-", regex=False)
    facts = facts[facts["symbol"].isin(wanted)]
    facts = facts[facts["metric"].isin(["revenue", "shares_outstanding", "operating_income"])]
    form = facts["form"].fillna("").astype(str)
    facts = facts[form.str.startswith(("10-K", "10-Q"))]
    companies = pd.read_parquet(COMPANIES_PATH)
    book = build_book_from_frames(facts, companies, tickers)
    coverage = _coverage(book)
    STATE_CACHE.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(book.to_records()).to_parquet(STATE_CACHE, index=False)
    COVERAGE_PATH.write_text(json.dumps(coverage, indent=2))
    LOG.info(
        "Fundamentals: %s of %s names have a state, first filed %s",
        book.symbols_with_facts,
        book.symbols_requested,
        coverage["first_state_filed"],
    )
    return book, coverage


def _run_window(
    frames: dict[str, Any],
    membership: Any,
    sector_of: dict[str, str],
    *,
    entry: ConvictionEntrySpec | None,
    fundamentals: FundamentalBook | None,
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
        conviction_exit=V2_EXIT,
        conviction_entry=entry,
        fundamentals=fundamentals,
        simulate_end=simulate_end,
        entry_start=entry_start,
        run_books=("conviction",),
    )


def stated_fail_reasons(row: dict[str, Any]) -> list[str]:
    """0.3R, profit factor 1.4, 100 trades, and 2x slippage not negative.

    A year with fewer than 20 trades leaves the walk-forward median undefined.
    This book enters well under 20 names a year, so that thin-year flag is
    reported and does not by itself reject a variant.
    """
    reasons = []
    for reason in row.get("numeric_fail_reasons") or []:
        if (
            reason == "walk_forward_median_oos_expectancy_negative_or_thin"
            and row.get("walk_forward_median_oos_expectancy_r") is None
        ):
            continue
        reasons.append(str(reason))
    return reasons


def _year_rows(judged_years: list[dict[str, Any]], start: int, end: int) -> list[dict[str, Any]]:
    found = {int(row["year"]): row for row in judged_years}
    rows = []
    for year in range(start, end + 1):
        row = found.get(year)
        rows.append(
            {
                "year": year,
                "n": 0 if row is None else row["n"],
                "expectancy_r": None if row is None else row["expectancy_r"],
            }
        )
    return rows


def _summarize(result: dict[str, Any], stress: dict[str, Any], *, year_start: int, year_end: int) -> dict[str, Any]:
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
    raw_years = [
        {"year": row["year"], "n": row["n_closed"], "expectancy_r": row["expectancy_r"]}
        for row in judged["walk_forward"]
    ]
    stated = stated_fail_reasons(
        {
            "numeric_fail_reasons": reasons,
            "walk_forward_median_oos_expectancy_r": judged["walk_forward_median_oos_expectancy_r"],
        }
    )
    meta = result["meta"]
    return {
        "n_closed": judged["n_closed"],
        "expectancy_r": judged["expectancy_r"],
        "profit_factor": judged["profit_factor"],
        "max_drawdown_dollars": judged["max_drawdown_dollars"],
        "max_drawdown_pct": judged["max_drawdown_pct"],
        "stress_2x_expectancy_r": judged["stress_2x_expectancy_r"],
        "stress_2x_profit_factor": judged["stress_2x_profit_factor"],
        "walk_forward_median_oos_expectancy_r": judged["walk_forward_median_oos_expectancy_r"],
        "walk_forward": _year_rows(raw_years, year_start, year_end),
        "median_hold_days": median_hold_days(trades),
        "top5_r_share": top5_r_share(trades),
        "numeric_fail_reasons": reasons,
        "stated_fail_reasons": stated,
        "numeric_pass": not stated,
        "DEPLOY_READY": judged["DEPLOY_READY"],
        "deploy_ready_reasons": judged["deploy_ready_reasons"],
        "monte_carlo": judged["monte_carlo"],
        "entry_filter_stats": meta.get("entry_filter_stats"),
        "fundamentals_symbols_missing": meta.get("fundamentals_symbols_missing"),
    }


def _fmt(value: Any, digits: int = 3) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "n/a"
    if number != number:
        return "n/a"
    return f"{number:.{digits}f}"


def _mc(row: dict[str, Any]) -> str:
    mc = row.get("monte_carlo") or {}
    exp = mc.get("expectancy_r_percentiles") or {}
    dd = mc.get("drawdown_r_percentiles") or {}
    return (
        f"bootstrap expectancy p5 {_fmt(exp.get('p5'))}R, p50 {_fmt(exp.get('p50'))}R, "
        f"p95 {_fmt(exp.get('p95'))}R; permuted drawdown p95 {_fmt(dd.get('p95'))}R"
    )


def _table_row(label: str, book: str, row: dict[str, Any]) -> str:
    dd = row.get("max_drawdown_pct")
    share = row.get("top5_r_share")
    return (
        f"| {label} | {book} | {row.get('n_closed')} | {_fmt(row.get('expectancy_r'))} | "
        f"{_fmt(row.get('profit_factor'))} | {_fmt((dd or 0) * 100, 2)}% | "
        f"{_fmt(row.get('median_hold_days'), 1)} | {_fmt((share or 0) * 100, 1)}% |"
    )


def _render(payload: dict[str, Any]) -> str:
    finalist = payload["finalist"]
    dev = payload["development"][finalist]
    hold = payload["holdout"]
    v2_dev = payload["v2_development"]
    v2_hold = payload["v2_holdout"]
    coverage = payload["coverage"]
    lines = [
        "# Conviction entry v3",
        "",
        "Research replay only. The locked rule file, the live scanner, and order placement are unchanged. "
        "The envelope stays off in the live config. It is on inside this replay at 0.75% risk, ATR sizing, "
        "6% heat, and the regime kill switch.",
        "",
        f"Finalist: `{finalist}`. {payload['finalist_rule']}",
        "",
        "Exit is conviction v2: sell one third at +2R of the fill-to-initial-stop risk, then trail the "
        "rest under the 50-day average. The initial stop stays until that partial fills. Fills are the "
        "next open. Dollar volume is the prior 50 sessions excluding the signal day and must be at least "
        "$10M. Slippage is 15 bps per side. Open names are liquidated at the window's last close.",
        "",
        "## Fundamentals coverage",
        "",
        coverage["source"],
        "",
        (
            f"Of {coverage['symbols_requested']} current S&P 500 names, "
            f"{coverage['symbols_with_cik']} match a CIK and "
            f"{coverage['symbols_with_facts']} have a usable revenue and share-count comparison. "
            f"{coverage['symbols_missing_facts']} are excluded because the facts are missing. "
            f"The first usable state is filed {coverage['first_state_filed']}. "
            "SEC XBRL is thin before about 2009, so early years can be empty even though the price cache starts in 2004."
        ),
        "",
        coverage["sector_note"],
        "",
        coverage["universe_note"],
        "",
        "## Development versus holdout",
        "",
        "2020-2026 was already scored once with the old entry (conviction v2). "
        "The v2 rows below are a same-engine control, not a new discovery. "
        "The v3 holdout is the one 2020-2026 check, on the simplest rule. "
        "The other thresholds were scored on 2004-2019 only.",
        "",
        "| Window | Book | Trades | Expectancy R | Profit factor | Max DD | Median hold (days) | Top-5 share of net R |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
        _table_row("2004-2019", finalist, dev),
        _table_row("2004-2019", "v2", v2_dev),
        _table_row("2020-2026", finalist, hold),
        _table_row("2020-2026", "v2", v2_hold),
        "",
        f"Development 2x slippage: v3 {_fmt(dev['stress_2x_expectancy_r'])}R, v2 {_fmt(v2_dev['stress_2x_expectancy_r'])}R. "
        f"Holdout 2x slippage: v3 {_fmt(hold['stress_2x_expectancy_r'])}R, v2 {_fmt(v2_hold['stress_2x_expectancy_r'])}R.",
        "",
        (
            "A top-5 share above 100% means the five largest winners are bigger than the book's net R. "
            "The other trades lost enough to shrink the net below those five wins."
            if (hold.get("top5_r_share") or 0) > 1 or (dev.get("top5_r_share") or 0) > 1
            else ""
        ),
        "",
        f"Development Monte Carlo, {finalist}: {_mc(dev)}.",
        "",
        f"Holdout Monte Carlo, {finalist}: {_mc(hold)}.",
        "",
        "Numeric development pass: **" + ("yes" if dev["numeric_pass"] else "no") + "**. "
        "Numeric holdout pass: **" + ("yes" if hold["numeric_pass"] else "no") + "**.",
        "",
        "DEPLOY_READY is false. The price cache is still survivorship-biased.",
        "",
        f"### {finalist} entries by year, development",
        "",
        "| Year | Entries | Expectancy R |",
        "|---|---:|---:|",
    ]
    for row in dev["walk_forward"]:
        lines.append(f"| {row['year']} | {row['n']} | {_fmt(row['expectancy_r'])} |")
    lines.extend(
        [
            "",
            f"### {finalist} entries by year, holdout",
            "",
            "| Year | Entries | Expectancy R |",
            "|---|---:|---:|",
        ]
    )
    for row in hold["walk_forward"]:
        lines.append(f"| {row['year']} | {row['n']} | {_fmt(row['expectancy_r'])} |")
    dev_stats = dev.get("entry_filter_stats") or {}
    hold_stats = hold.get("entry_filter_stats") or {}
    lines.extend(
        [
            "",
            "## Chart candidates the fundamental filter removed",
            "",
            (
                f"Development chart candidates {dev_stats.get('chart_candidates', 0)}. "
                f"Failed the extension cap {dev_stats.get('failed_extension', 0)}. "
                f"Failed the sector test {dev_stats.get('failed_sector', 0)}. "
                f"Missing fundamentals {dev_stats.get('missing_fundamentals', 0)}. "
                f"Failed the revenue or dilution test {dev_stats.get('failed_fundamentals', 0)}. "
                f"Passed {dev_stats.get('passed', 0)}."
            ),
            "",
            (
                f"Holdout chart candidates {hold_stats.get('chart_candidates', 0)}. "
                f"Failed the extension cap {hold_stats.get('failed_extension', 0)}. "
                f"Failed the sector test {hold_stats.get('failed_sector', 0)}. "
                f"Missing fundamentals {hold_stats.get('missing_fundamentals', 0)}. "
                f"Failed fundamentals {hold_stats.get('failed_fundamentals', 0)}. "
                f"Passed {hold_stats.get('passed', 0)}."
            ),
            "",
            "## Variants tried on 2004-2019",
            "",
            "| Order | Name | Trades | Expectancy R | Profit factor | 2x slippage R | Numeric pass |",
            "|---:|---|---:|---:|---:|---:|---|",
        ]
    )
    for index, (name, row) in enumerate(payload["development"].items(), start=1):
        lines.append(
            f"| {index} | {name} | {row['n_closed']} | {_fmt(row['expectancy_r'])} | "
            f"{_fmt(row['profit_factor'])} | {_fmt(row['stress_2x_expectancy_r'])} | "
            f"{'yes' if row['numeric_pass'] else 'no'} |"
        )
    lines.extend(
        [
            "",
            f"Registered variants: {payload['variants_registered']}. "
            f"Variants actually run: {payload['variants_tried']}. "
            + (
                "Stopped at the first development pass."
                if payload["stopped_at_first_pass"]
                else "No variant cleared the development gate. The 2020-2026 check is the simplest rule only."
            ),
            "",
            "## Verdict",
            "",
            payload["verdict"],
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cache = SKILL_DIR / "research" / "cache" / "paper_book_clean"
    frames, membership, sector_of, tickers = _load_frames(cache)
    fundamentals, coverage = load_fundamentals(tickers)
    json_out = SKILL_DIR / "docs" / "conviction_entry_v3.json"
    saved: dict[str, Any] = {}
    if "--continue" in sys.argv and json_out.exists():
        saved = json.loads(json_out.read_text())
    development: dict[str, Any] = dict(saved.get("development") or {})
    finalist: ConvictionEntrySpec | None = None
    stopped = False
    for spec in SEARCH_ORDER:
        existing = development.get(spec.name)
        if existing is not None:
            if existing.get("numeric_pass"):
                finalist = spec
                stopped = True
                break
            continue
        LOG.info("Development variant %s", spec.name)
        base = _run_window(
            frames,
            membership,
            sector_of,
            entry=spec,
            fundamentals=fundamentals,
            slippage_bps=DEFAULT_SLIPPAGE_BPS,
            simulate_end=DEV_END,
            entry_start=None,
        )
        stress = _run_window(
            frames,
            membership,
            sector_of,
            entry=spec,
            fundamentals=fundamentals,
            slippage_bps=DEFAULT_SLIPPAGE_BPS * 2.0,
            simulate_end=DEV_END,
            entry_start=None,
        )
        summary = _summarize(base, stress, year_start=2004, year_end=2019)
        development[spec.name] = summary
        LOG.info(
            "%s n=%s exp=%s pf=%s pass=%s reasons=%s",
            spec.name,
            summary["n_closed"],
            summary["expectancy_r"],
            summary["profit_factor"],
            summary["numeric_pass"],
            summary["stated_fail_reasons"],
        )
        if summary["numeric_pass"]:
            finalist = spec
            stopped = True
            break
    if finalist is None:
        finalist = SEARCH_ORDER[0]
    reused_holdout = saved.get("finalist") == finalist.name and saved.get("holdout") and saved.get("v2_development")
    extra_holdout = ""
    if reused_holdout:
        LOG.info("Reusing the one holdout already scored for %s", finalist.name)
        hold = saved["holdout"]
        v2_dev = saved["v2_development"]
        v2_hold = saved["v2_holdout"]
    else:
        if saved.get("holdout") and saved.get("finalist") not in (None, finalist.name):
            extra_holdout = (
                f"An earlier pass scored {saved.get('finalist')} on 2020-2026 before the other "
                "development thresholds finished. That look was not used to choose the finalist."
            )
        LOG.info("Holdout once for %s", finalist.name)
        hold_base = _run_window(
            frames,
            membership,
            sector_of,
            entry=finalist,
            fundamentals=fundamentals,
            slippage_bps=DEFAULT_SLIPPAGE_BPS,
            simulate_end=None,
            entry_start=HOLD_START,
        )
        hold_stress = _run_window(
            frames,
            membership,
            sector_of,
            entry=finalist,
            fundamentals=fundamentals,
            slippage_bps=DEFAULT_SLIPPAGE_BPS * 2.0,
            simulate_end=None,
            entry_start=HOLD_START,
        )
        hold = _summarize(hold_base, hold_stress, year_start=2020, year_end=2026)
        LOG.info("v2 control, development")
        v2_base = _run_window(
            frames,
            membership,
            sector_of,
            entry=None,
            fundamentals=None,
            slippage_bps=DEFAULT_SLIPPAGE_BPS,
            simulate_end=DEV_END,
            entry_start=None,
        )
        v2_stress = _run_window(
            frames,
            membership,
            sector_of,
            entry=None,
            fundamentals=None,
            slippage_bps=DEFAULT_SLIPPAGE_BPS * 2.0,
            simulate_end=DEV_END,
            entry_start=None,
        )
        v2_dev = _summarize(v2_base, v2_stress, year_start=2004, year_end=2019)
        LOG.info("v2 control, holdout (window already seen with the old entry)")
        v2h_base = _run_window(
            frames,
            membership,
            sector_of,
            entry=None,
            fundamentals=None,
            slippage_bps=DEFAULT_SLIPPAGE_BPS,
            simulate_end=None,
            entry_start=HOLD_START,
        )
        v2h_stress = _run_window(
            frames,
            membership,
            sector_of,
            entry=None,
            fundamentals=None,
            slippage_bps=DEFAULT_SLIPPAGE_BPS * 2.0,
            simulate_end=None,
            entry_start=HOLD_START,
        )
        v2_hold = _summarize(v2h_base, v2h_stress, year_start=2020, year_end=2026)
    dev_row = development[finalist.name]
    if dev_row["numeric_pass"] and hold["numeric_pass"]:
        verdict = (
            f"{finalist.name} clears 0.3R and a 1.4 profit factor on 2004-2019 and on the one 2020-2026 check. "
            "DEPLOY_READY stays false because the prices are survivorship-biased and the sector map is today's GICS. "
            "That is a research result, not a promotion."
        )
    elif dev_row["numeric_pass"]:
        verdict = (
            f"{finalist.name} clears the development floors and fails the 2020-2026 check "
            f"({', '.join(hold.get('stated_fail_reasons') or []) or 'expectancy or profit factor'}). "
            "The fundamental filter was chosen on 2004-2019 only. It did not survive the holdout."
        )
    else:
        verdict = (
            "No pre-registered entry threshold clears 0.3R, a 1.4 profit factor, and 100 closed trades "
            "on 2004-2019. The one 2020-2026 check used the simplest rule. It was not used to pick a variant. "
            "Usable XBRL states start on 2009-04-29, and the first v3 entry is in 2010, so 2004-2009 are empty. "
            "From 2010 on, the trade count is limited by the sector, extension, and fundamental filters together. "
            "There is no point-in-time technology or moat score in this replay."
        )
    if extra_holdout:
        verdict = f"{verdict} {extra_holdout}"
    payload = {
        "variants_tried": len(development),
        "variants_registered": len(SEARCH_ORDER),
        "stopped_at_first_pass": stopped,
        "finalist": finalist.name,
        "finalist_rule": finalist.describe(),
        "coverage": coverage,
        "development": development,
        "holdout": hold,
        "v2_development": v2_dev,
        "v2_holdout": v2_hold,
        "verdict": verdict,
        "holdout_rule": "Entries on or after 2020-01-01 only. Indicators may use earlier bars. One v3 finalist. v2 is a control.",
        "development_rule": "Entries through 2019-12-31. Open names are liquidated at that close. 2020-2026 prices are not used.",
    }
    out = SKILL_DIR / "docs" / "CONVICTION_ENTRY_V3.md"
    json_out = SKILL_DIR / "docs" / "conviction_entry_v3.json"
    out.write_text(_render(payload))
    json_out.write_text(json.dumps(payload, indent=2, default=str))
    LOG.info("Wrote %s", out)


if __name__ == "__main__":
    main()
