"""Incremental EDGAR ingestion with crash-safe cursors and pending work."""

from __future__ import annotations

import json
import logging
from datetime import timedelta
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from config import get_filing_intel_backfill_days, get_sec_user_agent
from sec_enrichment import _parse_items_field
from sec_filing_reader import _normalize_text
from webapp.models import FiFiling

from .edgar_client import EdgarClient, EdgarError
from .settings import Clock, cache_root, ensure_cache_dirs, safe_cache_path, sha256_text
from .store import upsert_company, upsert_filing

LOG = logging.getLogger(__name__)

STORE_FORMS = {
    "10-K",
    "10-Q",
    "10-K/A",
    "10-Q/A",
    "8-K",
    "8-K/A",
    "4",
    "4/A",
    "S-1",
    "S-1/A",
    "S-3",
    "S-3ASR",
    "S-3/A",
    "F-3",
    "F-3ASR",
    "424B1",
    "424B2",
    "424B3",
    "424B4",
    "424B5",
    "424B7",
    "POSASR",
    "SC 13D",
    "SC 13D/A",
    "SC 13G",
    "SC 13G/A",
    "SCHEDULE 13D",
    "SCHEDULE 13D/A",
    "SCHEDULE 13G",
    "SCHEDULE 13G/A",
    "DEF 14A",
}
DOC_FORMS = {"10-K", "10-Q", "10-K/A", "10-Q/A", "8-K", "8-K/A"}
FORM4_FORMS = {"4", "4/A"}


