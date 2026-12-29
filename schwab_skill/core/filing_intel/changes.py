"""Process stored filings into sections, diffs, 8-K, Form 4, and dilution events."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from webapp.models import FiFiling, FiInsiderTrade

from .diff import diff_sections
from .dilution import detect_dilution
from .eightk import classify_8k
from .form4 import parse_form4
from .llm import CHANGE_PROMPT_VERSION, complete_json, deterministic_change_summary
from .sections import extract_sections
from .settings import cache_root, event_key, sha256_text
from .store import model_to_dict, upsert_diff, upsert_event, upsert_section

CHANGE_SYSTEM = (
    "Classify material filing changes. Return JSON with keys changes (list) and "
    "section_summary (string). Each change needs change_type, direction, severity, "
    "summary, and evidence copied from the passages."
)


def _read_text(path: str | None) -> str:
    if not path:
        return ""
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError:
        return ""


def _prior_filing(session: Session, filing: FiFiling) -> FiFiling | None:
    form = str(filing.form or "")
    family = "10-K" if form.startswith("10-K") else "10-Q" if form.startswith("10-Q") else form
    rows = session.scalars(
        select(FiFiling)
        .where(FiFiling.ticker == filing.ticker, FiFiling.filing_date < filing.filing_date)
        .order_by(FiFiling.filing_date.desc())
    ).all()
    for row in rows:
        other = str(row.form or "")
        if family == "10-K" and other.startswith("10-K"):
            return row
        if family == "10-Q" and (other.startswith("10-Q") or other.startswith("10-K")):
            return row
    return None


def _store_insider_trade(session: Session, trade: dict[str, Any]) -> None:
    existing = session.scalar(
        select(FiInsiderTrade).where(
            FiInsiderTrade.accession == trade.get("accession"),
            FiInsiderTrade.owner_cik == trade.get("owner_cik"),
            FiInsiderTrade.transaction_date == trade.get("transaction_date"),
            FiInsiderTrade.code == trade.get("code"),
            FiInsiderTrade.shares == trade.get("shares"),
            FiInsiderTrade.price == trade.get("price"),
        )
    )
    if existing is not None:
        return
    session.add(FiInsiderTrade(**{k: trade.get(k) for k in trade}))


def _section_events(
    *,
    session: Session,
    filing: FiFiling,
    section_key: str,
    added: list[str],
    removed: list[str],
    diff_sha256: str,
    skill_dir: Path,
    use_llm: bool,
) -> list[dict[str, Any]]:
    passages = "\n".join(added + removed)
    if use_llm and (added or removed):
        summary = complete_json(
            session=session,
            kind="change",
            prompt_version=CHANGE_PROMPT_VERSION,
            accession=filing.accession,
            section_key=section_key,
            diff_sha256=diff_sha256,
            system=CHANGE_SYSTEM,
            user=f"Ticker {filing.ticker} section {section_key}\nAdded:\n"
            + "\n".join(added[:12])
            + "\nRemoved:\n"
            + "\n".join(removed[:12]),
            passages=passages,
            skill_dir=skill_dir,
        )
    else:
        summary = deterministic_change_summary(added, removed)
    events = []
    for item in summary.get("changes") or []:
        change_type = str(item.get("change_type") or "other")
        evidence = str(item.get("evidence") or (added or removed or [""])[0])[:400]
        events.append(
            {
                "event_key": event_key(filing.accession, "diff", section_key, change_type, evidence[:80]),
                "ticker": filing.ticker,
                "cik": filing.cik,
                "accession": filing.accession,
                "event_date": filing.filing_date,
                "source": "diff",
                "section_key": section_key,
                "change_type": change_type,
                "direction": str(item.get("direction") or "neutral")[:8],
                "severity": int(item.get("severity") or 2),
                "summary": str(item.get("summary") or evidence)[:300],
                "evidence": evidence,
                "amount_usd": item.get("amount_usd"),
                "tags_json": item.get("tags") or [change_type],
                "llm_used": bool(summary.get("llm_used")),
            }
        )
    return events


def process_filing(
    session: Session,
    filing: FiFiling,
    *,
    skill_dir: Path,
    use_llm: bool = True,
) -> dict[str, Any]:
    form = str(filing.form or "")
    text = _read_text(filing.text_path)
    events: list[dict[str, Any]] = []
    if form.startswith("10-") and text:
        sections = extract_sections(text, form)
        prior = _prior_filing(session, filing)
        prior_text = _read_text(prior.text_path) if prior is not None else ""
        prior_sections = {row["section_key"]: row for row in extract_sections(prior_text, prior.form)} if prior else {}
        root = cache_root(skill_dir) / "sections" / filing.cik
        root.mkdir(parents=True, exist_ok=True)
        for section in sections:
            body = str(section.get("text") or "")
            dest = root / f"{filing.accession}_{section['section_key']}.txt"
            if body:
                dest.write_text(body, encoding="utf-8")
            upsert_section(
                session,
                {
                    "accession": filing.accession,
                    "section_key": section["section_key"],
                    "start_char": section.get("start_char"),
                    "end_char": section.get("end_char"),
                    "char_count": section.get("char_count"),
                    "section_sha256": sha256_text(body) if body else None,
                    "extractor": section.get("extractor") or "missing",
                    "text_path": str(dest) if body else None,
                },
            )
            prior_body = str((prior_sections.get(section["section_key"]) or {}).get("text") or "")
            if prior is None or not body:
                continue
            diff = diff_sections(body, prior_body, section["section_key"])
            upsert_diff(
                session,
                {
                    "accession": filing.accession,
                    "prior_accession": prior.accession,
                    "section_key": section["section_key"],
                    "added_json": diff["added"],
                    "removed_json": diff["removed"],
                    "change_ratio": diff["change_ratio"],
                    "diff_sha256": diff["diff_sha256"],
                },
            )
            if diff.get("no_material_change"):
                continue
            for event in _section_events(
                session=session,
                filing=filing,
                section_key=section["section_key"],
                added=diff["added"],
                removed=diff["removed"],
                diff_sha256=diff["diff_sha256"],
                skill_dir=skill_dir,
                use_llm=use_llm,
            ):
                upsert_event(session, event)
                events.append(event)
    elif form.startswith("8-K"):
        exhibit = ""
        if filing.text_path:
            ex_path = Path(str(filing.text_path).replace(".txt", "_ex99.txt"))
            exhibit = _read_text(str(ex_path))
        for event in classify_8k(
            ticker=filing.ticker,
            cik=filing.cik,
            accession=filing.accession,
            filing_date=filing.filing_date,
            items=filing.items,
            text=text,
            exhibit_text=exhibit,
        ):
            upsert_event(session, event)
            events.append(event)
    elif form in {"4", "4/A"} and text:
        parsed = parse_form4(
            text,
            ticker=filing.ticker,
            cik=filing.cik,
            accession=filing.accession,
            filing_date=filing.filing_date,
        )
        for trade in parsed.get("trades") or []:
            _store_insider_trade(session, trade)
        for event in parsed.get("events") or []:
            upsert_event(session, event)
            events.append(event)
    session.commit()
    return {"accession": filing.accession, "events": len(events)}


def process_changes(
    session: Session,
    *,
    skill_dir: Path,
    tickers: list[str] | None = None,
    as_of: str | None = None,
    use_llm: bool = True,
) -> dict[str, Any]:
    query = select(FiFiling)
    if tickers:
        query = query.where(FiFiling.ticker.in_([t.upper() for t in tickers]))
    filings = session.scalars(query.order_by(FiFiling.filing_date.asc())).all()
    processed = 0
    events = 0
    for filing in filings:
        if as_of and (filing.filing_date or "") > as_of:
            continue
        if filing.parse_status not in {"ok", None, ""} and not filing.text_path:
            continue
        result = process_filing(session, filing, skill_dir=skill_dir, use_llm=use_llm)
        processed += 1
        events += int(result["events"])
    by_ticker: dict[str, list[dict[str, Any]]] = {}
    for filing in filings:
        by_ticker.setdefault(filing.ticker, []).append(model_to_dict(filing))
    dilution_n = 0
    cutoff = as_of or (filings[-1].filing_date if filings else "")
    if cutoff:
        for ticker, rows in by_ticker.items():
            cik = str(rows[0].get("cik") or "").zfill(10)
            for event in detect_dilution(rows, ticker=ticker, cik=cik, as_of=cutoff):
                upsert_event(session, event)
                dilution_n += 1
        session.commit()
    return {"processed": processed, "events": events, "dilution": dilution_n}
