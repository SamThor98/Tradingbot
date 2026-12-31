"""Supplemental FRED macro series beyond the pinned canonical five and the four
reviewed FRED receipts.

Public CSVs from ``fred.stlouisfed.org`` need no API key. Latest-vintage prints
are not a point-in-time reconstruction. Observations after ``as_of`` are
withheld. Missing values stay missing.

ISM manufacturing PMI (NAPM) is discontinued on FRED, so industrial production
(INDPRO) fills the activity slot. The dollar index is included here for the
data API; the existing macro-sources view already prints DTWEXBGS.
"""

from __future__ import annotations

import csv
import io
import logging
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
    stamp,
    utc_now_iso,
    write_json,
    write_text,
)

LOG = logging.getLogger(__name__)

STREAM = "macro_supplement"
SOURCE = "FRED public CSV"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"

SERIES: tuple[dict[str, str], ...] = (
    {
        "id": "T10Y2Y",
        "label": "10-year minus 2-year Treasury yield curve",
        "unit": "percent",
        "slot": "yield_curve",
    },
    {
        "id": "BAMLH0A0HYM2",
        "label": "ICE BofA US high-yield option-adjusted spread",
        "unit": "percent",
        "slot": "high_yield_spread",
    },
    {
        "id": "INDPRO",
        "label": "Industrial production index",
        "unit": "index_2017_100",
        "slot": "industrial_production",
    },
    {
        "id": "ICSA",
        "label": "Initial unemployment claims",
        "unit": "claims",
        "slot": "initial_claims",
    },
    {
        "id": "DTWEXBGS",
        "label": "Nominal broad U.S. dollar index",
        "unit": "index_jan_2006_100",
        "slot": "dollar_index",
    },
)


def parse_fred_csv(text: str, series_id: str) -> list[dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if not reader.fieldnames:
        return []
    value_key = (
        series_id if series_id in reader.fieldnames else (reader.fieldnames[1] if len(reader.fieldnames) > 1 else "")
    )
    rows: list[dict[str, Any]] = []
    for raw in reader:
        day = str(raw.get("observation_date") or raw.get("DATE") or "").strip()[:10]
        token = str(raw.get(value_key) or "").strip()
        if not day:
            continue
        if token in {"", ".", "NA", "N/A"}:
            rows.append({"observation_date": day, "value": None})
            continue
        try:
            rows.append({"observation_date": day, "value": float(token)})
        except ValueError:
            rows.append({"observation_date": day, "value": None})
    return rows


def _series_dir(skill_dir: Path | None) -> Path:
    path = cache_path("macro", skill_dir=skill_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _load_cached_series(series_id: str, skill_dir: Path | None, fixture_dir: Path | None) -> dict[str, Any] | None:
    if fixture_dir is not None:
        path = Path(fixture_dir) / f"{series_id}.csv"
        if not path.is_file():
            return None
        text = path.read_text(encoding="utf-8")
        return {
            "series_id": series_id,
            "retrieved_at": None,
            "source": SOURCE,
            "url": FRED_CSV.format(series_id=series_id),
            "rows": parse_fred_csv(text, series_id),
        }
    meta = read_json(_series_dir(skill_dir) / f"{series_id}.json")
    return meta if isinstance(meta, dict) else None


def refresh_series(series_id: str, *, skill_dir: Path | None = None) -> dict[str, Any] | None:
    cached = _load_cached_series(series_id, skill_dir, None)
    if cached and not allow_fetch(skill_dir):
        return cached
    if not allow_fetch(skill_dir):
        return cached
    url = FRED_CSV.format(series_id=series_id)
    try:
        raw = http_get(url)
    except Exception as exc:
        LOG.warning("FRED CSV fetch failed for %s: %s", series_id, exc)
        return cached
    text = raw.decode("utf-8", errors="replace")
    rows = parse_fred_csv(text, series_id)
    if not rows:
        return cached
    retrieved_at = utc_now_iso()
    record = {
        "series_id": series_id,
        "retrieved_at": retrieved_at,
        "source": SOURCE,
        "url": url,
        "rows": rows,
    }
    write_text(_series_dir(skill_dir) / f"{series_id}.csv", text)
    write_json(_series_dir(skill_dir) / f"{series_id}.json", record)
    return record


def _latest_on_or_before(rows: list[dict[str, Any]], as_of: str) -> dict[str, Any] | None:
    chosen = None
    for row in rows:
        day = str(row.get("observation_date") or "")
        if day and day <= as_of and row.get("value") is not None:
            chosen = row
    return chosen


def build_macro_supplement(
    *,
    as_of: str | None = None,
    skill_dir: Path | None = None,
    fixture_dir: Path | None = None,
) -> dict[str, Any]:
    cutoff = parse_as_of(as_of)
    if cutoff is None:
        return no_data(stream=STREAM, as_of=None, source=SOURCE, reason="invalid_as_of", extra={"series": []})
    series_rows: list[dict[str, Any]] = []
    retrieved: list[str] = []
    for spec in SERIES:
        record = (
            _load_cached_series(spec["id"], skill_dir, fixture_dir)
            if fixture_dir is not None
            else refresh_series(spec["id"], skill_dir=skill_dir)
        )
        if not record:
            series_rows.append(
                {
                    **spec,
                    "status": "no_data_yet",
                    "level": None,
                    "observation_date": None,
                    "source_url": f"https://fred.stlouisfed.org/series/{spec['id']}",
                }
            )
            continue
        latest = _latest_on_or_before(list(record.get("rows") or []), cutoff)
        if record.get("retrieved_at"):
            retrieved.append(str(record["retrieved_at"]))
        series_rows.append(
            {
                **spec,
                "status": STATUS_OK if latest else "no_data_yet",
                "level": None if latest is None else latest.get("value"),
                "observation_date": None if latest is None else latest.get("observation_date"),
                "source_url": f"https://fred.stlouisfed.org/series/{spec['id']}",
                "csv_url": FRED_CSV.format(series_id=spec["id"]),
                "vintage": "latest_vintage_non_pit",
            }
        )
    measured = [row for row in series_rows if row.get("level") is not None]
    if not measured:
        return no_data(stream=STREAM, as_of=cutoff, source=SOURCE, extra={"series": series_rows})
    payload = {
        "stream": STREAM,
        "series": series_rows,
        "measured_count": len(measured),
        "vintage": "latest_vintage_non_pit",
        "notes": [
            "Latest-vintage FRED prints are not a point-in-time reconstruction.",
            "ISM manufacturing PMI is not available as a current free FRED series; INDPRO is the industrial-production substitute.",
            "Canonical BEA/BLS/Fed releases stay on /api/research-desk/macro-canonical.",
        ],
    }
    retrieved_at = max(retrieved) if retrieved else None
    status = STATUS_OK if len(measured) == len(SERIES) else "partial"
    return stamp(payload, as_of=cutoff, source=SOURCE, retrieved_at=retrieved_at, status=status)