def _rows_from_block(block: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not block:
        return []
    accessions = block.get("accessionNumber") or []
    rows = []
    for i, accession in enumerate(accessions):

        def col(name: str, default: Any = "") -> Any:
            values = block.get(name) or []
            return values[i] if i < len(values) else default

        rows.append(
            {
                "accession": str(accession),
                "form": str(col("form")),
                "filing_date": str(col("filingDate")),
                "accepted_at": str(col("acceptanceDateTime") or col("filingDate")),
                "report_date": str(col("reportDate") or ""),
                "primary_document": str(col("primaryDocument") or ""),
                "items": ",".join(_parse_items_field(col("items"))),
            }
        )
    return rows


def _newer(row: dict[str, Any], cursor_accepted: str | None, cursor_accession: str | None) -> bool:
    if not cursor_accepted:
        return True
    accepted = str(row.get("accepted_at") or "")
    if accepted > cursor_accepted:
        return True
    if accepted == cursor_accepted and str(row.get("accession") or "") > str(cursor_accession or ""):
        return True
    return False


def _archive_url(cik: str, accession: str, document: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{document}"


def _index_url(cik: str, accession: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/index.json"


def _pending_path(skill_dir: Path, accession: str) -> Path:
    return safe_cache_path(cache_root(skill_dir), "pending", f"{accession}.json")


def _write_pending(skill_dir: Path, payload: dict[str, Any]) -> None:
    path = _pending_path(skill_dir, payload["accession"])
    path.write_text(json.dumps(payload), encoding="utf-8")


def _clear_pending(skill_dir: Path, accession: str) -> None:
    path = _pending_path(skill_dir, accession)
    if path.exists():
        path.unlink()


def _form4_xml_name(index: dict[str, Any], primary: str) -> str:
    items = (index.get("directory") or {}).get("item") or []
    for item in items:
        name = str(item.get("name") or "")
        lowered = name.lower()
        if lowered.endswith(".xml") and "xsl" not in lowered:
            return name
    cleaned = primary.split("/")[-1]
    if cleaned.lower().endswith(".xml"):
        return cleaned
    return primary


def ingest_cik(
    session: Session,
    client: EdgarClient,
    *,
    cik: str,
    ticker: str,
    skill_dir: Path,
    clock: Clock | None = None,
    submissions: dict[str, Any] | None = None,
    fetch_docs: bool = True,
    backfill_days: int | None = None,
    crash_after: int | None = None,
) -> dict[str, Any]:
    clock = clock or Clock()
    ensure_cache_dirs(skill_dir)
    cik = str(cik).zfill(10)
    ticker = ticker.upper()
    if submissions is None:
        submissions = client.get_json(f"https://data.sec.gov/submissions/CIK{cik}.json")
        sub_path = safe_cache_path(cache_root(skill_dir), "submissions", f"CIK{cik}.json")
        sub_path.write_text(json.dumps(submissions), encoding="utf-8")
    company = upsert_company(
        session,
        {
            "cik": cik,
            "ticker": ticker,
            "name": str(submissions.get("name") or ticker)[:200],
            "sic": str(submissions.get("sic") or "")[:8] or None,
        },
    )
    filings_block = submissions.get("filings") or {}
    rows = _rows_from_block(filings_block.get("recent") or {})
    for shard in filings_block.get("files") or []:
        name = str(shard.get("name") or "")
        if not name:
            continue
        try:
            extra = client.get_json(f"https://data.sec.gov/submissions/{name}")
            rows.extend(_rows_from_block(extra))
        except Exception as exc:
            LOG.warning("Submission shard %s failed: %s", name, exc)
    rows = [row for row in rows if row["form"] in STORE_FORMS]
    rows.sort(key=lambda row: (row.get("accepted_at") or "", row.get("accession") or ""))
    days = backfill_days if backfill_days is not None else get_filing_intel_backfill_days(skill_dir)
    cutoff = (clock.now() - timedelta(days=days)).date().isoformat()
    created = 0
    processed = 0
    last_committed_acc = company.last_seen_accession
    last_committed_at = company.last_seen_accepted_at
    for row in rows:
        if not _newer(row, company.last_seen_accepted_at, company.last_seen_accession):
            existing = session.get(FiFiling, row["accession"])
            if existing is None or existing.parse_status in {"ok", "skipped_form"}:
                continue
        filing_date = row.get("filing_date") or ""
        want_doc = fetch_docs and row["form"] in DOC_FORMS | FORM4_FORMS and filing_date >= cutoff
        text_path = None
        text_sha = None
        status = "ok"
        filing_url = None
        primary = row.get("primary_document") or ""
        if want_doc:
            try:
                if row["form"] in FORM4_FORMS:
                    index = client.get_json(_index_url(cik, row["accession"]))
                    primary = _form4_xml_name(index, primary)
                filing_url = _archive_url(cik, row["accession"], primary)
                raw = client.get_text(filing_url)
                text = raw if row["form"] in FORM4_FORMS else _normalize_text(raw)
                dest = safe_cache_path(cache_root(skill_dir), "filings", cik, f"{row['accession']}.txt")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(text, encoding="utf-8")
                text_path = str(dest)
                text_sha = sha256_text(text)
                if row["form"] in {"8-K", "8-K/A"}:
                    _fetch_exhibit_99(client, skill_dir, cik, row["accession"])
            except EdgarError as exc:
                status = "fetch_failed" if exc.code != "not_found" else "no_text"
                LOG.warning("Filing fetch failed %s: %s", row["accession"], exc.code)
        elif row["form"] not in STORE_FORMS:
            status = "skipped_form"
        _write_pending(
            skill_dir,
            {"accession": row["accession"], "cik": cik, "ticker": ticker, "stage": "ingested"},
        )
        _filing, was_created = upsert_filing(
            session,
            {
                "accession": row["accession"],
                "cik": cik,
                "ticker": ticker,
                "form": row["form"],
                "items": row.get("items") or None,
                "filing_date": filing_date,
                "accepted_at": row.get("accepted_at"),
                "report_date": row.get("report_date") or None,
                "primary_document": primary or None,
                "filing_url": filing_url,
                "text_path": text_path,
                "text_sha256": text_sha,
                "fetched_at": clock.now(),
                "parse_status": status,
            },
        )
        session.commit()
        if was_created:
            created += 1
        processed += 1
        last_committed_acc = row["accession"]
        last_committed_at = row.get("accepted_at")
        company.last_seen_accession = last_committed_acc
        company.last_seen_accepted_at = last_committed_at
        session.commit()
        if crash_after is not None and processed >= crash_after:
            raise RuntimeError("injected_crash")
    return {
        "cik": cik,
        "ticker": ticker,
        "filings_new": created,
        "processed": processed,
        "requests": client.requests_made,
        "cursor": last_committed_acc,
    }


def _fetch_exhibit_99(client: EdgarClient, skill_dir: Path, cik: str, accession: str) -> None:
    try:
        index = client.get_json(_index_url(cik, accession))
    except EdgarError:
        return
    for item in (index.get("directory") or {}).get("item") or []:
        name = str(item.get("name") or "")
        compact = name.lower().replace("_", "").replace("-", "")
        if "ex99" in compact or "exhibit99" in compact:
            try:
                raw = client.get_text(_archive_url(cik, accession, name))
            except EdgarError:
                continue
            dest = safe_cache_path(cache_root(skill_dir), "filings", cik, f"{accession}_ex99.txt")
            dest.write_text(_normalize_text(raw), encoding="utf-8")
            return


def resume_pending(skill_dir: Path) -> list[dict[str, Any]]:
    folder = cache_root(skill_dir) / "pending"
    if not folder.is_dir():
        return []
    out = []
    for path in sorted(folder.glob("*.json")):
        try:
            out.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


def mark_changes_done(skill_dir: Path, accession: str) -> None:
    _clear_pending(skill_dir, accession)


def ingest_tickers(
    session: Session,
    client: EdgarClient | None,
    tickers: list[str],
    *,
    skill_dir: Path,
    submissions_by_ticker: dict[str, dict[str, Any]] | None = None,
    cik_by_ticker: dict[str, str] | None = None,
    fetch_docs: bool = True,
    crash_after: int | None = None,
    backfill_days: int | None = None,
) -> dict[str, Any]:
    ua = get_sec_user_agent(skill_dir)
    if client is None:
        if not ua:
            return {"status": "skipped", "reason": "edgar_user_agent_missing", "filings_new": 0, "requests": 0}
        from config import get_filing_intel_edgar_rps

        client = EdgarClient(ua, rps=get_filing_intel_edgar_rps(skill_dir))
    total_new = 0
    details = []
    remaining_crash = crash_after
    for ticker in tickers:
        cik = (cik_by_ticker or {}).get(ticker.upper())
        sub = (submissions_by_ticker or {}).get(ticker.upper())
        if not cik and sub:
            cik = str(sub.get("cik") or "").zfill(10)
        if not cik:
            details.append({"ticker": ticker, "error": "cik_not_found"})
            continue
        try:
            result = ingest_cik(
                session,
                client,
                cik=cik,
                ticker=ticker,
                skill_dir=skill_dir,
                submissions=sub,
                fetch_docs=fetch_docs,
                crash_after=remaining_crash,
                backfill_days=backfill_days,
            )
        except EdgarError as exc:
            if exc.code == "forbidden":
                return {
                    "status": "failed",
                    "reason": "forbidden",
                    "filings_new": total_new,
                    "requests": client.requests_made,
                }
            details.append({"ticker": ticker, "error": exc.code})
            continue
        total_new += int(result["filings_new"])
        details.append(result)
        if remaining_crash is not None:
            remaining_crash -= int(result["processed"])
            if remaining_crash <= 0:
                raise RuntimeError("injected_crash")
    return {
        "status": "ok",
        "filings_new": total_new,
        "requests": client.requests_made,
        "details": details,
    }
