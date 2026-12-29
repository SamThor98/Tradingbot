"""Research desk views built only from measured inputs.

Missing prices, filings, estimates, and bars stay null. Callers must not
invent CIO Brain fields the local stores do not have.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
NOTE_COLUMNS = ("published", "observation", "inside")
LIBRARY_SUFFIXES = {".pdf", ".txt", ".md", ".csv"}
MAX_LIBRARY_BYTES = 10 * 1024 * 1024
STAGE2_FAMILIES = {"stage2", "both"}
PEAD_FAMILIES = {"pead_primary", "both"}
FINANCIAL_FIELDS = (
    ("revenue", "Revenue"),
    ("assets", "Assets"),
    ("liabilities", "Liabilities"),
    ("equity", "Equity"),
    ("debt", "Debt"),
    ("fcf", "Free cash flow"),
    ("netinc", "Net income"),
    ("roe", "ROE"),
    ("grossmargin", "Gross margin"),
    ("netmargin", "Net margin"),
)
VALUATION_FIELDS = (
    ("pe", "P/E"),
    ("ps", "P/S"),
    ("evebitda", "EV/EBITDA"),
    ("pb", "P/B"),
    ("fcf_yield", "FCF yield"),
    ("grossmargin", "Gross margin"),
    ("netmargin", "Net margin"),
    ("roe", "ROE"),
)

SOURCE_GAPS = (
    {
        "id": "global_equities",
        "label": "Global equities",
        "reason": "This desk covers the US book. Non-US company files are not loaded.",
    },
    {
        "id": "consensus",
        "label": "Paid consensus and expert chatter",
        "reason": "No consensus or expert-chatter feed is connected.",
    },
    {
        "id": "rates_credit",
        "label": "10-year yield and credit spreads",
        "reason": "Those series are shown only when a current provider already returns them.",
    },
    {
        "id": "financing_terms",
        "label": "Offer price, discount, and 5-session financing reaction",
        "reason": "Shown only when stored filings or bars contain those fields.",
    },
    {
        "id": "shared_vault",
        "label": "Shared research vault",
        "reason": "Library uploads stay on this machine. There is no shared CIO Brain corpus.",
    },
    {
        "id": "nlp_kpis",
        "label": "Filing NLP operating KPIs",
        "reason": "Guest traffic, mix, and similar drivers appear only when stored filings already contain those facts.",
    },
    {
        "id": "synthetic_map",
        "label": "Illustrative market sandbox",
        "reason": "The map ranks measured sector vs-SPY rows. Synthetic importance scores are not used.",
    },
)


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _today() -> str:
    return date.today().isoformat()


def _text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _num(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    return number


def _ticker(value: Any) -> str:
    symbol = _text(value).upper()
    return symbol if TICKER_RE.match(symbol) else ""


def session_return(closes: list[float], sessions: int) -> float | None:
    """Percent change over `sessions` completed bars. None if the window is short."""
    if sessions <= 0 or len(closes) <= sessions:
        return None
    start = closes[-(sessions + 1)]
    end = closes[-1]
    if start == 0:
        return None
    return round(((end / start) - 1.0) * 100.0, 2)


def closes_from_bars(bars: Any) -> list[float]:
    if bars is None:
        return []
    try:
        series = bars["close"] if hasattr(bars, "__getitem__") else None
    except Exception:
        series = None
    if series is None:
        return []
    out: list[float] = []
    for value in list(series):
        number = _num(value)
        if number is not None:
            out.append(number)
    return out


def returns_from_closes(closes: list[float]) -> dict[str, float | None]:
    return {
        "ret_1s": session_return(closes, 1),
        "ret_5s": session_return(closes, 5),
        "ret_20s": session_return(closes, 20),
    }


def above_sma(closes: list[float], window: int = 50) -> bool | None:
    if len(closes) < window:
        return None
    avg = sum(closes[-window:]) / float(window)
    return closes[-1] > avg


def _scan_rows(last_scan: dict[str, Any] | None) -> list[dict[str, Any]]:
    scan = last_scan if isinstance(last_scan, dict) else {}
    rows: list[dict[str, Any]] = []
    for key in ("signals", "shortlist_signals"):
        raw = scan.get(key)
        if isinstance(raw, list):
            rows.extend(item for item in raw if isinstance(item, dict))
    return rows


def _scan_tickers(last_scan: dict[str, Any] | None) -> list[str]:
    seen: list[str] = []
    for row in _scan_rows(last_scan):
        symbol = _ticker(row.get("ticker") or row.get("symbol"))
        if symbol and symbol not in seen:
            seen.append(symbol)
    return seen


def _holding_tickers(portfolio: dict[str, Any] | None) -> list[str]:
    book = portfolio if isinstance(portfolio, dict) else {}
    positions = book.get("positions") or book.get("rows") or []
    seen: list[str] = []
    if not isinstance(positions, list):
        return seen
    for row in positions:
        if not isinstance(row, dict):
            continue
        symbol = _ticker(row.get("ticker") or row.get("symbol"))
        if symbol and symbol not in seen:
            seen.append(symbol)
    return seen


def _sector_rows(heatmap: dict[str, Any] | None) -> list[dict[str, Any]]:
    payload = heatmap if isinstance(heatmap, dict) else {}
    rows = payload.get("rows")
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict)]


def entry_family(row: dict[str, Any] | None) -> str:
    payload = row if isinstance(row, dict) else {}
    return _text(payload.get("entry_family") or payload.get("strategy") or payload.get("strategy_id")).lower()


def is_stage2_row(row: dict[str, Any] | None) -> bool:
    payload = row if isinstance(row, dict) else {}
    family = entry_family(payload)
    if family in STAGE2_FAMILIES:
        return True
    stage_flag = payload.get("stage2")
    if stage_flag is None:
        stage_flag = payload.get("is_stage_2")
    if stage_flag is True:
        return True
    return _text(payload.get("stage")).lower() in {"2", "stage2", "stage_2"}


def is_pead_row(row: dict[str, Any] | None) -> bool:
    family = entry_family(row)
    return family in PEAD_FAMILIES or "pead" in family


def short_event_summary(item: dict[str, Any] | None) -> str | None:
    payload = item if isinstance(item, dict) else {}
    summary = _text(payload.get("summary"))
    change = _text(payload.get("change_type"))
    accession = _text(payload.get("accession"))
    raw_markers = ("SECURITIES AND EXCHANGE COMMISSION", "UNITED STATES", "FORM 8-K", "Item 1.01")
    looks_raw = len(summary) > 280 or any(marker.lower() in summary.lower() for marker in raw_markers)
    if summary and not looks_raw:
        return summary[:280]
    bits = [part for part in (change.replace("_", " ") if change else "", accession) if part]
    return " · ".join(bits) or None


def filing_sec_url(item: dict[str, Any] | None) -> str | None:
    payload = item if isinstance(item, dict) else {}
    cik = _text(payload.get("cik")).lstrip("0")
    accession = _text(payload.get("accession"))
    if not cik or not accession:
        return None
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{accession}-index.html"


def filing_excerpt(item: dict[str, Any] | None, *, limit: int = 220) -> str | None:
    payload = item if isinstance(item, dict) else {}
    evidence = " ".join(_text(payload.get("evidence")).split())
    if not evidence:
        return None
    if len(evidence) <= limit:
        return evidence
    return evidence[:limit] + "…"


def filing_record(item: dict[str, Any] | None) -> dict[str, Any]:
    payload = item if isinstance(item, dict) else {}
    return {
        "event_date": _text(payload.get("event_date")) or None,
        "change_type": _text(payload.get("change_type")) or None,
        "summary": short_event_summary(payload),
        "source": _text(payload.get("source")) or "filing_intel",
        "accession": _text(payload.get("accession")) or None,
        "cik": _text(payload.get("cik")) or None,
        "excerpt": filing_excerpt(payload),
        "sec_url": filing_sec_url(payload),
    }


def pick_reported_pead(rows: list[dict[str, Any]] | None, *, today: str | None = None) -> dict[str, Any] | None:
    cutoff = today or _today()
    reported: list[dict[str, Any]] = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        day = _text(row.get("date"))[:10]
        if not day or day > cutoff:
            continue
        if _num(row.get("actual_eps")) is None:
            continue
        reported.append(row)
    if not reported:
        return None
    return sorted(reported, key=lambda item: _text(item.get("date")))[-1]


def pick_upcoming_pead(rows: list[dict[str, Any]] | None, *, today: str | None = None) -> dict[str, Any] | None:
    cutoff = today or _today()
    upcoming: list[dict[str, Any]] = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        day = _text(row.get("date"))[:10]
        if day and day > cutoff:
            upcoming.append(row)
    if not upcoming:
        return None
    return sorted(upcoming, key=lambda item: _text(item.get("date")))[0]


def median_or_none(values: list[float]) -> float | None:
    clean = sorted(item for item in values if item is not None)
    if not clean:
        return None
    mid = len(clean) // 2
    if len(clean) % 2:
        return round(clean[mid], 4)
    return round((clean[mid - 1] + clean[mid]) / 2.0, 4)


def _standout_sentence(heatmap: dict[str, Any] | None, scan_count: int, holding_count: int) -> str:
    rows = _sector_rows(heatmap)
    spy = _num((heatmap or {}).get("spy_return")) if isinstance(heatmap, dict) else None
    if not rows:
        if scan_count:
            return f"The last scan has {scan_count} names. Sector leadership is not loaded yet."
        return "No measured sector or scan facts are loaded yet. Open Brief after a scan or sector refresh."
    ranked = sorted(rows, key=lambda row: _num(row.get("vs_spy")) or -9999, reverse=True)
    leader = ranked[0]
    laggard = ranked[-1]
    leader_name = _text(leader.get("name") or leader.get("etf")) or "A sector"
    laggard_name = _text(laggard.get("name") or laggard.get("etf")) or "another sector"
    leader_vs = _num(leader.get("vs_spy"))
    laggard_vs = _num(laggard.get("vs_spy"))
    spy_bit = f" SPY returned {spy:.2f}% over the same window." if spy is not None else " SPY return is missing."
    lead_bit = (
        f"{leader_name} leads SPY by {leader_vs:.2f} pp"
        if leader_vs is not None
        else f"{leader_name} has a sector return but no SPY comparison"
    )
    lag_bit = (
        f"{laggard_name} trails by {abs(laggard_vs):.2f} pp"
        if laggard_vs is not None and laggard_vs < 0
        else f"{laggard_name} is the weakest measured sector"
    )
    book_bit = f" {holding_count} holdings and {scan_count} scan names are on the desk."
    return f"{lead_bit}; {lag_bit}.{spy_bit}{book_bit}"


def _holding_flags(symbol: str, holdings: set[str], scan: set[str]) -> list[str]:
    flags: list[str] = []
    if symbol in holdings:
        flags.append("holding")
    if symbol in scan:
        flags.append("scan")
    return flags


def build_brief(
    *,
    heatmap: dict[str, Any] | None = None,
    last_scan: dict[str, Any] | None = None,
    portfolio: dict[str, Any] | None = None,
    events: list[dict[str, Any]] | None = None,
    bars_for: dict[str, list[float]] | None = None,
    as_of: str | None = None,
    stale: bool = False,
) -> dict[str, Any]:
    rows = _sector_rows(heatmap)
    scan_names = _scan_tickers(last_scan)
    holdings = _holding_tickers(portfolio)
    winning = [row for row in rows if row.get("winning") is True]
    lagging = [row for row in rows if row.get("winning") is False]
    event_rows = [row for row in (events or []) if isinstance(row, dict)]
    for_you: list[dict[str, Any]] = []
    holding_set = set(holdings)
    scan_set = set(scan_names)
    closes_map = bars_for or {}

    def _returns(symbol: str) -> dict[str, float | None]:
        return returns_from_closes(closes_map.get(symbol) or [])

    for row in event_rows[:16]:
        symbol = _ticker(row.get("ticker"))
        if not symbol:
            continue
        if symbol in holding_set or symbol in scan_set:
            rets = _returns(symbol)
            for_you.append(
                {
                    "ticker": symbol,
                    "kind": "filing",
                    "headline": short_event_summary(row) or "Filing event",
                    "as_of": _text(row.get("event_date")) or None,
                    "source": "filing_intel",
                    "flags": _holding_flags(symbol, holding_set, scan_set),
                    "ret_1s": rets["ret_1s"],
                    "ret_5s": rets["ret_5s"],
                }
            )
    for symbol in holdings[:8]:
        if any(item["ticker"] == symbol for item in for_you):
            continue
        rets = _returns(symbol)
        flags = _holding_flags(symbol, holding_set, scan_set)
        flag_bit = " and ".join(flags) if flags else "holding"
        ret_bit = ""
        if rets["ret_1s"] is not None:
            ret_bit = f" 1-session {rets['ret_1s']:+.2f}%."
        for_you.append(
            {
                "ticker": symbol,
                "kind": "holding",
                "headline": f"On the current book as {flag_bit}.{ret_bit}",
                "as_of": None,
                "source": "portfolio",
                "flags": flags,
                "ret_1s": rets["ret_1s"],
                "ret_5s": rets["ret_5s"],
            }
        )
    for symbol in scan_names[:8]:
        if any(item["ticker"] == symbol for item in for_you):
            continue
        scan_row = next(
            (row for row in _scan_rows(last_scan) if _ticker(row.get("ticker") or row.get("symbol")) == symbol),
            {},
        )
        rets = _returns(symbol)
        family = entry_family(scan_row) or "scan"
        for_you.append(
            {
                "ticker": symbol,
                "kind": "scan",
                "headline": f"On the last scan as {family}.",
                "as_of": None,
                "source": "last_scan",
                "flags": _holding_flags(symbol, holding_set, scan_set),
                "ret_1s": rets["ret_1s"],
                "ret_5s": rets["ret_5s"],
            }
        )
    gaps = [dict(item) for item in SOURCE_GAPS]
    if not rows:
        gaps.append(
            {
                "id": "sectors",
                "label": "Sector leadership",
                "reason": "Sector heatmap rows were not available.",
            }
        )
    heat_as_of = as_of or (_text((heatmap or {}).get("as_of")) if isinstance(heatmap, dict) else None) or None
    return {
        "read_only": True,
        "as_of": heat_as_of,
        "stale": bool(stale),
        "headline": _standout_sentence(heatmap, len(scan_names), len(holdings)),
        "kpis": [
            {
                "id": "spy",
                "label": "SPY 21-session",
                "value": _num((heatmap or {}).get("spy_return")) if isinstance(heatmap, dict) else None,
                "unit": "pct",
                "hint": "Daily closes versus the sector lookback. Not a live tick.",
            },
            {
                "id": "winning_sectors",
                "label": "Sectors ahead of SPY",
                "value": len(winning) if rows else None,
                "unit": "count",
                "hint": f"{len(lagging)} lagging" if rows else "Sector heatmap missing",
            },
            {
                "id": "scan_names",
                "label": "Last scan names",
                "value": len(scan_names) if last_scan else None,
                "unit": "count",
                "hint": "From the persisted last scan. Empty means no scan is stored.",
            },
            {
                "id": "holdings",
                "label": "Holdings",
                "value": len(holdings) if portfolio else None,
                "unit": "count",
                "hint": "From the current portfolio pull. Missing book stays blank.",
            },
        ],
        "standouts": [
            {
                "etf": _text(row.get("etf")),
                "name": _text(row.get("name") or row.get("etf")),
                "return_pct": _num(row.get("return_pct")),
                "vs_spy": _num(row.get("vs_spy")),
                "winning": row.get("winning"),
            }
            for row in sorted(rows, key=lambda item: _num(item.get("vs_spy")) or -9999, reverse=True)[:6]
        ],
        "for_you": for_you[:10],
        "source_gaps": gaps,
        "provenance": {
            "kind": "derived",
            "source": "sector heatmap, last scan, portfolio, filing intel",
            "as_of": heat_as_of,
            "stale": bool(stale),
            "note": "Brief sentences use only measured rows. Missing feeds stay in source_gaps.",
        },
    }


def _holding_sector_map(
    portfolio: dict[str, Any] | None,
    holding_sectors: dict[str, str] | None,
) -> dict[str, str]:
    mapped = {str(key).upper(): _text(value).upper() for key, value in (holding_sectors or {}).items() if _ticker(key)}
    book = portfolio if isinstance(portfolio, dict) else {}
    positions = book.get("positions") or book.get("positions_weighted") or []
    if isinstance(positions, list):
        for row in positions:
            if not isinstance(row, dict):
                continue
            symbol = _ticker(row.get("ticker") or row.get("symbol"))
            etf = _text(row.get("sector_etf")).upper()
            if symbol and etf and symbol not in mapped:
                mapped[symbol] = etf
    return mapped


def _names_for_sector(
    etf: str,
    *,
    last_scan: dict[str, Any] | None,
    bars_for: dict[str, list[float]] | None,
    portfolio: dict[str, Any] | None = None,
    holding_sectors: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    names: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in _scan_rows(last_scan):
        symbol = _ticker(row.get("ticker") or row.get("symbol"))
        sector = _text(row.get("sector_etf") or row.get("portfolio_sector_etf")).upper()
        if not symbol or sector != etf or symbol in seen:
            continue
        seen.add(symbol)
        closes = (bars_for or {}).get(symbol) or []
        rets = returns_from_closes(closes)
        names.append(
            {
                "ticker": symbol,
                "name": _text(row.get("company") or row.get("name")) or None,
                "sector_etf": etf,
                "ret_1s": rets["ret_1s"],
                "ret_5s": rets["ret_5s"],
                "ret_20s": rets["ret_20s"],
                "above_50d": above_sma(closes, 50),
                "source": "last_scan",
            }
        )
    for symbol, sector in _holding_sector_map(portfolio, holding_sectors).items():
        if sector != etf or symbol in seen:
            continue
        seen.add(symbol)
        closes = (bars_for or {}).get(symbol) or []
        rets = returns_from_closes(closes)
        names.append(
            {
                "ticker": symbol,
                "name": None,
                "sector_etf": etf,
                "ret_1s": rets["ret_1s"],
                "ret_5s": rets["ret_5s"],
                "ret_20s": rets["ret_20s"],
                "above_50d": above_sma(closes, 50),
                "source": "portfolio",
            }
        )
    names.sort(key=lambda item: item.get("ret_5s") if item.get("ret_5s") is not None else -9999, reverse=True)
    return names


def build_sector_board(
    *,
    heatmap: dict[str, Any] | None = None,
    last_scan: dict[str, Any] | None = None,
    bars_for: dict[str, list[float]] | None = None,
    selected: str | None = None,
    portfolio: dict[str, Any] | None = None,
    holding_sectors: dict[str, str] | None = None,
    as_of: str | None = None,
    stale: bool = False,
) -> dict[str, Any]:
    rows = _sector_rows(heatmap)
    selected_etf = _text(selected).upper()
    board = []
    for row in sorted(rows, key=lambda item: _num(item.get("vs_spy")) or -9999, reverse=True):
        etf = _text(row.get("etf")).upper()
        names = _names_for_sector(
            etf,
            last_scan=last_scan,
            bars_for=bars_for,
            portfolio=portfolio,
            holding_sectors=holding_sectors,
        )
        leaders = [item["ticker"] for item in names[:3]]
        laggards = [item["ticker"] for item in list(reversed(names))[:3]]
        vs_spy = _num(row.get("vs_spy"))
        if vs_spy is None:
            why = "SPY comparison is missing for this sector."
        elif row.get("winning") is True:
            why = f"Ahead of SPY by {vs_spy:.2f} pp over the sector lookback."
        else:
            why = f"Behind SPY by {abs(vs_spy):.2f} pp over the sector lookback."
        board.append(
            {
                "etf": etf,
                "name": _text(row.get("name") or etf),
                "return_pct": _num(row.get("return_pct")),
                "vs_spy": vs_spy,
                "winning": row.get("winning"),
                "why": why,
                "leaders": leaders,
                "laggards": laggards,
                "name_count": len(names),
            }
        )
    drill = None
    if selected_etf:
        names = _names_for_sector(
            selected_etf,
            last_scan=last_scan,
            bars_for=bars_for,
            portfolio=portfolio,
            holding_sectors=holding_sectors,
        )
        match = next((row for row in board if row["etf"] == selected_etf), None)
        drill = {
            "etf": selected_etf,
            "sector": match,
            "names": names,
            "empty_reason": None if names else "No last-scan or holding names are tagged with this sector ETF.",
        }
    heat_as_of = as_of or (_text((heatmap or {}).get("as_of")) if isinstance(heatmap, dict) else None) or None
    return {
        "read_only": True,
        "as_of": heat_as_of,
        "stale": bool(stale),
        "rows": board,
        "spy_return": _num((heatmap or {}).get("spy_return")) if isinstance(heatmap, dict) else None,
        "spy_available": bool((heatmap or {}).get("spy_available")) if isinstance(heatmap, dict) else False,
        "selected": drill,
        "source_gaps": []
        if board
        else [{"id": "sectors", "label": "Sector board", "reason": "Sector heatmap rows were not available."}],
        "provenance": {
            "kind": "derived",
            "source": "sector heatmap, last scan, and holdings",
            "as_of": heat_as_of,
            "stale": bool(stale),
            "note": "Constituent returns use daily bars when those bars exist. Missing windows stay blank.",
        },
    }


def _screen(
    screen_id: str,
    title: str,
    sentence: str,
    tickers: list[str],
    *,
    source: str,
    available: bool,
    reason: str | None = None,
) -> dict[str, Any]:
    return {
        "id": screen_id,
        "title": title,
        "sentence": sentence,
        "count": len(tickers) if available else None,
        "tickers": tickers if available else [],
        "source": source,
        "available": available,
        "reason": reason,
    }


def _sharadar_quality_names(snapshots: dict[str, dict[str, Any]] | None) -> list[str]:
    names: list[str] = []
    for ticker, snap in (snapshots or {}).items():
        symbol = _ticker(ticker)
        payload = snap if isinstance(snap, dict) else {}
        fundamentals = payload.get("fundamentals") if isinstance(payload.get("fundamentals"), dict) else {}
        roe = _num(fundamentals.get("roe"))
        netmargin = _num(fundamentals.get("netmargin"))
        currentratio = _num(fundamentals.get("currentratio"))
        if not symbol:
            continue
        if roe is None or netmargin is None or currentratio is None:
            continue
        if roe > 0 and netmargin > 0 and currentratio >= 1:
            names.append(symbol)
    return names


def build_screener(
    *,
    last_scan: dict[str, Any] | None = None,
    floor_rows: list[dict[str, Any]] | None = None,
    bars_for: dict[str, list[float]] | None = None,
    sharadar_enabled: bool = False,
    sharadar_snapshots: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    scan_rows = _scan_rows(last_scan)
    scan_available = isinstance(last_scan, dict) and bool(last_scan)
    stage2 = []
    pead = []
    for row in scan_rows:
        symbol = _ticker(row.get("ticker") or row.get("symbol"))
        if not symbol:
            continue
        if is_stage2_row(row) and symbol not in stage2:
            stage2.append(symbol)
        if is_pead_row(row) and symbol not in pead:
            pead.append(symbol)
    diag = (last_scan or {}).get("diagnostics") if isinstance(last_scan, dict) else {}
    if isinstance(diag, dict):
        raw_pead = diag.get("pead_primary_shadow_names")
        if isinstance(raw_pead, list):
            for item in raw_pead:
                symbol = _ticker(item.get("ticker") if isinstance(item, dict) else item)
                if symbol and symbol not in pead:
                    pead.append(symbol)
    floor = [row for row in (floor_rows or []) if isinstance(row, dict)]
    floor_ready = [_ticker(row.get("ticker")) for row in floor if _text(row.get("tier")) == "ready"]
    floor_ready = [symbol for symbol in floor_ready if symbol]
    quiet = []
    leaders = []
    if bars_for:
        for symbol, closes in bars_for.items():
            ret_20 = session_return(closes, 20)
            ret_5 = session_return(closes, 5)
            if ret_20 is not None and ret_5 is not None and ret_20 > 0 and abs(ret_5) < 3:
                quiet.append(symbol)
            if ret_20 is not None and ret_20 >= 10:
                leaders.append(symbol)
    quality = _sharadar_quality_names(sharadar_snapshots)
    quality_available = bool(sharadar_enabled) and sharadar_snapshots is not None
    screens = [
        _screen(
            "stage2_scan",
            "Stage 2 on the last scan",
            "Names the last scan marked Stage 2 or both Stage 2 and PEAD.",
            stage2,
            source="last_scan",
            available=scan_available,
            reason=None if scan_available else "No last scan is stored.",
        ),
        _screen(
            "pead_shadow",
            "PEAD shadow names",
            "Post-earnings names from entry_family or last-scan diagnostics. Shadow only.",
            pead,
            source="last_scan",
            available=scan_available,
            reason=None if scan_available else "No last scan is stored.",
        ),
        _screen(
            "filing_ready",
            "Filing floor ready",
            "Filing-intel floor screen rows in the ready tier.",
            floor_ready,
            source="filing_intel",
            available=floor_rows is not None,
            reason=None if floor_rows is not None else "Filing intel floor screen is not loaded.",
        ),
        _screen(
            "quiet_strength",
            "Quiet strength",
            "Daily bars with a positive 20-session return and a 5-session move inside 3%.",
            quiet,
            source="daily_bars",
            available=bool(bars_for),
            reason=None if bars_for else "No daily bars were available for this screen.",
        ),
        _screen(
            "momentum_leaders",
            "20-session leaders",
            "Daily bars up at least 10% over 20 sessions.",
            leaders,
            source="daily_bars",
            available=bool(bars_for),
            reason=None if bars_for else "No daily bars were available for this screen.",
        ),
        _screen(
            "sharadar_quality",
            "Sharadar quality",
            "Cached Sharadar snapshots with positive ROE, positive net margin, and current ratio at least 1.",
            quality,
            source="sharadar",
            available=quality_available,
            reason=(
                None
                if quality_available
                else (
                    "Sharadar is configured, but no cached snapshots were available for this screen."
                    if sharadar_enabled
                    else "Sharadar is not enabled."
                )
            ),
        ),
    ]
    return {
        "read_only": True,
        "screens": screens,
        "conditions": [
            {"id": "stage2", "label": "Last scan marked Stage 2", "available": scan_available},
            {"id": "pead", "label": "PEAD shadow name", "available": scan_available},
            {"id": "filing_ready", "label": "Filing floor ready", "available": floor_rows is not None},
            {"id": "ret_20_positive", "label": "20-session return above 0", "available": bool(bars_for)},
            {"id": "sharadar_quality", "label": "Sharadar quality from cached snapshots", "available": quality_available},
        ],
        "source_gaps": [item for item in SOURCE_GAPS if item["id"] in {"consensus", "global_equities"}],
    }


def _history_table(history: list[dict[str, Any]] | None) -> dict[str, Any]:
    rows = [row for row in (history or []) if isinstance(row, dict)]
    present_fields = []
    for key, label in FINANCIAL_FIELDS:
        if any(_num(row.get(key)) is not None or _text(row.get(key)) for row in rows):
            present_fields.append({"id": key, "label": label})
    table_rows = []
    for row in rows[:8]:
        item = {
            "period": _text(row.get("calendardate") or row.get("reportperiod") or row.get("date") or row.get("datekey"))
            or None
        }
        for field in present_fields:
            item[field["id"]] = _num(row.get(field["id"]))
        table_rows.append(item)
    return {"fields": present_fields, "rows": table_rows}


def _valuation_from_snapshot(snapshot: dict[str, Any] | None) -> dict[str, Any]:
    payload = snapshot if isinstance(snapshot, dict) else {}
    daily = payload.get("daily") if isinstance(payload.get("daily"), dict) else {}
    fundamentals = payload.get("fundamentals") if isinstance(payload.get("fundamentals"), dict) else {}
    fcf = _num(fundamentals.get("fcf"))
    marketcap = _num(daily.get("marketcap"))
    fcf_yield = None
    if fcf is not None and marketcap not in (None, 0):
        fcf_yield = round(fcf / marketcap, 4)
    values = {
        "pe": _num(daily.get("pe")),
        "ps": _num(daily.get("ps")),
        "evebitda": _num(daily.get("evebitda")),
        "pb": _num(daily.get("pb")),
        "fcf_yield": fcf_yield,
        "grossmargin": _num(fundamentals.get("grossmargin")),
        "netmargin": _num(fundamentals.get("netmargin")),
        "roe": _num(fundamentals.get("roe")),
        "as_of": _text(daily.get("date") or payload.get("as_of")) or None,
    }
    return values


def _sector_comparison(
    company_values: dict[str, Any],
    peer_snapshots: dict[str, dict[str, Any]] | None,
) -> dict[str, Any]:
    peers = {key: value for key, value in (peer_snapshots or {}).items() if isinstance(value, dict)}
    if len(peers) < 3:
        return {
            "available": False,
            "peer_count": len(peers),
            "reason": "Sector median needs at least 3 cached Sharadar peer snapshots.",
            "company": company_values,
            "median": None,
        }
    medians: dict[str, float | None] = {}
    for key, _label in VALUATION_FIELDS:
        series = []
        for snap in peers.values():
            value = _valuation_from_snapshot(snap).get(key)
            number = _num(value)
            if number is not None:
                series.append(number)
        medians[key] = median_or_none(series) if len(series) >= 3 else None
    return {
        "available": True,
        "peer_count": len(peers),
        "reason": None,
        "company": company_values,
        "median": medians,
    }


def _pricing_column(pricing: dict[str, Any] | None) -> dict[str, Any]:
    payload = pricing if isinstance(pricing, dict) else {}
    dcf = payload.get("dcf") if isinstance(payload.get("dcf"), dict) else {}
    return {
        "present": bool(payload) and payload.get("status") not in {None, "not_ingested"},
        "status": payload.get("status"),
        "intrinsic_value": _num(dcf.get("intrinsic_value") or dcf.get("value") or payload.get("intrinsic_value")),
        "as_of": _text(payload.get("as_of") or (payload.get("provenance") or {}).get("as_of")) or None,
        "source": "sec.companyfacts",
        "note": "Companyfacts DCF stays in its own column. It is not blended into Sharadar multiples.",
    }


def build_company(
    *,
    ticker: str,
    last_scan: dict[str, Any] | None = None,
    filing: dict[str, Any] | None = None,
    closes: list[float] | None = None,
    related: list[str] | None = None,
    sharadar: dict[str, Any] | None = None,
    pricing: dict[str, Any] | None = None,
    peer_snapshots: dict[str, dict[str, Any]] | None = None,
    chart_available: bool = False,
) -> dict[str, Any]:
    symbol = _ticker(ticker)
    scan_row = next(
        (
            row
            for row in _scan_rows(last_scan)
            if _ticker(row.get("ticker") or row.get("symbol")) == symbol
        ),
        None,
    )
    rets = returns_from_closes(closes or [])
    filing_payload = filing if isinstance(filing, dict) else {}
    events = filing_payload.get("events") if isinstance(filing_payload.get("events"), list) else []
    snap = sharadar if isinstance(sharadar, dict) else {}
    profile = snap.get("profile") if isinstance(snap.get("profile"), dict) else {}
    sharadar_ok = bool(snap) and (snap.get("ok") is True or bool(profile) or bool(snap.get("daily")) or bool(snap.get("fundamentals_history")))
    found = bool(symbol) and (
        scan_row is not None or bool(filing_payload) or bool(closes) or sharadar_ok or bool(chart_available)
    )
    valuation = _valuation_from_snapshot(snap) if sharadar_ok else {}
    comparison = _sector_comparison(valuation, peer_snapshots) if sharadar_ok else {
        "available": False,
        "peer_count": 0,
        "reason": "Sharadar snapshot is not loaded for this ticker.",
        "company": {},
        "median": None,
    }
    gaps: list[dict[str, Any]] = []
    if not closes:
        gaps.append({"id": "bars", "label": "Price bars", "reason": f"No daily bars for {symbol or 'this ticker'}."})
    if not sharadar_ok:
        gaps.append(
            {
                "id": "sharadar",
                "label": "Sharadar snapshot",
                "reason": "Sharadar profile, multiples, or ART history were not available.",
            }
        )
    if comparison.get("available") is False:
        gaps.append(
            {
                "id": "sector_median",
                "label": "Sector median",
                "reason": comparison.get("reason") or "Sector median is unavailable.",
            }
        )
    gaps.append(next(item for item in SOURCE_GAPS if item["id"] == "nlp_kpis"))
    stage2 = None if scan_row is None else is_stage2_row(scan_row)
    return {
        "read_only": True,
        "ticker": symbol,
        "found": found,
        "identity": {
            "name": _text(profile.get("name") or profile.get("company")) or None,
            "sector": _text(profile.get("sector")) or None,
            "industry": _text(profile.get("industry") or profile.get("famaindustry")) or None,
            "exchange": _text(profile.get("exchange")) or None,
        },
        "scan": {
            "present": scan_row is not None,
            "stage2": stage2,
            "entry_family": None if scan_row is None else entry_family(scan_row) or None,
            "sector_etf": None if scan_row is None else _text(scan_row.get("sector_etf")) or None,
            "data_quality": None if scan_row is None else scan_row.get("data_quality") or scan_row.get("_data_quality"),
            "signal_score": None if scan_row is None else _num(scan_row.get("signal_score")),
        },
        "returns": rets,
        "last_close": (closes or [None])[-1] if closes else None,
        "chart": {"available": bool(chart_available or closes), "path": f"/api/chart/{symbol}" if symbol else None},
        "financials": _history_table(snap.get("fundamentals_history") if isinstance(snap.get("fundamentals_history"), list) else []),
        "valuation": valuation,
        "sector_comparison": comparison,
        "pricing": _pricing_column(pricing),
        "sharadar": {
            "present": sharadar_ok,
            "status": snap.get("status"),
            "data_quality": snap.get("data_quality"),
            "as_of": snap.get("as_of"),
            "from_cache": snap.get("from_cache"),
        },
        "filing": {
            "present": bool(filing_payload),
            "next_earnings_date": filing_payload.get("next_earnings_date"),
            "next_earnings_estimated": filing_payload.get("next_earnings_estimated"),
            "events": [filing_record(row) for row in events[:12] if isinstance(row, dict)],
        },
        "related": [item for item in (related or []) if _ticker(item)],
        "links": {
            "quick_check": "/?screen=research&section=quickcheck",
            "filings": "/?screen=research&section=filings",
            "sharadar": "/?screen=research&section=sharadar",
            "pricing": "/?screen=research&section=pricing",
            "notes": "/?screen=research&section=research-notes",
        },
        "source_gaps": gaps,
        "provenance": {
            "kind": "derived",
            "source": "Sharadar, daily bars, filing intel, last scan, companyfacts",
            "note": "Missing fields stay blank. Companyfacts DCF is a separate column.",
        },
    }


def _reaction_after(closes_by_date: list[tuple[str, float]], event_date: str, sessions: int) -> float | None:
    dates = [item[0] for item in closes_by_date]
    if event_date not in dates:
        later = [idx for idx, day in enumerate(dates) if day >= event_date]
        if not later:
            return None
        start_idx = later[0]
    else:
        start_idx = dates.index(event_date)
    end_idx = start_idx + sessions
    if end_idx >= len(closes_by_date):
        return None
    start = closes_by_date[start_idx][1]
    end = closes_by_date[end_idx][1]
    if start == 0:
        return None
    return round(((end / start) - 1.0) * 100.0, 2)


def dated_closes(bars: Any) -> list[tuple[str, float]]:
    if bars is None or getattr(bars, "empty", False):
        return []
    out: list[tuple[str, float]] = []
    try:
        for idx, value in bars["close"].items():
            number = _num(value)
            if number is None:
                continue
            day = str(getattr(idx, "date", lambda: idx)())[:10]
            out.append((day, number))
    except Exception:
        return []
    return out


def build_earnings(
    *,
    floor_rows: list[dict[str, Any]] | None = None,
    bars_by_ticker: dict[str, Any] | None = None,
    pead_by_ticker: dict[str, dict[str, Any]] | None = None,
    pead_rows_by_ticker: dict[str, list[dict[str, Any]]] | None = None,
    today: str | None = None,
) -> dict[str, Any]:
    rows = []
    upcoming = []
    cutoff = today or _today()
    for item in floor_rows or []:
        if not isinstance(item, dict):
            continue
        symbol = _ticker(item.get("ticker"))
        if not symbol:
            continue
        cached_rows = None
        if isinstance(pead_rows_by_ticker, dict):
            cached_rows = pead_rows_by_ticker.get(symbol)
        pead = (pead_by_ticker or {}).get(symbol) if isinstance(pead_by_ticker, dict) else None
        pead = pead if isinstance(pead, dict) else {}
        reported_row = pick_reported_pead(cached_rows, today=cutoff) if cached_rows else None
        if reported_row is None and pead and _num(pead.get("actual_eps")) is not None:
            day = _text(pead.get("date"))[:10]
            if day and day <= cutoff:
                reported_row = pead
        upcoming_row = pick_upcoming_pead(cached_rows, today=cutoff) if cached_rows else None
        earn_date = _text((reported_row or {}).get("date"))[:10] or _text(item.get("next_earnings_date"))
        estimated = False if reported_row else item.get("next_earnings_estimated")
        if not reported_row and _text(item.get("next_earnings_date"))[:10] > cutoff:
            estimated = True if item.get("next_earnings_estimated") is None else item.get("next_earnings_estimated")
        bars = (bars_by_ticker or {}).get(symbol)
        dated = dated_closes(bars) if bars is not None else []
        reaction = _reaction_after(dated, earn_date, 1) if earn_date and dated and reported_row else None
        source_pead = reported_row or pead
        estimate = _num(source_pead.get("estimate_eps"))
        actual = _num((reported_row or {}).get("actual_eps"))
        rows.append(
            {
                "ticker": symbol,
                "earnings_date": earn_date or None,
                "estimated": estimated,
                "reported": bool(reported_row),
                "tier": item.get("tier"),
                "reaction_1s": reaction,
                "estimate": estimate,
                "actual": actual,
                "estimate_gap": None
                if estimate is not None and actual is not None
                else {
                    "id": "consensus",
                    "reason": "Estimate versus actual is shown only when the PEAD provider stored both.",
                },
            }
        )
        upcoming_date = _text((upcoming_row or {}).get("date"))[:10] or (
            _text(item.get("next_earnings_date"))[:10]
            if _text(item.get("next_earnings_date"))[:10] > cutoff
            else ""
        )
        if upcoming_date:
            upcoming.append(
                {
                    "ticker": symbol,
                    "earnings_date": upcoming_date,
                    "estimated": True,
                    "source": "pead_cache" if upcoming_row else "filing_intel",
                }
            )
    rows.sort(
        key=lambda row: (
            0 if row.get("reported") else 1,
            row.get("earnings_date") or "9999-99-99",
        ),
        reverse=False,
    )
    reported_rows = [row for row in rows if row.get("reported")]
    pending_rows = [row for row in rows if not row.get("reported")]
    reported_rows.sort(key=lambda row: row.get("earnings_date") or "", reverse=True)
    pending_rows.sort(key=lambda row: row.get("earnings_date") or "9999-99-99")
    rows = reported_rows + pending_rows
    upcoming.sort(key=lambda row: row.get("earnings_date") or "9999-99-99")
    measured = [row for row in rows if row.get("reaction_1s") is not None]
    beat_price = [row for row in measured if (row.get("reaction_1s") or 0) > 0]
    return {
        "read_only": True,
        "headline": (
            f"{len(beat_price)} of {len(measured)} names with bars rose on the first session after the stored earnings date."
            if measured
            else "Reported earnings dates are listed when PEAD cache has an actual. First-session reactions stay blank without bars."
        ),
        "rows": rows,
        "upcoming": upcoming,
        "kpis": [
            {"id": "dated", "label": "Names with a stored date", "value": sum(1 for row in rows if row.get("earnings_date"))},
            {"id": "reported", "label": "Reported prints", "value": sum(1 for row in rows if row.get("reported"))},
            {"id": "reacted", "label": "First-session reactions", "value": len(measured) if measured else None},
        ],
        "source_gaps": [item for item in SOURCE_GAPS if item["id"] == "consensus"],
    }


def build_financing(*, events: list[dict[str, Any]] | None = None, bars_by_ticker: dict[str, Any] | None = None) -> dict[str, Any]:
    rows = []
    for item in events or []:
        if not isinstance(item, dict):
            continue
        change = _text(item.get("change_type"))
        if change not in {"dilution_or_offering", "offering", "atm", "shelf"} and "offer" not in change and "dilution" not in change:
            continue
        symbol = _ticker(item.get("ticker"))
        event_date = _text(item.get("event_date"))
        bars = (bars_by_ticker or {}).get(symbol)
        dated = dated_closes(bars) if bars is not None else []
        rows.append(
            {
                "ticker": symbol,
                "event_date": event_date or None,
                "change_type": change or None,
                "summary": short_event_summary(item),
                "source": _text(item.get("source")) or "filing_intel",
                "accession": _text(item.get("accession")) or None,
                "excerpt": filing_excerpt(item),
                "sec_url": filing_sec_url(item),
                "amount_usd": _num(item.get("amount_usd")),
                "offer_price": None,
                "discount": None,
                "reaction_5s": _reaction_after(dated, event_date, 5) if event_date and dated else None,
            }
        )
    return {
        "read_only": True,
        "headline": (
            f"{len(rows)} offering, ATM, or dilution events are stored in filing intel."
            if rows
            else "No offering, ATM, or dilution events are stored yet."
        ),
        "rows": rows,
        "source_gaps": [item for item in SOURCE_GAPS if item["id"] == "financing_terms"],
    }


def build_following(
    *,
    watchlist: dict[str, Any] | None = None,
    portfolio: dict[str, Any] | None = None,
    last_scan: dict[str, Any] | None = None,
    bars_for: dict[str, list[float]] | None = None,
) -> dict[str, Any]:
    rows: dict[str, dict[str, Any]] = {}
    watch = watchlist if isinstance(watchlist, dict) else {}
    for role in ("bench", "watch"):
        for item in watch.get(role) or []:
            symbol = _ticker(item.get("ticker") if isinstance(item, dict) else item)
            if not symbol:
                continue
            rows[symbol] = {
                "ticker": symbol,
                "roles": [role],
                "note": _text(item.get("note")) if isinstance(item, dict) else None,
            }
    for symbol in _holding_tickers(portfolio):
        current = rows.setdefault(symbol, {"ticker": symbol, "roles": [], "note": None})
        if "holding" not in current["roles"]:
            current["roles"].append("holding")
    for symbol in _scan_tickers(last_scan):
        current = rows.setdefault(symbol, {"ticker": symbol, "roles": [], "note": None})
        if "scan" not in current["roles"]:
            current["roles"].append("scan")
    ordered = []
    for item in sorted(rows.values(), key=lambda row: row["ticker"]):
        closes = (bars_for or {}).get(item["ticker"]) or []
        rets = returns_from_closes(closes)
        ordered.append(
            {
                **item,
                "last_close": closes[-1] if closes else None,
                "ret_1s": rets["ret_1s"],
            }
        )
    return {"read_only": True, "rows": ordered, "count": len(ordered)}


def build_market_map(
    *,
    heatmap: dict[str, Any] | None = None,
    last_scan: dict[str, Any] | None = None,
    theme_stage2: dict[str, Any] | None = None,
    as_of: str | None = None,
    stale: bool = False,
) -> dict[str, Any]:
    rows = _sector_rows(heatmap)
    scan_rows = _scan_rows(last_scan)
    stage2_by_sector: dict[str, list[str]] = {}
    for row in scan_rows:
        if not is_stage2_row(row):
            continue
        symbol = _ticker(row.get("ticker") or row.get("symbol"))
        etf = _text(row.get("sector_etf") or row.get("portfolio_sector_etf")).upper()
        if symbol and etf:
            stage2_by_sector.setdefault(etf, [])
            if symbol not in stage2_by_sector[etf]:
                stage2_by_sector[etf].append(symbol)
    theme_rows = []
    theme_payload = theme_stage2 if isinstance(theme_stage2, dict) else {}
    raw_themes = theme_payload.get("themes") or theme_payload.get("rows") or theme_payload.get("baskets")
    if isinstance(raw_themes, list):
        for item in raw_themes:
            if not isinstance(item, dict):
                continue
            symbols = item.get("symbols") if isinstance(item.get("symbols"), list) else []
            leaders_raw = item.get("leaders") or item.get("names") or symbols
            theme_rows.append(
                {
                    "id": _text(item.get("id") or item.get("theme") or item.get("name")) or None,
                    "name": _text(item.get("name") or item.get("theme") or item.get("id")) or None,
                    "stage2": item.get("stage2"),
                    "status": _text(item.get("status")) or None,
                    "stage2_count": item.get("stage2_count")
                    if item.get("stage2_count") is not None
                    else (len(symbols) if item.get("stage2") is True else item.get("count")),
                    "leaders": [
                        _ticker(name.get("ticker") if isinstance(name, dict) else name)
                        for name in leaders_raw
                        if _ticker(name.get("ticker") if isinstance(name, dict) else name)
                    ][:6],
                }
            )
    ranked = []
    for row in sorted(rows, key=lambda item: _num(item.get("vs_spy")) or -9999, reverse=True):
        etf = _text(row.get("etf")).upper()
        ranked.append(
            {
                "etf": etf,
                "name": _text(row.get("name") or etf),
                "return_pct": _num(row.get("return_pct")),
                "vs_spy": _num(row.get("vs_spy")),
                "winning": row.get("winning"),
                "stage2_names": stage2_by_sector.get(etf, []),
                "stage2_count": len(stage2_by_sector.get(etf, [])),
            }
        )
    heat_as_of = as_of or (_text((heatmap or {}).get("as_of")) if isinstance(heatmap, dict) else None) or None
    gaps = [item for item in SOURCE_GAPS if item["id"] == "synthetic_map"]
    if not ranked:
        gaps.append({"id": "sectors", "label": "Market map", "reason": "Sector heatmap rows were not available."})
    return {
        "read_only": True,
        "as_of": heat_as_of,
        "stale": bool(stale),
        "headline": (
            f"{ranked[0]['name']} leads the measured map versus SPY."
            if ranked
            else "No measured sector heatmap is loaded. The map stays empty."
        ),
        "rows": ranked,
        "themes": theme_rows,
        "source_gaps": gaps,
        "provenance": {
            "kind": "derived",
            "source": "sector heatmap, last scan Stage 2, theme Stage 2",
            "as_of": heat_as_of,
            "stale": bool(stale),
            "note": "Ranks use measured vs-SPY. Missing heatmap rows stay empty.",
        },
    }


def desk_root(skill_dir: Path) -> Path:
    path = Path(skill_dir) / ".runtime" / "research_desk"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _notes_path(skill_dir: Path) -> Path:
    return desk_root(skill_dir) / "notes.json"


def load_notes(skill_dir: Path) -> list[dict[str, Any]]:
    path = _notes_path(skill_dir)
    if not path.is_file():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    rows = payload.get("notes") if isinstance(payload, dict) else payload
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def save_note(skill_dir: Path, note: dict[str, Any]) -> dict[str, Any]:
    column = _text(note.get("column")).lower()
    if column not in NOTE_COLUMNS:
        raise ValueError("column must be published, observation, or inside")
    body = _text(note.get("body"))
    if len(body) < 3:
        raise ValueError("note body is too short")
    rows = load_notes(skill_dir)
    stored = {
        "id": _text(note.get("id")) or f"note-{len(rows) + 1}-{int(datetime.now(timezone.utc).timestamp())}",
        "column": column,
        "ticker": _ticker(note.get("ticker")) or None,
        "sector": _text(note.get("sector")) or None,
        "body": body[:4000],
        "source": _text(note.get("source")) or "operator",
        "created_at": _now(),
    }
    rows.append(stored)
    _notes_path(skill_dir).write_text(json.dumps({"notes": rows}, indent=2), encoding="utf-8")
    return stored


def notes_view(skill_dir: Path, journal_notes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    stored = load_notes(skill_dir)
    seeded = []
    for item in journal_notes or []:
        if not isinstance(item, dict):
            continue
        body = _text(item.get("body") or item.get("note") or item.get("thesis"))
        if not body:
            continue
        seeded.append(
            {
                "id": f"journal-{_text(item.get('id') or item.get('symbol') or len(seeded))}",
                "column": "inside",
                "ticker": _ticker(item.get("symbol") or item.get("ticker")) or None,
                "sector": None,
                "body": body[:4000],
                "source": "book_journal",
                "created_at": _text(item.get("note_date") or item.get("created_at")) or None,
            }
        )
    columns = {key: [] for key in NOTE_COLUMNS}
    for row in seeded + stored:
        column = row.get("column") if row.get("column") in NOTE_COLUMNS else "inside"
        columns[column].append(row)
    return {
        "read_only": False,
        "columns": columns,
        "source_gaps": [item for item in SOURCE_GAPS if item["id"] == "consensus"],
    }


def library_dir(skill_dir: Path) -> Path:
    path = desk_root(skill_dir) / "library"
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_library(skill_dir: Path, query: str = "") -> dict[str, Any]:
    needle = query.strip().lower()
    rows = []
    for path in sorted(library_dir(skill_dir).iterdir()):
        if not path.is_file() or path.suffix.lower() not in LIBRARY_SUFFIXES:
            continue
        preview = ""
        if path.suffix.lower() in {".txt", ".md", ".csv"}:
            try:
                preview = path.read_text(encoding="utf-8", errors="replace")[:400]
            except OSError:
                preview = ""
        hay = f"{path.name} {preview}".lower()
        if needle and needle not in hay:
            continue
        rows.append(
            {
                "name": path.name,
                "bytes": path.stat().st_size,
                "suffix": path.suffix.lower(),
                "preview": preview,
            }
        )
    return {
        "read_only": False,
        "rows": rows,
        "count": len(rows),
        "source_gaps": [item for item in SOURCE_GAPS if item["id"] == "shared_vault"],
    }


def save_library_file(skill_dir: Path, filename: str, data: bytes) -> dict[str, Any]:
    name = Path(filename or "").name
    suffix = Path(name).suffix.lower()
    if suffix not in LIBRARY_SUFFIXES:
        raise ValueError("library accepts PDF, text, Markdown, or CSV")
    if not data:
        raise ValueError("empty upload")
    if len(data) > MAX_LIBRARY_BYTES:
        raise ValueError("file exceeds 10 MB")
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._") or f"upload{suffix}"
    path = library_dir(skill_dir) / safe
    path.write_bytes(data)
    return {"name": path.name, "bytes": path.stat().st_size, "suffix": suffix}


EDGE_DOSSIER_REL = Path("research") / "out" / "edge_discovery_dossier.json"
EDGE_HOLDOUT_NOTE = (
    "2020-2026 is examined evidence. It is not a holdout. "
    "Promotion stays false until a signed ledger says otherwise."
)


def edge_dossier_path(skill_dir: Path) -> Path:
    return Path(skill_dir) / EDGE_DOSSIER_REL


def _edge_missing_payload(*, status: str, reason: str) -> dict[str, Any]:
    return {
        "read_only": True,
        "status": status,
        "verdict": None,
        "strongest_candidate": None,
        "candidate_evidence": None,
        "blockers": [],
        "invalidation": [],
        "book_diagnosis": None,
        "survivors_development": [],
        "survivors_examined_positive": [],
        "promotion": False,
        "plugin_live": None,
        "study_id": None,
        "generated_at": None,
        "inspectable": False,
        "floors": None,
        "holdout_note": EDGE_HOLDOUT_NOTE,
        "universe_classification": None,
        "experiment_ledger": None,
        "limitations": [],
        "headline": reason,
        "source_gaps": [
            {
                "id": "edge_dossier",
                "label": "Edge discovery dossier",
                "reason": reason,
            }
        ],
        "provenance": {
            "kind": "stored",
            "source": str(EDGE_DOSSIER_REL).replace("\\", "/"),
            "note": "The desk reads the stored dossier. It does not rerun the study or invent a winner.",
        },
    }


def _edge_blockers(raw: Any) -> list[dict[str, Any]]:
    if isinstance(raw, dict):
        rows = []
        for key, reason in raw.items():
            label = _text(key)
            if not label:
                continue
            rows.append({"id": label, "reason": _text(reason) or None})
        return rows
    if isinstance(raw, list):
        rows = []
        for item in raw:
            if isinstance(item, dict):
                label = _text(item.get("id") or item.get("label"))
                if not label:
                    continue
                rows.append({"id": label, "reason": _text(item.get("reason")) or None})
            else:
                label = _text(item)
                if label:
                    rows.append({"id": label, "reason": None})
        return rows
    return []


def _edge_invalidation(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    return [_text(item) for item in raw if _text(item)]


def _edge_book_highlights(diagnosis: Any) -> dict[str, Any] | None:
    if not isinstance(diagnosis, dict) or not diagnosis:
        return None
    summary = diagnosis.get("all") if isinstance(diagnosis.get("all"), dict) else {}
    n_trades = diagnosis.get("n_trades")
    if n_trades is None:
        n_trades = summary.get("n")
    highlights = {
        "n_trades": _num(n_trades) if n_trades is not None else None,
        "pf": _num(summary.get("pf")),
        "expectancy": _num(summary.get("expectancy")),
        "win_rate": _num(summary.get("win_rate")),
        "note": _text(diagnosis.get("note")) or None,
    }
    if all(value is None for value in highlights.values()):
        return None
    return highlights


def _edge_candidate_evidence(payload: dict[str, Any], candidate: str | None) -> dict[str, Any] | None:
    if not candidate:
        return None
    examined = payload.get("examined_not_holdout")
    development = payload.get("development")
    stored = None
    window = None
    if isinstance(examined, dict):
        hyps = examined.get("hypotheses") if isinstance(examined.get("hypotheses"), dict) else {}
        if isinstance(hyps.get(candidate), dict):
            stored = hyps.get(candidate)
            window = "examined_not_holdout"
    if stored is None and isinstance(development, dict):
        hyps = development.get("hypotheses") if isinstance(development.get("hypotheses"), dict) else {}
        if isinstance(hyps.get(candidate), dict):
            stored = hyps.get(candidate)
            window = "development"
        elif isinstance(development.get(candidate), dict):
            stored = development.get(candidate)
            window = "development"
    if not isinstance(stored, dict):
        return {"hypothesis": candidate, "window": None, "n": None, "mean_excess_spy": None}
    return {
        "hypothesis": candidate,
        "window": window,
        "n": _num(stored.get("n")),
        "mean_excess_spy": _num(stored.get("mean_excess_spy")),
        "mean_net": _num(stored.get("mean_net")),
        "week_block_ci95_lo": _num(
            stored.get("week_block_ci95_lo")
            if stored.get("week_block_ci95_lo") is not None
            else ((stored.get("ci95") or {}).get("lo") if isinstance(stored.get("ci95"), dict) else None)
        ),
    }


def load_edge_dossier(skill_dir: Path) -> dict[str, Any]:
    """Read the stored edge-discovery dossier. Missing files stay missing."""
    path = edge_dossier_path(skill_dir)
    if not path.is_file():
        return _edge_missing_payload(
            status="missing",
            reason="The edge-discovery dossier is not stored yet. No candidate or profit factor is shown.",
        )
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("edge dossier unreadable: %s", exc)
        return _edge_missing_payload(
            status="unreadable",
            reason="The stored edge-discovery dossier could not be read. No candidate or profit factor is shown.",
        )
    if not isinstance(raw, dict):
        return _edge_missing_payload(
            status="unreadable",
            reason="The stored edge-discovery dossier is not an object. No candidate or profit factor is shown.",
        )
    verdict = _text(raw.get("verdict")) or None
    strongest = _text(raw.get("strongest_candidate")) or None
    if verdict == "no_survivor":
        strongest = None
    survivors_dev = raw.get("survivors_development")
    survivors_exam = raw.get("survivors_examined_positive")
    floors = raw.get("floors") if isinstance(raw.get("floors"), dict) else None
    headline = "Edge discovery dossier"
    if verdict in {"no_survivor", "no_credible_alpha"}:
        headline = "No surviving candidate is stored in the dossier."
        strongest = None
    elif strongest:
        headline = f"Strongest stored candidate: {strongest}."
    elif verdict:
        headline = f"Stored verdict: {verdict}."
    universe = raw.get("universe") if isinstance(raw.get("universe"), dict) else {}
    ledger = raw.get("experiment_ledger") if isinstance(raw.get("experiment_ledger"), dict) else None
    limitations = []
    if isinstance(universe.get("limitations"), list):
        limitations.extend(_text(item) for item in universe.get("limitations") if _text(item))
    return {
        "read_only": True,
        "status": "loaded",
        "verdict": verdict,
        "strongest_candidate": strongest,
        "candidate_evidence": _edge_candidate_evidence(raw, strongest),
        "blockers": _edge_blockers(raw.get("blocked")),
        "invalidation": _edge_invalidation(raw.get("invalidation")),
        "book_diagnosis": _edge_book_highlights(raw.get("book_diagnosis")),
        "survivors_development": [item for item in survivors_dev if _text(item)]
        if isinstance(survivors_dev, list)
        else [],
        "survivors_examined_positive": [item for item in survivors_exam if _text(item)]
        if isinstance(survivors_exam, list)
        else [],
        "promotion": bool(raw.get("promotion")) if raw.get("promotion") is not None else False,
        "plugin_live": _text(raw.get("plugin_live")) or None,
        "study_id": _text(raw.get("study_id")) or None,
        "generated_at": _text(raw.get("generated_at")) or None,
        "inspectable": raw.get("inspectable") is True,
        "floors": {
            "pf_mean": _num(floors.get("pf_mean")),
            "worst_era_pf": _num(floors.get("worst_era_pf")),
        }
        if floors
        else None,
        "holdout_note": EDGE_HOLDOUT_NOTE,
        "universe_classification": _text(universe.get("classification")) or None,
        "experiment_ledger": ledger,
        "limitations": limitations,
        "headline": headline,
        "source_gaps": [],
        "provenance": {
            "kind": "stored",
            "source": str(EDGE_DOSSIER_REL).replace("\\", "/"),
            "as_of": _text(raw.get("generated_at")) or None,
            "note": "The desk reads the stored dossier. It does not rerun the study or invent a winner.",
        },
    }
