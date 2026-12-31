"""FINRA twice-monthly equity short interest from the public pipe-delimited files.

Source files: ``https://cdn.finra.org/equity/otcmarket/biweekly/shrtYYYYMMDD.csv``.
Each row carries current and previous short interest, average daily volume, and
days to cover. Change versus the prior settlement is taken from the file, then
recomputed when a prior cached file is present. Missing days-to-cover falls
back to file ADV, then to the local daily bar cache. No numbers are invented.
"""

from __future__ import annotations

import csv
import io
import logging
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from core.platform_data import (
    STATUS_OK,
    allow_fetch,
    cache_path,
    http_get,
    no_data,
    parse_as_of,
    read_json,
    utc_now_iso,
    write_json,
    write_text,
)
from core.platform_data import stamp as stamp_payload

LOG = logging.getLogger(__name__)

STREAM = "short_interest"
SOURCE = "FINRA equity short interest files"
FILE_URL = "https://cdn.finra.org/equity/otcmarket/biweekly/shrt{stamp}.csv"
INDEX_NAME = "index.json"
MAX_LOOKBACK_DAYS = 50
MOVERS_LIMIT = 25


def _num(value: Any) -> float | None:
    text = str(value or "").strip().strip('"')
    if not text or text.upper() in {"N/A", "NA", ".", "NULL"}:
        return None
    try:
        return float(text.replace(",", ""))
    except ValueError:
        return None


def parse_finra_file(text: str) -> list[dict[str, Any]]:
    """Parse a FINRA short-interest file. Header names are required."""
    sample = text.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(sample), delimiter="|")
    if not reader.fieldnames:
        return []
    headers = [str(name or "").strip().strip('"') for name in reader.fieldnames]
    rows: list[dict[str, Any]] = []
    for raw in reader:
        item = {headers[i]: raw.get(reader.fieldnames[i]) for i in range(len(headers))}
        symbol = str(item.get("symbolCode") or "").strip().strip('"').upper()
        if not symbol:
            continue
        settlement = str(item.get("settlementDate") or "").strip().strip('"')[:10]
        current = _num(item.get("currentShortPositionQuantity"))
        previous = _num(item.get("previousShortPositionQuantity"))
        adv = _num(item.get("averageDailyVolumeQuantity"))
        dtc = _num(item.get("daysToCoverQuantity"))
        change_shares = _num(item.get("changePreviousNumber"))
        change_pct = _num(item.get("changePercent"))
        if change_shares is None and current is not None and previous is not None:
            change_shares = current - previous
        if change_pct is None and current is not None and previous not in (None, 0):
            change_pct = 100.0 * (current - previous) / previous
        rows.append(
            {
                "symbol": symbol,
                "issue_name": str(item.get("issueName") or "").strip().strip('"'),
                "market": str(item.get("marketClassCode") or "").strip().strip('"'),
                "exchange_code": str(item.get("issuerServicesGroupExchangeCode") or "").strip().strip('"'),
                "settlement_date": settlement,
                "short_interest": current,
                "previous_short_interest": previous,
                "average_daily_volume": adv,
                "days_to_cover": dtc,
                "change_shares": change_shares,
                "change_percent": change_pct,
                "stock_split_flag": str(item.get("stockSplitFlag") or "").strip().strip('"') or None,
                "revision_flag": str(item.get("revisionFlag") or "").strip().strip('"') or None,
            }
        )
    return rows


def settlement_candidates(as_of: str) -> list[str]:
    """Walk back from as_of looking for twice-monthly settlement dates."""
    end = date.fromisoformat(as_of)
    out: list[str] = []
    seen: set[str] = set()
    for offset in range(0, MAX_LOOKBACK_DAYS + 1):
        day = end - timedelta(days=offset)
        stamp = day.strftime("%Y%m%d")
        if stamp not in seen:
            seen.add(stamp)
            out.append(stamp)
    return out


def _file_dir(skill_dir: Path | None) -> Path:
    path = cache_path("short_interest", skill_dir=skill_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _index_path(skill_dir: Path | None) -> Path:
    return _file_dir(skill_dir) / INDEX_NAME


def _load_index(skill_dir: Path | None) -> dict[str, Any]:
    payload = read_json(_index_path(skill_dir))
    return payload if isinstance(payload, dict) else {"files": {}}


def _save_parsed(stamp: str, text: str, rows: list[dict[str, Any]], skill_dir: Path | None) -> dict[str, Any]:
    folder = _file_dir(skill_dir)
    write_text(folder / f"shrt{stamp}.csv", text)
    settlement = rows[0]["settlement_date"] if rows else f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}"
    retrieved_at = utc_now_iso()
    record = {
        "stamp": stamp,
        "settlement_date": settlement,
        "retrieved_at": retrieved_at,
        "source": SOURCE,
        "url": FILE_URL.format(stamp=stamp),
        "row_count": len(rows),
        "rows": rows,
    }
    write_json(folder / f"shrt{stamp}.json", record)
    index = _load_index(skill_dir)
    files = index.setdefault("files", {})
    files[settlement] = {"stamp": stamp, "retrieved_at": retrieved_at, "row_count": len(rows)}
    index["retrieved_at"] = retrieved_at
    write_json(_index_path(skill_dir), index)
    return record


