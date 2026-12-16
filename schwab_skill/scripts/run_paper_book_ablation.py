#!/usr/bin/env python3
"""Replay the locked conviction and swing paper books and ablate one gate at a time.

Prices come from a local yfinance cache. This script does not call Schwab, does
not send orders, and does not rewrite the locked rule file.

From schwab_skill/:

    python scripts/run_paper_book_ablation.py
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from pathlib import Path
from typing import Any

import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from research.paper_book_ablation import (  # noqa: E402
    BOOT_DRAWS,
    BOOT_SEED,
    era_mean_r,
    followup_variants,
    loo_variants,
    render_report,
    run_variants,
    top_moving_gates,
)
from sp1500_membership import DEFAULT_MEMBERSHIP_PATH, tickers_as_of  # noqa: E402

LOG = logging.getLogger("paper_book_ablation")
_SYMBOL_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
LEDGER_NOTE = (
    "signal_edge_ledger.json says plugin_live is regime_v2_only as of 2026-10-08. "
    "This replay is not a promotion. No ledger row was signed, and neither paper book "
    "is a measured row in phase1_progress_signal_gate.json."
)


def _clean(symbols: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in symbols:
        sym = str(raw).strip().upper().replace(".", "-")
        if not _SYMBOL_RE.match(sym) or sym in seen:
            continue
        seen.add(sym)
        out.append(sym)
    return out


def _load_universe(cache: Path) -> tuple[list[str], dict[str, str], list[str]]:
    path = cache / "universe.json"
    if not path.exists():
        raise SystemExit(f"Missing {path}. Download the price cache before the replay.")
    payload = json.loads(path.read_text())
    symbols = _clean(list(payload.get("symbols") or []))
    sector = {sym: str(etf) for sym, etf in (payload.get("sector_etf_by_ticker") or {}).items() if sym in set(symbols)}
    etfs = _clean(list(payload.get("etfs") or []))
    return symbols, sector, etfs


def _load_frame(path: Path) -> pd.DataFrame | None:
    try:
        frame = pd.read_parquet(path)
    except Exception as exc:
        LOG.warning("Unreadable cache %s: %s", path.name, exc)
        return None
    if frame.empty:
        return None
    return frame


def _load_frames(cache: Path, symbols: list[str]) -> tuple[dict[str, pd.DataFrame], list[str]]:
    frames: dict[str, pd.DataFrame] = {}
    missing: list[str] = []
    for sym in symbols:
        path = cache / f"{sym}.parquet"
        if not path.exists():
            missing.append(sym)
            continue
        frame = _load_frame(path)
        if frame is None:
            missing.append(sym)
            continue
        frames[sym] = frame
    return frames, missing


def _membership_note() -> str:
    if not DEFAULT_MEMBERSHIP_PATH.exists():
        return "schwab_skill/data/sp1500_membership.csv is absent, so tickers_as_of returns None and every current name is eligible on every date it has bars."
    sample = tickers_as_of(pd.Timestamp("2015-01-02").date())
    if sample is None:
        return "The membership file was present but unreadable. The replay used current constituents."
    return f"Point-in-time membership was available ({len(sample)} names on 2015-01-02) but this replay still uses current constituents, because the cached bars are survivor prices only."


def main() -> None:
    parser = argparse.ArgumentParser(description="Ablate locked paper-book entry and exit gates.")
    parser.add_argument("--cache-dir", type=Path, default=SKILL_DIR / "research" / "cache" / "paper_book_ablation")
    parser.add_argument("--output", type=Path, default=SKILL_DIR / "docs" / "PAPER_BOOK_FILTER_ABLATION.md")
    parser.add_argument("--json-out", type=Path, default=SKILL_DIR / "docs" / "paper_book_filter_ablation.json")
    parser.add_argument("--boot", type=int, default=BOOT_DRAWS)
    parser.add_argument("--seed", type=int, default=BOOT_SEED)
    parser.add_argument("--max-symbols", type=int, default=0, help="Debug cap. 0 uses the full cached universe.")
    parser.add_argument(
        "--legacy-ffill",
        action="store_true",
        help="Unlimited ETF feature carry-forward. Default carries at most 3 trading sessions.",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    symbols, sector, etfs = _load_universe(args.cache_dir)
    if args.max_symbols:
        symbols = symbols[: args.max_symbols]
    needed = symbols + [sym for sym in etfs if sym not in symbols]
    if "SPY" not in needed:
        needed.append("SPY")
    frames, missing = _load_frames(args.cache_dir, needed)
    if "SPY" not in frames:
        raise SystemExit("SPY.parquet is missing from the cache, so there is no session calendar.")
    calendar = pd.DatetimeIndex(pd.to_datetime(frames["SPY"].index)).tz_localize(None).normalize()
    stocks = [sym for sym in symbols if sym in frames and sym not in set(etfs) and sym != "SPY"]
    LOG.info(
        "Loaded %s stocks, %s missing, calendar %s to %s",
        len(stocks),
        len(missing),
        calendar.min().date(),
        calendar.max().date(),
    )

    from research.paper_book_ablation import assemble_study

    study = assemble_study(
        frames,
        calendar=calendar,
        sector_of=sector,
        etfs=[sym for sym in etfs if sym != "SPY"],
        stock_symbols=stocks,
        legacy_ffill=bool(args.legacy_ffill),
    )
    del frames
    meta = dict(study.meta)
    meta["price_source"] = (
        "yfinance auto-adjusted daily bars, cached from 1990-01-01 through the latest session in the file"
    )
    meta["membership"] = "absent" if not DEFAULT_MEMBERSHIP_PATH.exists() else "present_not_applied"
    meta["missing_symbols"] = missing
    LOG.info("Assembly %s", {key: meta[key] for key in ("with_bars", "with_sector", "sessions", "fridays")})

    payload: dict[str, Any] = {
        "meta": meta,
        "n_boot": int(args.boot),
        "seed": int(args.seed),
        "eras": {},
        "focus": {},
        "followups": {},
        "ledger_note": LEDGER_NOTE,
        "bias": [
            "The universe is the current S&P 500, 400, and 600 from Wikipedia on the day the cache was built. Names that left the index, were acquired, or went to zero are absent. That is survivorship bias, and it tilts both books toward companies that lasted.",
            _membership_note(),
            "Sector ETFs are today's GICS sector for each current constituent, not the sector on the signal date. XLRE and XLC do not exist for the whole sample, so those sectors cannot rank in the top 3 before they have a 63- or 126-day return.",
            "Bars are split- and dividend-adjusted. A session with no print is skipped. The live conviction job can reread the prior close on a later as-of date; this replay does not.",
            "There is no operator story file, so the full conviction book never enters an 'already running' chart. Those charts can still take a round-robin slot.",
            "Removing the swing +2R partial also leaves the 21-day trail unarmed, because the live rule trails only after the partial.",
            "Closed-trade expectancy ignores positions still open on the last session. A gate that delays exits can look better or worse only because fewer trades have closed.",
            f"Symbols with no cached bars: {', '.join(missing) if missing else 'none'}.",
        ],
    }
    for book in ("conviction", "swing"):
        LOG.info("Leave-one-out %s", book)
        rows, stats = run_variants(study, book, loo_variants(book), n_boot=int(args.boot), seed=int(args.seed))
        focus = top_moving_gates(rows, k=3)
        LOG.info("%s focus gates: %s", book, focus)
        extra_rows, _extra_stats = run_variants(
            study,
            book,
            followup_variants(book, focus),
            n_boot=int(args.boot),
            seed=int(args.seed),
            baselines=stats,
        )
        payload[book] = rows
        payload["focus"][book] = focus
        payload["followups"][book] = extra_rows
        payload["eras"][book] = era_mean_r(stats["full"])
        full = next(row for row in rows if row["variant"] == "full")
        LOG.info(
            "%s full n=%s mean_r=%s win=%s",
            book,
            full["n_closed"],
            full["mean_r"],
            full["win_rate"],
        )

    text = render_report(payload)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text)
    args.json_out.write_text(json.dumps(payload, indent=2, default=str))
    LOG.info("Wrote %s and %s", args.output, args.json_out)


if __name__ == "__main__":
    main()
