"""Refresh free platform market-data caches. Research only; no orders."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from core.platform_earnings import load_company_tickers, load_submissions  # noqa: E402
from core.platform_macro_supplement import SERIES, refresh_series  # noqa: E402
from core.platform_short_interest import refresh_short_interest  # noqa: E402
from core.point_in_time import market_today  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Refresh FINRA, FRED, and SEC earnings caches.")
    parser.add_argument("--as-of", default=market_today())
    parser.add_argument("--tickers", default="", help="Comma-separated tickers for earnings submissions")
    args = parser.parse_args()
    report: dict[str, object] = {"as_of": args.as_of}
    si = refresh_short_interest(as_of=args.as_of, skill_dir=SKILL_DIR)
    report["short_interest"] = (
        None if si is None else {"settlement_date": si.get("settlement_date"), "rows": si.get("row_count")}
    )
    fred = {}
    for spec in SERIES:
        rec = refresh_series(spec["id"], skill_dir=SKILL_DIR)
        fred[spec["id"]] = None if rec is None else rec.get("retrieved_at")
    report["fred"] = fred
    tickers = [part.strip().upper() for part in args.tickers.split(",") if part.strip()]
    if tickers:
        load_company_tickers(skill_dir=SKILL_DIR, fetch=True)
        fetched = {}
        for ticker in tickers:
            payload, origin = load_submissions(ticker, skill_dir=SKILL_DIR, fetch=True)
            fetched[ticker] = origin if payload else None
        report["earnings"] = fetched
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
