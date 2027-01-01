"""SIC sector and industry profile from the SEC submissions API."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .cache import load_stream, store_stream
from .client import JsonFetcher
from .clocks import latest_stamp, stamp_block, stores_current_summary
from .identity import lookup_identity, ticker_index_ready
from .settings import cache_dir
from .submissions import filing_rows, load_submissions

SIC_DIVISIONS: tuple[tuple[int, int, str], ...] = (
    (100, 999, "Agriculture, Forestry, Fishing"),
    (1000, 1499, "Mining"),
    (1500, 1799, "Construction"),
    (2000, 3999, "Manufacturing"),
    (4000, 4999, "Transportation & Public Utilities"),
    (5000, 5199, "Wholesale Trade"),
    (5200, 5999, "Retail Trade"),
    (6000, 6799, "Finance, Insurance, Real Estate"),
    (7000, 8999, "Services"),
    (9100, 9729, "Public Administration"),
)


def sic_division(sic: str | None) -> str | None:
    try:
        code = int(str(sic or "").strip())
    except ValueError:
        return None
    for start, end, label in SIC_DIVISIONS:
        if start <= code <= end:
            return label
    return None


def build_profile(
    symbol: str,
    *,
    skill_dir: Path | None = None,
    as_of: str | None = None,
    fetcher: JsonFetcher | None = None,
    allow_fetch: bool = True,
    force: bool = False,
) -> dict[str, Any]:
    ticker = str(symbol or "").strip().upper()
    identity = lookup_identity(ticker, skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force)
    if identity is None:
        if not ticker_index_ready(skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force):
            return _empty(ticker, "No data yet")
        return _empty(ticker, "CIK not found for this symbol.")
    submissions = load_submissions(identity["cik"], skill_dir, fetcher=fetcher, allow_fetch=allow_fetch, force=force)
    if not submissions:
        cached = load_stream(cache_dir(skill_dir), "profile", ticker)
        if cached:
            return cached
        return _empty(ticker, "No data yet")
    sic = str(submissions.get("sic") or "").strip() or None
    rows = filing_rows(submissions)
    accepted = latest_stamp([row.get("accepted_at") for row in rows[:1]])
    payload = {
        "status": "ok" if sic else "no_data_yet",
        "symbol": ticker,
        "cik": identity["cik"],
        "name": str(submissions.get("name") or identity.get("title") or ticker),
        "sic": sic,
        "sic_description": str(submissions.get("sicDescription") or "").strip() or None,
        "sic_division": sic_division(sic),
        "tickers": list(submissions.get("tickers") or [ticker]),
        "exchanges": list(submissions.get("exchanges") or []),
        "fiscal_year_end": submissions.get("fiscalYearEnd"),
        "state_of_incorporation": submissions.get("stateOfIncorporation"),
        "message": None if sic else "No data yet",
        **stamp_block(source="sec_edgar_submissions", as_of=accepted, accepted_at=accepted),
        "query_as_of": as_of,
    }
    if stores_current_summary(as_of):
        store_stream(cache_dir(skill_dir), "profile", ticker, payload)
    return payload


def _empty(symbol: str, message: str) -> dict[str, Any]:
    return {
        "status": "no_data_yet",
        "symbol": symbol,
        "cik": None,
        "name": None,
        "sic": None,
        "sic_description": None,
        "sic_division": None,
        "tickers": [],
        "exchanges": [],
        "message": message if message else "No data yet",
        **stamp_block(source="sec_edgar_submissions", as_of=None),
    }