def ingest_file_text(text: str, *, skill_dir: Path | None = None) -> dict[str, Any]:
    rows = parse_finra_file(text)
    if not rows:
        raise ValueError("empty_finra_file")
    settlement = str(rows[0].get("settlement_date") or "")
    stamp = settlement.replace("-", "")
    if len(stamp) != 8:
        raise ValueError("missing_settlement_date")
    return _save_parsed(stamp, text, rows, skill_dir)


def _cached_record(settlement: str, skill_dir: Path | None) -> dict[str, Any] | None:
    index = _load_index(skill_dir)
    meta = (index.get("files") or {}).get(settlement)
    stamp = None
    if isinstance(meta, dict):
        stamp = str(meta.get("stamp") or settlement.replace("-", ""))
    else:
        stamp = settlement.replace("-", "")
    payload = read_json(_file_dir(skill_dir) / f"shrt{stamp}.json")
    return payload if isinstance(payload, dict) else None


def _latest_cached(as_of: str, skill_dir: Path | None) -> dict[str, Any] | None:
    index = _load_index(skill_dir)
    dates = sorted(str(key) for key in (index.get("files") or {}) if str(key) <= as_of)
    if not dates:
        # Fall back to any parsed json on disk.
        found: list[tuple[str, dict[str, Any]]] = []
        for path in _file_dir(skill_dir).glob("shrt*.json"):
            payload = read_json(path)
            if isinstance(payload, dict) and str(payload.get("settlement_date") or "") <= as_of:
                found.append((str(payload.get("settlement_date")), payload))
        if not found:
            return None
        found.sort(key=lambda item: item[0])
        return found[-1][1]
    return _cached_record(dates[-1], skill_dir)


def _prior_cached(settlement: str, skill_dir: Path | None) -> dict[str, Any] | None:
    index = _load_index(skill_dir)
    dates = sorted(str(key) for key in (index.get("files") or {}) if str(key) < settlement)
    if not dates:
        return None
    return _cached_record(dates[-1], skill_dir)


def refresh_short_interest(*, as_of: str | None = None, skill_dir: Path | None = None) -> dict[str, Any] | None:
    cutoff = parse_as_of(as_of)
    if cutoff is None:
        return None
    cached = _latest_cached(cutoff, skill_dir)
    if cached and not allow_fetch(skill_dir):
        return cached
    if not allow_fetch(skill_dir):
        return cached
    last_error = None
    for file_stamp in settlement_candidates(cutoff):
        url = FILE_URL.format(stamp=file_stamp)
        try:
            raw = http_get(url)
        except Exception as exc:
            last_error = exc
            continue
        text = raw.decode("utf-8", errors="replace")
        try:
            record = ingest_file_text(text, skill_dir=skill_dir)
        except ValueError:
            continue
        if str(record.get("settlement_date") or "") <= cutoff:
            # Also try to cache the prior period for change calculations.
            prior_guess = date.fromisoformat(str(record["settlement_date"])) - timedelta(days=10)
            for prior_stamp in settlement_candidates(prior_guess.isoformat())[:20]:
                if prior_stamp >= file_stamp:
                    continue
                prior_path = _file_dir(skill_dir) / f"shrt{prior_stamp}.json"
                if prior_path.is_file():
                    break
                try:
                    prior_raw = http_get(FILE_URL.format(stamp=prior_stamp))
                    ingest_file_text(prior_raw.decode("utf-8", errors="replace"), skill_dir=skill_dir)
                    break
                except Exception:
                    continue
            return record
    if last_error:
        LOG.warning("FINRA short interest refresh failed: %s", last_error)
    return cached


def _bar_adv(symbol: str, as_of: str, skill_dir: Path | None, fixture_dir: Path | None) -> float | None:
    try:
        from core.filing_intel.prices import load_daily_bars
    except Exception:
        return None
    bars = load_daily_bars(symbol, skill_dir=skill_dir, as_of=as_of, fixture_dir=fixture_dir, allow_fetch=False)
    if bars is None or bars.empty or "volume" not in bars.columns:
        return None
    window = bars["volume"].dropna().iloc[-20:]
    if window.empty:
        return None
    mean = float(window.mean())
    return mean if mean > 0 else None


