"""Build the Filing Intelligence universe from EDGAR tickers and cached bars."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

from config import get_filing_intel_min_adv_usd, get_filing_intel_min_mcap_usd

from .prices import adv50_usd, last_completed_close, load_daily_bars
from .store import seed_watchlist, upsert_company, watchlist_roles

LOG = logging.getLogger(__name__)

COMMON_EXCHANGES = {"NYSE", "Nasdaq", "NYSE American", "NYSE MKT", "NASDAQ"}
DROP_NAME_TOKENS = (" ETF", " FUND", " WARRANT", " UNIT", " PREFERRED", " PF", " WT")


def _is_common_title(title: str) -> bool:
    upper = f" {title.upper()} "
    return not any(token in upper for token in DROP_NAME_TOKENS)


def parse_exchange_index(payload: dict[str, Any]) -> list[dict[str, str]]:
    fields = payload.get("fields") or ["cik", "name", "ticker", "exchange"]
    rows = payload.get("data") or []
    out: list[dict[str, str]] = []
    for raw in rows:
        item = {fields[i]: raw[i] for i in range(min(len(fields), len(raw)))}
        ticker = str(item.get("ticker") or "").upper().strip()
        cik = str(item.get("cik") or "").zfill(10)
        name = str(item.get("name") or "")
        exchange = str(item.get("exchange") or "")
        if not ticker or not cik:
            continue
        out.append({"ticker": ticker, "cik": cik, "name": name, "exchange": exchange})
    return out


def build_universe(
    session: Session,
    *,
    exchange_payload: dict[str, Any],
    shares_by_ticker: dict[str, float | None],
    skill_dir=None,
    as_of: str | None = None,
) -> dict[str, Any]:
    seed_watchlist(session)
    roles = watchlist_roles(session)
    min_mcap = get_filing_intel_min_mcap_usd(skill_dir)
    min_adv = get_filing_intel_min_adv_usd(skill_dir)
    kept = 0
    reasons: dict[str, int] = {}
    seen: set[str] = set()
    for row in parse_exchange_index(exchange_payload):
        ticker = row["ticker"]
        if ticker in seen:
            continue
        seen.add(ticker)
        reason = "ok"
        in_universe = True
        if row["exchange"] not in COMMON_EXCHANGES:
            reason = "not_common"
            in_universe = False
        elif not _is_common_title(row["name"]):
            reason = "not_common"
            in_universe = False
        bars = load_daily_bars(ticker, skill_dir=skill_dir, as_of=as_of)
        close, _price_date = last_completed_close(bars)
        shares = shares_by_ticker.get(ticker)
        mcap = (shares * close) if shares and close else None
        adv = adv50_usd(bars)
        if in_universe and (bars is None or bars.empty):
            reason = "no_bars"
            in_universe = False
        elif in_universe and (mcap is None or mcap < min_mcap):
            reason = "mcap_below_min"
            in_universe = False
        elif in_universe and (adv is None or adv < min_adv):
            reason = "adv_below_min"
            in_universe = False
        if ticker in roles:
            in_universe = True
            if reason != "ok":
                reason = f"watchlist_{reason}"
        upsert_company(
            session,
            {
                "cik": row["cik"],
                "ticker": ticker,
                "name": row["name"][:200],
                "in_universe": in_universe,
                "universe_reason": reason,
                "bench_role": roles.get(ticker, "none"),
            },
        )
        reasons[reason] = reasons.get(reason, 0) + 1
        if in_universe:
            kept += 1
    session.commit()
    return {"kept": kept, "reasons": reasons, "coverage": "current_ticker_membership"}
