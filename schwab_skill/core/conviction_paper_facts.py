"""Sourced fact lines for a conviction-paper alert.

Numbers come only from the payload that was fetched or loaded from a fixture.
A missing source drops that line. No model writes the text.

SEC requests use ``SEC_USER_AGENT`` (or a real ``EDGAR_USER_AGENT``). When that
contact string is unset, SEC lines are omitted. Nothing here places an order.

Ticker resolution uses the full SEC ``company_tickers.json`` map. A cache entry
that holds one CIK for every symbol is discarded. Companyfacts and submissions
are shown only when their CIK, or their entity name when the document has no
CIK, matches the requested ticker. A mismatch drops those lines.
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable

LOG = logging.getLogger(__name__)

REPLY_PROMPT = "Reply ✅ story holds · ❌ pass · ✏️ one-line story"

_REVENUE = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
)
_CASH = ("CashAndCashEquivalentsAtCarryingValue", "Cash")
_STI = (
    "ShortTermInvestments",
    "MarketableSecuritiesCurrent",
    "AvailableForSaleSecuritiesCurrent",
)
_OCF = ("NetCashProvidedByUsedInOperatingActivities",)
# Cover-page shares, then the balance-sheet outstanding count. Issued shares
# are a different number and are not a market-cap input.
_OUTSTANDING_SHARES = (
    "EntityCommonStockSharesOutstanding",
    "CommonStockSharesOutstanding",
)
_TICKER_INDEX_VERSION = 2
_TICKER_INDEX_KEY = "sec-tickers-v2"
_LEGACY_TICKER_INDEX_KEY = "sec-tickers"


def _day(value: str | None) -> date | None:
    text = str(value or "")[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _fact_row(item: Any, concept: str) -> dict[str, Any] | None:
    if not isinstance(item, dict):
        return None
    end = str(item.get("end") or "")
    if not end or item.get("val") is None:
        return None
    try:
        value = float(item["val"])
    except (TypeError, ValueError):
        return None
    start = str(item.get("start") or "")
    span = None
    if start and _day(start) and _day(end):
        span = (_day(end) - _day(start)).days  # type: ignore[operator]
    return {
        "end": end,
        "start": start,
        "val": value,
        "filed": str(item.get("filed") or "")[:10],
        "form": str(item.get("form") or ""),
        "span": span,
        "concept": concept,
    }


def _usd_rows(facts: dict[str, Any] | None, concepts: tuple[str, ...]) -> list[dict[str, Any]]:
    gaap = ((facts or {}).get("facts") or {}).get("us-gaap") or {}
    rows: list[dict[str, Any]] = []
    for concept in concepts:
        units = (((gaap.get(concept) or {}).get("units") or {}).get("USD")) or []
        for item in units:
            parsed = _fact_row(item, concept)
            if parsed is not None:
                rows.append(parsed)
    return rows


def _share_unit_rows(facts: dict[str, Any] | None, concepts: tuple[str, ...]) -> list[dict[str, Any]]:
    root = (facts or {}).get("facts") if isinstance(facts, dict) else None
    if not isinstance(root, dict):
        return []
    rows: list[dict[str, Any]] = []
    for namespace in ("dei", "us-gaap"):
        block = root.get(namespace) or {}
        if not isinstance(block, dict):
            continue
        for concept in concepts:
            concept_body = block.get(concept) or {}
            units = concept_body.get("units") if isinstance(concept_body, dict) else None
            if not isinstance(units, dict):
                continue
            raw_units = units.get("shares") or units.get("pure") or []
            if not isinstance(raw_units, list):
                continue
            for item in raw_units:
                parsed = _fact_row(item, concept)
                if parsed is not None:
                    rows.append(parsed)
    return rows


def _shares_series(facts: dict[str, Any]) -> list[dict[str, Any]]:
    """Outstanding share counts for one concept, cover page first.

    Market cap multiplies this count by the ticker's own close. Issued shares
    stay out of the series.
    """
    best: list[dict[str, Any]] = []
    for concept in _OUTSTANDING_SHARES:
        rows = _instant(_share_unit_rows(facts, (concept,)))
        if len(rows) >= 2:
            return rows
        if rows and not best:
            best = rows
    return best


def _outstanding_shares(facts: dict[str, Any]) -> tuple[float | None, str]:
    latest = _latest(_shares_series(facts))
    if latest is None or float(latest["val"]) <= 0:
        return None, ""
    return float(latest["val"]), str(latest.get("filed") or latest.get("end") or "")


def _latest(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not rows:
        return None
    return sorted(rows, key=lambda row: (row["end"], row["filed"]))[-1]


def _quarterly(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    picked: dict[str, dict[str, Any]] = {}
    for row in rows:
        span = row.get("span")
        if span is None or not (70 <= int(span) <= 110):
            continue
        prev = picked.get(row["end"])
        if prev is None or row["filed"] >= prev["filed"]:
            picked[row["end"]] = row
    return [picked[key] for key in sorted(picked)]


def _instant(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [row for row in rows if row.get("span") in (None, 0)]


def _money(value: float) -> str:
    sign = "-" if value < 0 else ""
    amount = abs(value)
    if amount >= 1_000_000_000:
        return f"{sign}${amount / 1_000_000_000:.2f}B"
    if amount >= 1_000_000:
        return f"{sign}${amount / 1_000_000:.1f}M"
    return f"{sign}${amount:,.0f}"


def _line(label: str, value: str, source: str, as_of: str) -> str:
    return f"{label}: {value} · {source} · as of {as_of}"


def _yoy_line(facts: dict[str, Any]) -> str | None:
    quarters = _quarterly(_usd_rows(facts, _REVENUE))
    if len(quarters) < 2:
        return None
    parts: list[str] = []
    as_of = ""
    for row in quarters[-4:]:
        end = _day(row["end"])
        if end is None:
            continue
        target = end - timedelta(days=365)
        match = None
        for prior in quarters:
            prior_end = _day(prior["end"])
            if prior_end is None or prior["end"] == row["end"]:
                continue
            if abs((prior_end - target).days) <= 20:
                match = prior
                break
        if match is None or match["val"] == 0:
            continue
        change = row["val"] / match["val"] - 1.0
        parts.append(f"{row['end']} {change:+.0%}")
        as_of = row["filed"] or row["end"]
    if len(parts) < 1:
        return None
    filed = as_of or quarters[-1]["filed"] or quarters[-1]["end"]
    return _line("Revenue y/y", "; ".join(parts[-4:]), "SEC companyfacts", filed)


def _cash_line(facts: dict[str, Any]) -> tuple[str | None, float | None, str]:
    cash = _latest(_instant(_usd_rows(facts, _CASH)))
    sti = _latest(_instant(_usd_rows(facts, _STI)))
    if cash is None and sti is None:
        return None, None, ""
    total = float(cash["val"] if cash else 0.0) + float(sti["val"] if sti else 0.0)
    as_of = max((cash or {}).get("end") or "", (sti or {}).get("end") or "")
    filed = max((cash or {}).get("filed") or "", (sti or {}).get("filed") or "") or as_of
    return _line("Cash + short-term investments", _money(total), "SEC companyfacts", filed), total, as_of


def _ocf_ttm(facts: dict[str, Any]) -> tuple[str | None, float | None, str]:
    quarters = _quarterly(_usd_rows(facts, _OCF))
    if len(quarters) < 4:
        return None, None, ""
    last = quarters[-4:]
    total = sum(float(row["val"]) for row in last)
    filed = last[-1]["filed"] or last[-1]["end"]
    return _line("TTM operating cash flow", _money(total), "SEC companyfacts", filed), total, filed


def _shares_line(facts: dict[str, Any]) -> tuple[str | None, float | None]:
    rows = _shares_series(facts)
    if len(rows) < 2:
        return None, None
    latest = _latest(rows)
    if latest is None:
        return None, None
    end = _day(latest["end"])
    if end is None or latest["val"] == 0:
        return None, None
    target = end - timedelta(days=365)
    prior = None
    for row in rows:
        row_end = _day(row["end"])
        if row_end is None or row["end"] == latest["end"]:
            continue
        if abs((row_end - target).days) <= 45:
            prior = row
            break
    if prior is None or prior["val"] == 0:
        return None, float(latest["val"])
    change = latest["val"] / prior["val"] - 1.0
    filed = latest["filed"] or latest["end"]
    text = _line(
        "Share count change 1y",
        f"{change:+.1%} ({prior['end']} to {latest['end']})",
        "SEC companyfacts",
        filed,
    )
    return text, float(latest["val"])


def _recent_forms(submissions: dict[str, Any] | None) -> list[tuple[str, str]]:
    recent = ((submissions or {}).get("filings") or {}).get("recent") or {}
    forms = recent.get("form") or []
    dates = recent.get("filingDate") or []
    out: list[tuple[str, str]] = []
    for form, filed in zip(forms, dates, strict=False):
        out.append((str(form), str(filed)[:10]))
    return out


def _shelf_line(submissions: dict[str, Any] | None, as_of: str) -> str | None:
    forms = _recent_forms(submissions)
    if not forms:
        return None
    anchor = _day(as_of) or date.today()
    hits = []
    for form, filed in forms:
        filed_day = _day(filed)
        if filed_day is None:
            continue
        if (anchor - filed_day).days > 365 or (anchor - filed_day).days < 0:
            continue
        upper = form.upper()
        if upper.startswith("S-3") or upper.startswith("424B"):
            hits.append(f"{upper} filed {filed}")
    if not hits:
        return None
    return _line("Recent shelf or prospectus", "; ".join(hits[:3]), "SEC submissions", as_of)


def _description_line(submissions: dict[str, Any] | None, nasdaq: dict[str, Any] | None) -> str | None:
    description = str((nasdaq or {}).get("description") or "").strip()
    if description:
        as_of = str((nasdaq or {}).get("as_of") or "")[:10] or "unknown"
        return _line("What it does", description, "Nasdaq profile", as_of)
    sic = str((submissions or {}).get("sicDescription") or "").strip()
    if sic:
        as_of = str((submissions or {}).get("as_of") or "")[:10] or "unknown"
        return _line("What it does", f"SIC: {sic}", "SEC submissions", as_of)
    return None


def _earnings_from_cadence(submissions: dict[str, Any] | None, alert_day: date) -> tuple[int, str] | None:
    reports = ((submissions or {}).get("filings") or {}).get("recent") or {}
    report_dates = reports.get("reportDate") or []
    form_names = reports.get("form") or []
    ends: list[date] = []
    for form, report in zip(form_names, report_dates, strict=False):
        if str(form).upper() not in {"10-Q", "10-K"}:
            continue
        day = _day(str(report))
        if day is not None:
            ends.append(day)
    ends = sorted(set(ends))
    if len(ends) < 2:
        return None
    gaps = [(ends[i] - ends[i - 1]).days for i in range(1, len(ends)) if 60 <= (ends[i] - ends[i - 1]).days <= 140]
    if not gaps:
        return None
    gap = sorted(gaps)[len(gaps) // 2]
    nxt = ends[-1] + timedelta(days=gap)
    while nxt < alert_day:
        nxt = nxt + timedelta(days=gap)
    return (nxt - alert_day).days, str((submissions or {}).get("as_of") or ends[-1].isoformat())[:10]


def _earnings_line(
    nasdaq: dict[str, Any] | None,
    submissions: dict[str, Any] | None,
    alert_day: date,
) -> str | None:
    raw = str((nasdaq or {}).get("next_earnings_date") or "")[:10]
    nxt = _day(raw)
    if nxt is not None:
        as_of = str((nasdaq or {}).get("as_of") or raw)[:10]
        return _line("Days to next earnings", str((nxt - alert_day).days), "Nasdaq earnings date", as_of)
    guessed = _earnings_from_cadence(submissions, alert_day)
    if guessed is None:
        return None
    days, as_of = guessed
    return _line("Days to next earnings", f"{days} (estimate)", "SEC submissions filing cadence", as_of)


def _short_line(finra: dict[str, Any] | None, shares: float | None) -> str | None:
    if not finra:
        return None
    as_of = str(finra.get("as_of") or finra.get("settlement_date") or "")[:10]
    if not as_of:
        return None
    days = finra.get("days_to_cover")
    short_shares = finra.get("short_interest_shares")
    parts: list[str] = []
    if short_shares is not None and shares and shares > 0:
        try:
            parts.append(f"short interest {float(short_shares) / float(shares):.1%} of shares")
        except (TypeError, ValueError):
            pass
    if days is not None:
        try:
            parts.append(f"days to cover {float(days):.1f}")
        except (TypeError, ValueError):
            pass
    if not parts:
        return None
    return _line("Short interest", "; ".join(parts), "FINRA short interest", as_of)


def _range_line(bars: Any, as_of: str) -> str | None:
    import pandas as pd

    from core.conviction_paper import normalize_bars

    frame = normalize_bars(bars)
    if frame is None:
        return None
    stamp = pd.Timestamp(as_of)
    if stamp.tzinfo is not None:
        stamp = stamp.tz_convert("UTC").tz_localize(None)
    window = frame.loc[: stamp.normalize()]
    if len(window) < 252:
        return None
    high = float(window["high"].tail(252).max())
    low = float(window["low"].tail(252).min())
    return _line("52w range", f"{low:.2f}–{high:.2f}", "daily bars", as_of)


def _market_cap_line(
    shares: float | None,
    close: float | None,
    price_as_of: str,
    shares_as_of: str,
    nasdaq: dict[str, Any] | None,
) -> str | None:
    """Market cap is this ticker's shares outstanding times its own close.

    ``shares`` has to be outstanding shares from a document that already
    matched the ticker. Issued shares, or another company's share count,
    times this close is not the market cap. When those shares are missing,
    the Nasdaq profile figure is the line.
    """
    if shares and close and shares > 0 and close > 0:
        cap = shares * close
        as_of = shares_as_of or price_as_of
        return _line(
            "Market cap",
            f"{_money(cap)} (shares × close {close:.2f})",
            "SEC companyfacts shares × daily close",
            as_of,
        )
    cap = (nasdaq or {}).get("market_cap")
    if cap is None:
        return None
    try:
        value = float(cap)
    except (TypeError, ValueError):
        return None
    as_of = str((nasdaq or {}).get("as_of") or "")[:10] or "unknown"
    return _line("Market cap", _money(value), "Nasdaq profile", as_of)


def build_fact_lines(
    *,
    symbol: str,
    close: float | None,
    as_of: str,
    bars: Any = None,
    companyfacts: dict[str, Any] | None = None,
    submissions: dict[str, Any] | None = None,
    finra: dict[str, Any] | None = None,
    nasdaq: dict[str, Any] | None = None,
    expected_cik: str | None = None,
    expected_title: str = "",
) -> dict[str, Any]:
    """One labeled line per fact that the payloads actually contain."""
    if expected_cik:
        companyfacts = _reject_mismatched_sec(
            "companyfacts",
            companyfacts,
            symbol=symbol,
            expected_cik=expected_cik,
            expected_title=expected_title,
        )
        submissions = _reject_mismatched_sec(
            "submissions",
            submissions,
            symbol=symbol,
            expected_cik=expected_cik,
            expected_title=expected_title,
        )
    lines: list[str] = []
    description = _description_line(submissions, nasdaq)
    if description:
        lines.append(description)
    shares_text = None
    cap_shares: float | None = None
    shares_as_of = ""
    if companyfacts:
        shares_text, _reported_shares = _shares_line(companyfacts)
        cap_shares, shares_as_of = _outstanding_shares(companyfacts)
    cap = _market_cap_line(cap_shares, close, as_of, shares_as_of, nasdaq)
    if cap:
        lines.append(cap)
    span = _range_line(bars, as_of) if bars is not None else None
    if span:
        lines.append(span)
    alert_day = _day(as_of) or date.today()
    earnings = _earnings_line(nasdaq, submissions, alert_day)
    if companyfacts:
        revenue = _yoy_line(companyfacts)
        if revenue:
            lines.append(revenue)
        cash_text, cash_total, _cash_as_of = _cash_line(companyfacts)
        ocf_text, ocf_total, ocf_as_of = _ocf_ttm(companyfacts)
        if cash_text:
            lines.append(cash_text)
        if ocf_text:
            lines.append(ocf_text)
        if cash_total is not None and ocf_total is not None and ocf_total < 0 and cash_total > 0:
            months = cash_total / (-ocf_total / 12.0)
            lines.append(
                _line(
                    "Runway months",
                    f"{months:.1f} (cash ÷ monthly TTM operating cash burn)",
                    "SEC companyfacts",
                    ocf_as_of,
                )
            )
        if shares_text:
            lines.append(shares_text)
    shelf = _shelf_line(submissions, as_of)
    if shelf:
        lines.append(shelf)
    short = _short_line(finra, cap_shares)
    if short:
        lines.append(short)
    block_lines = list(lines)
    if earnings:
        block_lines.append(earnings)
    block_lines.append(REPLY_PROMPT)
    return {
        "symbol": symbol,
        "earnings_line": earnings or "",
        "fact_block": "\n".join(block_lines),
    }


def cache_dir(skill_dir: Path | str) -> Path:
    return Path(skill_dir) / ".conviction_paper_facts"


def read_cached(skill_dir: Path | str, key: str, *, now: float, ttl_hours: float) -> dict[str, Any] | None:
    path = cache_dir(skill_dir) / f"{key}.json"
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    fetched = float(payload.get("fetched_at") or 0)
    if now - fetched > float(ttl_hours) * 3600.0:
        return None
    body = payload.get("body")
    return body if isinstance(body, dict) else None


def write_cached(skill_dir: Path | str, key: str, body: dict[str, Any], *, now: float) -> None:
    root = cache_dir(skill_dir)
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"{key}.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"fetched_at": now, "body": body}))
    tmp.replace(path)


def _discard_cached(skill_dir: Path | str, key: str) -> None:
    path = cache_dir(skill_dir) / f"{key}.json"
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        LOG.warning("Conviction fact cache delete failed for %s: %s", key, exc)


def load_source(
    skill_dir: Path | str,
    key: str,
    loader: Callable[[], dict[str, Any] | None],
    *,
    now: float | None = None,
    ttl_hours: float | None = None,
    accept: Callable[[dict[str, Any]], bool] | None = None,
) -> dict[str, Any] | None:
    """Cache-first. A loader failure or a failed identity check drops the source."""
    import time

    stamp = time.time() if now is None else now
    hours = 12.0 if ttl_hours is None else ttl_hours
    cached = read_cached(skill_dir, key, now=stamp, ttl_hours=hours)
    if cached is not None and (accept is None or accept(cached)):
        return cached
    if cached is not None:
        LOG.warning("Conviction fact cache %s failed validation; refetching", key)
        _discard_cached(skill_dir, key)
    try:
        body = loader()
    except Exception as exc:
        LOG.warning("Conviction fact source %s failed: %s", key, exc)
        return None
    if not isinstance(body, dict):
        return None
    if accept is not None and not accept(body):
        LOG.warning("Conviction fact source %s failed validation; dropping", key)
        return None
    try:
        write_cached(skill_dir, key, body, now=stamp)
    except OSError as exc:
        LOG.warning("Conviction fact cache write failed for %s: %s", key, exc)
    return body


def lookup_facts_from_payloads(
    symbol: str,
    close: float | None,
    as_of: str,
    bars: Any,
    payloads: dict[str, Any],
    *,
    expected_cik: str | None = None,
    expected_title: str = "",
) -> dict[str, str]:
    built = build_fact_lines(
        symbol=symbol,
        close=close,
        as_of=as_of,
        bars=bars,
        companyfacts=payloads.get("companyfacts"),
        submissions=payloads.get("submissions"),
        finra=payloads.get("finra"),
        nasdaq=payloads.get("nasdaq"),
        expected_cik=expected_cik,
        expected_title=expected_title,
    )
    return {
        "fact_block": str(built.get("fact_block") or ""),
        "earnings_line": str(built.get("earnings_line") or ""),
    }


def network_fact_lookup(
    skill_dir: Path | str, symbol: str, bars: Any, as_of: str, close: float | None
) -> dict[str, str]:
    """Live sources. SEC is skipped when SEC_USER_AGENT is unset. Failures drop lines."""
    from config import get_conviction_paper_fact_cache_hours, get_sec_user_agent

    root = Path(skill_dir)
    hours = get_conviction_paper_fact_cache_hours(root)
    user_agent = get_sec_user_agent(root)
    payloads: dict[str, Any] = {}
    expected_cik = ""
    expected_title = ""
    if user_agent:
        # The ticker file is one map for every symbol. A shared cache entry
        # that stores a single CIK makes every later ticker reuse it.
        identity = _resolve_ticker(root, symbol, user_agent, hours)
        expected_cik = (identity or {}).get("cik") or ""
        expected_title = (identity or {}).get("title") or ""
        if expected_cik:
            cik = expected_cik
            facts = load_source(
                root,
                f"{symbol}-companyfacts",
                lambda: _http_json(
                    f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json",
                    {"User-Agent": user_agent, "Accept": "application/json"},
                ),
                ttl_hours=hours,
                accept=_accept_matching("companyfacts", symbol, cik, expected_title),
            )
            subs = load_source(
                root,
                f"{symbol}-submissions",
                lambda: _http_json(
                    f"https://data.sec.gov/submissions/CIK{cik}.json",
                    {"User-Agent": user_agent, "Accept": "application/json"},
                ),
                ttl_hours=hours,
                accept=_accept_matching("submissions", symbol, cik, expected_title),
            )
            if isinstance(facts, dict):
                payloads["companyfacts"] = facts
            if isinstance(subs, dict):
                subs = dict(subs)
                subs.setdefault("as_of", datetime.now().date().isoformat())
                payloads["submissions"] = subs
    nasdaq = load_source(
        root,
        f"{symbol}-nasdaq",
        lambda: _nasdaq_profile(symbol),
        ttl_hours=hours,
    )
    finra = load_source(
        root,
        f"{symbol}-finra",
        lambda: _finra_short_interest(symbol),
        ttl_hours=hours,
    )
    if isinstance(nasdaq, dict):
        payloads["nasdaq"] = nasdaq
    if isinstance(finra, dict):
        payloads["finra"] = finra
    return lookup_facts_from_payloads(
        symbol,
        close,
        as_of,
        bars,
        payloads,
        expected_cik=expected_cik or None,
        expected_title=expected_title,
    )


# Nasdaq's quote API closes or stalls non-browser user-agents (RemoteDisconnected
# / read timeout) and requires assetclass=stocks on /info and /summary.
_NASDAQ_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.nasdaq.com/",
    "Origin": "https://www.nasdaq.com",
    "Connection": "close",
}


def _http_json(
    url: str,
    headers: dict[str, str],
    *,
    method: str = "GET",
    body: dict | None = None,
    timeout: float = 20,
    retries: int = 0,
) -> dict[str, Any] | None:
    import time

    import requests

    attempts = max(1, int(retries) + 1)
    last_exc: BaseException | None = None
    for attempt in range(attempts):
        try:
            response = requests.request(method, url, headers=headers, json=body, timeout=timeout)
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as exc:
            last_exc = exc
            if attempt + 1 >= attempts:
                raise
            time.sleep(0.5 * (attempt + 1))
            continue
        if response.status_code != 200:
            LOG.warning("Fact request failed: %s %s", response.status_code, url.split("?")[0])
            return None
        data = response.json()
        return data if isinstance(data, dict) else None
    if last_exc is not None:
        raise last_exc
    return None


def _nasdaq_number(value: Any) -> float | None:
    if isinstance(value, dict):
        value = value.get("value")
    if value is None:
        return None
    text = str(value).replace(",", "").replace("$", "").strip()
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def _normalize_cik(value: Any) -> str:
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    if not digits or int(digits) == 0:
        return ""
    return digits.zfill(10)


def _compact_name(value: Any) -> str:
    return "".join(ch for ch in str(value or "").upper() if ch.isalnum())


def _names_refer_to_same_company(left: Any, right: Any) -> bool:
    a = _compact_name(left)
    b = _compact_name(right)
    if len(a) < 6 or len(b) < 6:
        return False
    shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
    return longer.startswith(shorter)


def sec_document_matches(
    document: dict[str, Any] | None,
    *,
    symbol: str,
    expected_cik: str,
    expected_title: str = "",
) -> bool:
    """True when this SEC document is the requested ticker.

    A CIK on the document must equal the CIK resolved for ``symbol``. When
    the document has no CIK, the entity name has to match the ticker-index
    title. A submissions ticker list that omits ``symbol`` is a mismatch.
    """
    if not isinstance(document, dict):
        return False
    symbol_name = str(symbol or "").strip().upper()
    listed = document.get("tickers")
    if isinstance(listed, list) and any(str(item).strip() for item in listed):
        names = {str(item).strip().upper() for item in listed if str(item).strip()}
        if symbol_name not in names:
            return False
    expected = _normalize_cik(expected_cik)
    doc_cik = _normalize_cik(document.get("cik"))
    if expected and doc_cik:
        return doc_cik == expected
    label = document.get("entityName") or document.get("name")
    return _names_refer_to_same_company(label, expected_title)


def _reject_mismatched_sec(
    kind: str,
    document: dict[str, Any] | None,
    *,
    symbol: str,
    expected_cik: str,
    expected_title: str,
) -> dict[str, Any] | None:
    if not isinstance(document, dict):
        return None
    if sec_document_matches(
        document,
        symbol=symbol,
        expected_cik=expected_cik,
        expected_title=expected_title,
    ):
        return document
    LOG.warning(
        "Dropping SEC %s for %s: document cik=%s entity=%s does not match CIK %s",
        kind,
        symbol,
        document.get("cik"),
        document.get("entityName") or document.get("name"),
        _normalize_cik(expected_cik),
    )
    return None


def _accept_matching(
    kind: str, symbol: str, expected_cik: str, expected_title: str
) -> Callable[[dict[str, Any]], bool]:
    def _accept(body: dict[str, Any]) -> bool:
        return (
            _reject_mismatched_sec(
                kind,
                body,
                symbol=symbol,
                expected_cik=expected_cik,
                expected_title=expected_title,
            )
            is not None
        )

    return _accept


def _ticker_index_ok(body: dict[str, Any]) -> bool:
    if not isinstance(body, dict) or body.get("version") != _TICKER_INDEX_VERSION:
        return False
    tickers = body.get("tickers")
    if not isinstance(tickers, dict) or len(tickers) < 2:
        return False
    ciks: set[str] = set()
    for row in tickers.values():
        if not isinstance(row, dict):
            return False
        cik = _normalize_cik(row.get("cik"))
        if not cik:
            return False
        ciks.add(cik)
    return len(ciks) >= 2


def _accept_ticker_index(body: dict[str, Any]) -> bool:
    if _ticker_index_ok(body):
        return True
    LOG.warning("SEC ticker cache failed the CIK check; it does not map tickers to distinct CIKs")
    return False


def _fetch_ticker_index(user_agent: str) -> dict[str, Any] | None:
    payload = _http_json(
        "https://www.sec.gov/files/company_tickers.json",
        {"User-Agent": user_agent, "Accept": "application/json"},
    )
    if not isinstance(payload, dict) or not payload:
        return None
    tickers: dict[str, dict[str, str]] = {}
    for item in payload.values():
        if not isinstance(item, dict):
            continue
        ticker = str(item.get("ticker") or "").strip().upper()
        cik = _normalize_cik(item.get("cik_str"))
        if not ticker or not cik:
            continue
        tickers[ticker] = {"cik": cik, "title": str(item.get("title") or "").strip()}
    body = {"version": _TICKER_INDEX_VERSION, "tickers": tickers}
    if not _ticker_index_ok(body):
        LOG.warning("SEC company_tickers.json did not yield distinct CIKs; not caching")
        return None
    return body


def _resolve_ticker(skill_dir: Path, symbol: str, user_agent: str, hours: float) -> dict[str, str] | None:
    legacy = cache_dir(skill_dir) / f"{_LEGACY_TICKER_INDEX_KEY}.json"
    if legacy.exists():
        LOG.warning(
            "Discarding legacy SEC ticker cache %s; it stored one CIK for every symbol",
            legacy.name,
        )
        _discard_cached(skill_dir, _LEGACY_TICKER_INDEX_KEY)
    cached = load_source(
        skill_dir,
        _TICKER_INDEX_KEY,
        lambda: _fetch_ticker_index(user_agent),
        ttl_hours=max(float(hours), 24.0),
        accept=_accept_ticker_index,
    )
    row = ((cached or {}).get("tickers") or {}).get(str(symbol or "").strip().upper())
    if not isinstance(row, dict):
        return None
    cik = _normalize_cik(row.get("cik"))
    if not cik:
        return None
    return {"cik": cik, "title": str(row.get("title") or "").strip()}


def _nasdaq_profile(symbol: str) -> dict[str, Any] | None:
    ticker = str(symbol or "").strip().upper()
    if not ticker:
        return None
    headers = dict(_NASDAQ_HEADERS)
    info = _http_json(
        f"https://api.nasdaq.com/api/quote/{ticker}/info?assetclass=stocks",
        headers,
        retries=2,
    )
    summary = _http_json(
        f"https://api.nasdaq.com/api/quote/{ticker}/summary?assetclass=stocks",
        headers,
        retries=2,
    )
    data = (info or {}).get("data") if isinstance(info, dict) else None
    if not isinstance(data, dict):
        data = {}
    extra = (summary or {}).get("data") if isinstance(summary, dict) else None
    if isinstance(extra, dict):
        summary_data = extra.get("summaryData") if isinstance(extra.get("summaryData"), dict) else extra
        if isinstance(summary_data, dict):
            earnings = summary_data.get("EarningsDate") or summary_data.get("nextEarningsDate")
            if isinstance(earnings, dict):
                earnings = earnings.get("value")
            if earnings and "next_earnings_date" not in data:
                data["next_earnings_date"] = str(earnings)[:10]
            cap = _nasdaq_number(summary_data.get("MarketCap"))
            if cap is not None and "market_cap" not in data:
                data["market_cap"] = cap
    if not data:
        return None
    data = dict(data)
    data.setdefault("as_of", datetime.now().date().isoformat())
    if "description" not in data and data.get("companyName"):
        data["description"] = str(data.get("companyName"))
    return data


def _finra_short_interest(symbol: str) -> dict[str, Any] | None:
    payload = _http_json(
        "https://api.finra.org/data/group/otcMarket/name/consolidatedShortInterest",
        {"Accept": "application/json", "Content-Type": "application/json"},
        method="POST",
        body={
            "compareFilters": [{"compareType": "equal", "fieldName": "symbolCode", "fieldValue": symbol}],
            "limit": 1,
        },
    )
    rows = None
    if isinstance(payload, dict):
        rows = payload.get("return") or payload.get("data")
    if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
        return None
    row = rows[0]
    shares = row.get("currentShortPositionQuantity") or row.get("shortInterest")
    days = row.get("daysToCoverQuantity") or row.get("daysToCover")
    settled = str(row.get("settlementDate") or row.get("settlementDateIso") or "")[:10]
    if shares is None and days is None:
        return None
    return {
        "as_of": settled or datetime.now().date().isoformat(),
        "settlement_date": settled,
        "short_interest_shares": shares,
        "days_to_cover": days,
    }