def _enrich_row(
    row: dict[str, Any],
    *,
    prior: dict[str, Any] | None,
    as_of: str,
    skill_dir: Path | None,
    fixture_dir: Path | None,
) -> dict[str, Any]:
    out = dict(row)
    dtc_source = "finra_file"
    dtc = out.get("days_to_cover")
    adv = out.get("average_daily_volume")
    shares = out.get("short_interest")
    if dtc is None and shares is not None and adv not in (None, 0):
        dtc = float(shares) / float(adv)
        dtc_source = "finra_adv"
    if dtc is None and shares is not None:
        bar_adv = _bar_adv(str(out.get("symbol") or ""), as_of, skill_dir, fixture_dir)
        if bar_adv:
            dtc = float(shares) / bar_adv
            dtc_source = "local_bar_cache"
            out["average_daily_volume"] = out.get("average_daily_volume") or bar_adv
    out["days_to_cover"] = None if dtc is None else round(float(dtc), 4)
    out["days_to_cover_source"] = dtc_source if out["days_to_cover"] is not None else None
    if prior:
        prev_rows = {str(item.get("symbol")): item for item in prior.get("rows") or [] if isinstance(item, dict)}
        prev = prev_rows.get(str(out.get("symbol")))
        if prev and prev.get("short_interest") is not None and out.get("short_interest") is not None:
            change = float(out["short_interest"]) - float(prev["short_interest"])
            out["prior_settlement_date"] = prior.get("settlement_date")
            out["prior_short_interest"] = prev.get("short_interest")
            out["change_shares"] = change
            if float(prev["short_interest"]) != 0:
                out["change_percent"] = 100.0 * change / float(prev["short_interest"])
    return out


def short_interest_for_symbol(
    symbol: str,
    *,
    as_of: str | None = None,
    skill_dir: Path | None = None,
    fixture_dir: Path | None = None,
) -> dict[str, Any]:
    cutoff = parse_as_of(as_of)
    if cutoff is None:
        return no_data(stream=STREAM, as_of=None, source=SOURCE, reason="invalid_as_of")
    ticker = str(symbol or "").strip().upper()
    record = refresh_short_interest(as_of=cutoff, skill_dir=skill_dir)
    if not record:
        return no_data(stream=STREAM, as_of=cutoff, source=SOURCE, extra={"symbol": ticker})
    settlement = str(record.get("settlement_date") or "")
    if settlement > cutoff:
        return no_data(stream=STREAM, as_of=cutoff, source=SOURCE, extra={"symbol": ticker})
    match = next((row for row in record.get("rows") or [] if str(row.get("symbol")) == ticker), None)
    if match is None:
        return no_data(
            stream=STREAM,
            as_of=cutoff,
            source=SOURCE,
            reason="no_data_yet",
            extra={"symbol": ticker, "settlement_date": settlement},
        )
    prior = _prior_cached(settlement, skill_dir)
    row = _enrich_row(match, prior=prior, as_of=cutoff, skill_dir=skill_dir, fixture_dir=fixture_dir)
    payload = {
        "stream": STREAM,
        "symbol": ticker,
        "settlement_date": settlement,
        "row": row,
        "prior_settlement_date": (prior or {}).get("settlement_date") or row.get("prior_settlement_date"),
    }
    return stamp_payload(
        payload, as_of=cutoff, source=SOURCE, retrieved_at=record.get("retrieved_at"), status=STATUS_OK
    )


def short_interest_movers(
    *,
    as_of: str | None = None,
    limit: int = MOVERS_LIMIT,
    skill_dir: Path | None = None,
    fixture_dir: Path | None = None,
) -> dict[str, Any]:
    cutoff = parse_as_of(as_of)
    if cutoff is None:
        return no_data(stream=STREAM, as_of=None, source=SOURCE, reason="invalid_as_of")
    record = refresh_short_interest(as_of=cutoff, skill_dir=skill_dir)
    if not record:
        return no_data(stream=STREAM, as_of=cutoff, source=SOURCE, extra={"increases": [], "declines": []})
    prior = _prior_cached(str(record.get("settlement_date") or ""), skill_dir)
    enriched = [
        _enrich_row(row, prior=prior, as_of=cutoff, skill_dir=skill_dir, fixture_dir=fixture_dir)
        for row in record.get("rows") or []
        if isinstance(row, dict) and row.get("change_shares") is not None
    ]
    cap = max(1, min(int(limit), 100))
    declines = sorted(enriched, key=lambda row: float(row.get("change_shares") or 0))[:cap]
    increases = sorted(enriched, key=lambda row: float(row.get("change_shares") or 0), reverse=True)[:cap]
    payload = {
        "stream": STREAM,
        "settlement_date": record.get("settlement_date"),
        "prior_settlement_date": (prior or {}).get("settlement_date"),
        "increases": increases,
        "declines": declines,
        "universe_size": len(record.get("rows") or []),
    }
    return stamp_payload(
        payload,
        as_of=cutoff,
        source=SOURCE,
        retrieved_at=record.get("retrieved_at"),
        status=STATUS_OK,
    )
