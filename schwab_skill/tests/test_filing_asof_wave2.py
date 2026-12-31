"""Offline as-of clocks and latest-original periodic selection."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from core.filing_intel.changes import (
    available_as_of,
    canonicalize_clock,
    filing_availability,
    process_changes,
)
from core.filing_intel.store import make_session, upsert_company, upsert_filing
from webapp.models import FiFiling, FiSectionDiff

MDA_PRIOR = (
    "Item 7. Management Discussion\n\n"
    "Liquidity and Capital Resources\n\n"
    + ("Cash declined versus last year after the plant shutdown. " * 20)
    + "\n\nItem 8. Financial Statements\n"
)
MDA_CURRENT = (
    "Item 7. Management Discussion\n\n"
    "Liquidity and Capital Resources\n\n"
    + ("Cash recovered versus last year after the plant restart. " * 20)
    + "\n\nItem 8. Financial Statements\n"
)
MDA_FUTURE = (
    "Item 7. Management Discussion\n\n"
    "Liquidity and Capital Resources\n\n"
    + ("A later annual report described a new credit facility. " * 20)
    + "\n\nItem 8. Financial Statements\n"
)


def _clock_filing(**kwargs):
    payload = {
        "form": "10-K",
        "filing_date": "2026-03-01",
        "accepted_at": None,
        "text_path": None,
        "ticker": "AAA",
        "accession": "acc-1",
    }
    payload.update(kwargs)
    return SimpleNamespace(**payload)


def test_canonicalize_rejects_naive_and_malformed_clocks() -> None:
    assert canonicalize_clock("2026-12-28")["kind"] == "date_only"
    assert canonicalize_clock("2026-12-28")["precise"] is False
    aware = canonicalize_clock("2026-12-28T16:05:00-05:00")
    assert aware["ok"] is True
    assert aware["precise"] is True
    assert aware["canonical"] == "2026-12-28T21:05:00Z"
    assert canonicalize_clock("2026-12-28T16:05:00")["kind"] == "naive"
    assert canonicalize_clock("2026-12-28T16:05:00")["ok"] is False
    assert canonicalize_clock("not-a-date")["ok"] is False
    assert canonicalize_clock("2026-13-40")["ok"] is False
    assert canonicalize_clock("")["kind"] == "missing"


def test_missing_filing_date_is_unavailable() -> None:
    missing = _clock_filing(filing_date="", accepted_at=None)
    avail = filing_availability(missing)
    assert avail["ok"] is False
    assert avail["reason"] == "missing_filing_date"
    as_of = canonicalize_clock("2026-12-28")
    assert available_as_of(missing, as_of) is False


def test_date_only_is_not_precise_availability() -> None:
    filing = _clock_filing(filing_date="2026-12-28", accepted_at="2026-12-28")
    avail = filing_availability(filing)
    assert avail["ok"] is True
    assert avail["precise"] is False
    assert avail["reason"] == "date_only_not_precise"
    date_as_of = canonicalize_clock("2026-12-28")
    assert available_as_of(filing, date_as_of) is True
    precise_as_of = canonicalize_clock("2026-12-28T15:00:00-05:00")
    assert available_as_of(filing, precise_as_of) is False
    prior_day = _clock_filing(filing_date="2026-12-27", accepted_at=None)
    assert available_as_of(prior_day, precise_as_of) is True


def test_precise_accepted_at_respects_strict_as_of() -> None:
    filing = _clock_filing(
        filing_date="2026-12-28",
        accepted_at="2026-12-28T16:05:00-05:00",
    )
    before = canonicalize_clock("2026-12-28T16:00:00-05:00")
    after = canonicalize_clock("2026-12-28T16:05:00-05:00")
    assert available_as_of(filing, before) is False
    assert available_as_of(filing, after) is True


def _write_10k(path: Path, text: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return str(path)


def _seed_periodics(tmp_path: Path):
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    upsert_company(session, {"cik": "0000000001", "ticker": "AAA", "name": "Alpha"})
    filings = [
        ("0000000001-25-000001", "10-K", "2025-03-01", None, MDA_PRIOR),
        ("0000000001-26-000001", "10-K", "2026-03-01", None, MDA_CURRENT),
        ("0000000001-26-000099", "10-K", "2026-09-01", None, MDA_FUTURE),
        ("0000000001-26-000050", "10-K/A", "2026-04-01", None, MDA_CURRENT),
    ]
    for accession, form, filed, accepted, text in filings:
        dest = tmp_path / "filings" / f"{accession}.txt"
        upsert_filing(
            session,
            {
                "accession": accession,
                "cik": "0000000001",
                "ticker": "AAA",
                "form": form,
                "filing_date": filed,
                "accepted_at": accepted,
                "text_path": _write_10k(dest, text),
                "parse_status": "ok",
            },
        )
    session.commit()
    return session


def test_latest_periodic_uses_as_of_originals_not_future_or_amendment(tmp_path: Path) -> None:
    session = _seed_periodics(tmp_path)
    result = process_changes(
        session,
        skill_dir=tmp_path,
        tickers=["AAA"],
        as_of="2026-06-01",
        use_llm=False,
    )
    assert result["processed"] >= 1
    diffs = session.query(FiSectionDiff).all()
    diff_accessions = {row.accession for row in diffs}
    assert "0000000001-26-000001" in diff_accessions
    assert "0000000001-26-000099" not in diff_accessions
    future = session.get(FiFiling, "0000000001-26-000099")
    assert future is not None
    assert future.processed_at is None
    session.close()


def test_malformed_as_of_fails_closed(tmp_path: Path) -> None:
    session = _seed_periodics(tmp_path)
    result = process_changes(
        session,
        skill_dir=tmp_path,
        tickers=["AAA"],
        as_of="not-a-date",
        use_llm=False,
    )
    assert result["processed"] == 0
    assert result["as_of_valid"] is False
    assert result["reason"] == "malformed_as_of"
    assert session.query(FiSectionDiff).count() == 0
    session.close()


def test_missing_date_row_is_not_processed(tmp_path: Path) -> None:
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    upsert_company(session, {"cik": "0000000001", "ticker": "AAA", "name": "Alpha"})
    dest = tmp_path / "filings" / "missing.txt"
    upsert_filing(
        session,
        {
            "accession": "0000000001-26-000010",
            "cik": "0000000001",
            "ticker": "AAA",
            "form": "8-K",
            "filing_date": "",
            "text_path": _write_10k(dest, "Item 8.01 Other events. The company announced a buyback."),
            "parse_status": "ok",
        },
    )
    session.commit()
    result = process_changes(
        session,
        skill_dir=tmp_path,
        tickers=["AAA"],
        as_of="2026-12-28",
        use_llm=False,
    )
    row = session.get(FiFiling, "0000000001-26-000010")
    assert row is not None
    assert row.processed_at is None
    assert result["processed"] == 0
    session.close()
