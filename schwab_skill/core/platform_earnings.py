"""Earnings calendar from SEC 8-K Item 2.02 history.

Confirmed dates are New York acceptance days of Item 2.02 filings already
knowable by ``as_of``. The next date is estimated from that history and labeled
``est.`` until a later Item 2.02 confirms it. Covered CIO names reuse the
existing research-desk calendar when those local sources are present.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from core.filing_intel.earnings import earnings_filings, estimate_next_earnings
from core.filing_intel.ingest import _rows_from_block
from core.platform_data import (
    SEC_USER_AGENT,
    STATUS_OK,
    allow_fetch,
    cache_path,
    http_get,
    no_data,
    parse_as_of,
    read_json,
    stamp,
    utc_now_iso,
    write_json,
)
from core.point_in_time import knowable_day

LOG = logging.getLogger(__name__)

STREAM = "earnings"
SOURCE = "SEC EDGAR 8-K Item 2.02"
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"


def _edgar_json(url: str) -> dict[str, Any]:
    from core.filing_intel.edgar_client import EdgarClient

    client = EdgarClient(SEC_USER_AGENT, rps=6.0)
    return client.get_json(url)


def _tickers_path(skill_dir: Path | None) -> Path:
    return cache_path("earnings", "company_tickers.json", skill_dir=skill_dir)


def _submissions_path(cik: str, skill_dir: Path | None) -> Path:
    return cache_path("earnings", "submissions", f"CIK{cik}.json", skill_dir=skill_dir)


def _filing_intel_submissions(cik: str, skill_dir: Path | None) -> dict[str, Any] | None:
    root = Path(skill_dir) if skill_dir else Path(__file__).resolve().parents[1]
    path = root / ".filing_intel" / "submissions" / f"CIK{cik}.json"
    payload = read_json(path)
    return payload if isinstance(payload, dict) else None


def _submission_dirs(skill_dir: Path | None) -> list[Path]:
    root = Path(skill_dir) if skill_dir else Path(__file__).resolve().parents[1]
    return [
        cache_path("earnings", "submissions", skill_dir=skill_dir),
        root / ".filing_intel" / "submissions",
    ]


def _cik_from_cached_files(ticker: str, skill_dir: Path | None) -> str | None:
    wanted = str(ticker or "").strip().upper()
    if not wanted:
        return None
    for folder in _submission_dirs(skill_dir):
        if not folder.is_dir():
            continue
        for path in folder.glob("CIK*.meta.json"):
            payload = read_json(path)
            if isinstance(payload, dict) and str(payload.get("ticker") or "").strip().upper() == wanted:
                cik = str(payload.get("cik") or "").strip()
                if cik:
                    return cik.zfill(10)
        for path in folder.glob("CIK*.json"):
            if path.name.endswith(".meta.json"):
                continue
            payload = read_json(path)
            if not isinstance(payload, dict):
                continue
            names = payload.get("tickers") or []
            if isinstance(names, list) and wanted in {str(item).strip().upper() for item in names}:
                cik = str(payload.get("cik") or path.stem.replace("CIK", "", 1)).strip()
                if cik:
                    return cik.zfill(10)
    return None


def cached_submission_tickers(skill_dir: Path | None = None) -> list[str]:
    found: set[str] = set()
    for folder in _submission_dirs(skill_dir):
        if not folder.is_dir():
            continue
        for path in folder.glob("CIK*.meta.json"):
            payload = read_json(path)
            ticker = str((payload or {}).get("ticker") or "").strip().upper() if isinstance(payload, dict) else ""
            if ticker:
                found.add(ticker)
        for path in folder.glob("CIK*.json"):
            if path.name.endswith(".meta.json"):
                continue
            payload = read_json(path)
            if not isinstance(payload, dict):
                continue
            for item in payload.get("tickers") or []:
                ticker = str(item).strip().upper()
                if ticker:
                    found.add(ticker)
    return sorted(found)


def load_company_tickers(
    *,
    skill_dir: Path | None = None,
    fixture_dir: Path | None = None,
    fetch: bool = False,
) -> dict[str, str]:
    if fixture_dir is not None:
        payload = read_json(Path(fixture_dir) / "company_tickers.json")
    else:
        payload = read_json(_tickers_path(skill_dir))
        if payload is None and fetch and allow_fetch(skill_dir):
            try:
                raw = http_get(TICKERS_URL, user_agent=SEC_USER_AGENT)
                payload = json.loads(raw.decode("utf-8"))
                if isinstance(payload, dict):
                    write_json(_tickers_path(skill_dir), payload)
            except Exception as exc:
                LOG.warning("SEC company tickers fetch failed: %s", exc)
                payload = None
    mapping: dict[str, str] = {}
    if isinstance(payload, dict):
        for item in payload.values():
            if not isinstance(item, dict):
                continue
            ticker = str(item.get("ticker") or "").strip().upper()
            cik = str(item.get("cik_str") or item.get("cik") or "").strip()
            if ticker and cik:
                mapping[ticker] = cik.zfill(10)
    return mapping


def load_submissions(
    ticker: str,
    *,
    skill_dir: Path | None = None,
    fixture_dir: Path | None = None,
    fetch: bool = False,
) -> tuple[dict[str, Any] | None, str | None]:
    if fixture_dir is not None:
        payload = read_json(Path(fixture_dir) / f"{ticker}_submissions.json")
        return (payload, "fixture") if isinstance(payload, dict) else (None, None)
    cik_map = load_company_tickers(skill_dir=skill_dir, fetch=fetch)
    cik = cik_map.get(ticker) or _cik_from_cached_files(ticker, skill_dir)
    if not cik:
        return None, None
    cached = read_json(_submissions_path(cik, skill_dir))
    if isinstance(cached, dict):
        return cached, "platform_cache"
    fi = _filing_intel_submissions(cik, skill_dir)
    if fi is not None:
        return fi, "filing_intel_cache"
    if not fetch or not allow_fetch(skill_dir):
        return None, None
    try:
        payload = _edgar_json(SUBMISSIONS_URL.format(cik=cik))
    except Exception as exc:
        LOG.warning("SEC submissions fetch failed for %s: %s", ticker, exc)
        return None, None
    write_json(_submissions_path(cik, skill_dir), payload)
    meta_path = cache_path("earnings", "submissions", f"CIK{cik}.meta.json", skill_dir=skill_dir)
    write_json(meta_path, {"retrieved_at": utc_now_iso(), "source": SOURCE, "cik": cik, "ticker": ticker})
    return payload, "sec_edgar"


def _filings_from_submissions(payload: dict[str, Any]) -> list[dict[str, Any]]:
    recent = ((payload.get("filings") or {}).get("recent")) if isinstance(payload.get("filings"), dict) else {}
    return _rows_from_block(recent if isinstance(recent, dict) else {})


def _cio_confirmed(ticker: str, as_of: str) -> dict[str, Any] | None:
    try:
        from core.cio_company_sources import COMPANIES
        from core.cio_company_views import build_calendar
    except Exception:
        return None
    if ticker not in COMPANIES:
        return None
    try:
        calendar = build_calendar(as_of)
    except Exception as exc:
        LOG.warning("CIO earnings calendar unavailable for %s: %s", ticker, exc)
        return None
    for row in calendar.get("rows") or []:
        if str(row.get("ticker") or "").upper() == ticker:
            return row if isinstance(row, dict) else None
    return None


def _history_rows(filings: list[dict[str, Any]], as_of: str) -> list[dict[str, Any]]:
    rows = []
    for item in earnings_filings(filings, as_of=as_of):
        day = knowable_day(item.get("accepted_at")) or str(item.get("filing_date") or "")[:10]
        if not day or day > as_of:
            continue
        rows.append(
            {
                "date": day,
                "status": "confirmed",
                "label": day,
                "form": item.get("form"),
                "items": item.get("items"),
                "accession": item.get("accession"),
                "accepted_at": item.get("accepted_at"),
                "filing_date": item.get("filing_date"),
            }
        )
    rows.sort(key=lambda row: str(row.get("date") or ""))
    return rows


def earnings_for_symbol(
    symbol: str,
    *,
    as_of: str | None = None,
    skill_dir: Path | None = None,
    fixture_dir: Path | None = None,
) -> dict[str, Any]:
    cutoff = parse_as_of(as_of)
    ticker = str(symbol or "").strip().upper()
    if cutoff is None:
        return no_data(stream=STREAM, as_of=None, source=SOURCE, reason="invalid_as_of", extra={"symbol": ticker})
    submissions, origin = load_submissions(ticker, skill_dir=skill_dir, fixture_dir=fixture_dir)
    cio_row = None if fixture_dir is not None else _cio_confirmed(ticker, cutoff)
    if submissions is None and cio_row is None:
        return no_data(stream=STREAM, as_of=cutoff, source=SOURCE, extra={"symbol": ticker})
    filings = _filings_from_submissions(submissions or {})
    history = _history_rows(filings, cutoff)
    if cio_row:
        for rel in cio_row.get("releases") or []:
            day = str(rel.get("released_on") or "")[:10]
            if day and day <= cutoff and not any(item["date"] == day for item in history):
                history.append(
                    {
                        "date": day,
                        "status": "confirmed",
                        "label": day,
                        "form": "8-K",
                        "items": "2.02",
                        "accession": rel.get("release_accession"),
                        "accepted_at": rel.get("release_accepted_at"),
                        "filing_date": day,
                        "source": "cio_company_evidence",
                    }
                )
        history.sort(key=lambda row: str(row.get("date") or ""))
    estimate = (
        estimate_next_earnings(filings, cutoff)
        if filings
        else {"next_earnings_date": None, "next_earnings_estimated": True}
    )
    next_date = estimate.get("next_earnings_date")
    next_status = "estimated"
    next_label = None
    confirmed_future = None
    # A confirmed date already in the app is an Item 2.02 accepted on or before as_of
    # whose release day is still on/after as_of (same-day print).
    if history and history[-1]["date"] >= cutoff:
        confirmed_future = history[-1]
        next_date = confirmed_future["date"]
        next_status = "confirmed"
        next_label = confirmed_future["date"]
    elif next_date:
        next_label = f"{next_date} est."
        next_status = "estimated"
    if not history and not next_date:
        return no_data(stream=STREAM, as_of=cutoff, source=SOURCE, extra={"symbol": ticker})
    retrieved_at = utc_now_iso() if origin == "sec_edgar" else None
    if fixture_dir is not None:
        retrieved_at = None
    payload = {
        "stream": STREAM,
        "symbol": ticker,
        "history": history,
        "next_earnings_date": next_date,
        "next_earnings_status": next_status if next_date else None,
        "next_earnings_label": next_label,
        "next_earnings_estimated": next_status == "estimated",
        "confirmed_dates": [row["date"] for row in history],
        "origin": origin or ("cio_company_evidence" if cio_row else None),
        "sic": (submissions or {}).get("sic"),
    }
    return stamp(payload, as_of=cutoff, source=SOURCE, retrieved_at=retrieved_at, status=STATUS_OK)


def upcoming_earnings(
    *,
    as_of: str | None = None,
    skill_dir: Path | None = None,
    fixture_dir: Path | None = None,
    symbols: list[str] | None = None,
) -> dict[str, Any]:
    cutoff = parse_as_of(as_of)
    if cutoff is None:
        return no_data(stream=STREAM, as_of=None, source=SOURCE, reason="invalid_as_of", extra={"rows": []})
    universe = list(symbols or [])
    if fixture_dir is not None and not universe:
        universe = [path.name.replace("_submissions.json", "") for path in Path(fixture_dir).glob("*_submissions.json")]
    if not universe:
        universe = sorted(load_company_tickers(skill_dir=skill_dir, fixture_dir=fixture_dir))
        # Keep the first request bounded; callers can pass symbols.
        universe = universe[:50]
        universe = sorted(set(universe) | set(cached_submission_tickers(skill_dir)))
        try:
            from core.cio_company_sources import COMPANIES

            universe = sorted(set(universe) | set(COMPANIES))
        except Exception:
            pass
    rows = []
    for ticker in universe:
        item = earnings_for_symbol(ticker, as_of=cutoff, skill_dir=skill_dir, fixture_dir=fixture_dir)
        if item.get("status") != STATUS_OK or not item.get("next_earnings_date"):
            continue
        rows.append(
            {
                "symbol": ticker,
                "next_earnings_date": item.get("next_earnings_date"),
                "next_earnings_status": item.get("next_earnings_status"),
                "next_earnings_label": item.get("next_earnings_label"),
                "next_earnings_estimated": item.get("next_earnings_estimated"),
                "last_confirmed": (item.get("confirmed_dates") or [None])[-1],
            }
        )
    rows.sort(key=lambda row: (str(row.get("next_earnings_date") or "9999"), str(row.get("symbol") or "")))
    if not rows:
        return no_data(stream=STREAM, as_of=cutoff, source=SOURCE, extra={"rows": []})
    payload = {"stream": STREAM, "rows": rows, "count": len(rows)}
    return stamp(payload, as_of=cutoff, source=SOURCE, retrieved_at=None, status=STATUS_OK)
