"""Load and normalize SEC submissions documents."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from core.filing_intel.edgar_client import EdgarError

from .cache import read_json, write_json
from .client import SUBMISSIONS_URL, JsonFetcher, get_json, submissions_cache_path
from .clocks import iso_utc, parse_accepted_at
from .settings import offline


def load_submissions(
    cik: str,
    skill_dir: Path | None = None,
    *,
    fetcher: JsonFetcher | None = None,
    allow_fetch: bool = True,
    force: bool = False,
) -> dict[str, Any] | None:
    path = submissions_cache_path(cik, skill_dir)
    cached = read_json(path)
    if cached and not force:
        return cached
    if not allow_fetch or offline(skill_dir):
        return cached
    try:
        payload = get_json(SUBMISSIONS_URL.format(cik=str(cik).zfill(10)), fetcher=fetcher)
    except EdgarError:
        return cached
    write_json(path, payload)
    return payload


def filing_rows(submissions: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not submissions:
        return []
    recent = ((submissions.get("filings") or {}).get("recent") or {}) if isinstance(submissions, dict) else {}
    accessions = list(recent.get("accessionNumber") or [])
    rows: list[dict[str, Any]] = []
    for idx, accession in enumerate(accessions):
        accepted_raw = _at(recent.get("acceptanceDateTime"), idx)
        filing_date = str(_at(recent.get("filingDate"), idx) or "")[:10]
        accepted = parse_accepted_at(str(accepted_raw) if accepted_raw else None)
        rows.append(
            {
                "accession": str(accession),
                "form": str(_at(recent.get("form"), idx) or ""),
                "filing_date": filing_date or None,
                "accepted_at": iso_utc(accepted) if accepted else (filing_date or None),
                "primary_document": str(_at(recent.get("primaryDocument"), idx) or ""),
                "report_date": str(_at(recent.get("reportDate"), idx) or "")[:10] or None,
            }
        )
    return rows


def acceptance_by_accession(submissions: dict[str, Any] | None) -> dict[str, str]:
    out: dict[str, str] = {}
    for row in filing_rows(submissions):
        accn = str(row.get("accession") or "")
        stamp = row.get("accepted_at")
        if accn and stamp:
            out[accn] = str(stamp)
            out[accn.replace("-", "")] = str(stamp)
    return out


def _at(values: Any, idx: int) -> Any:
    if not isinstance(values, list) or idx >= len(values):
        return None
    return values[idx]
