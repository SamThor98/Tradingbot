"""Section-diff events, LLM fallback, and incremental nightly processing."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from filing_intel_support import SKILL, open_seeded_copy, seeded_template

from core.filing_intel.changes import PROCESSING_VERSION, process_changes
from core.filing_intel.store import upsert_filing
from webapp.models import FiEvent, FiFiling, FiLlmCache, FiSectionDiff


@pytest.fixture(scope="module")
def seeded(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    with seeded_template(tmp_path_factory.mktemp("filing_intel"), ["PLAB"]) as template:
        yield template


def _plant_prior_10k(session, tmp_path: Path) -> None:
    current = session.get(FiFiling, "0001140361-26-048501")
    assert current is not None and current.text_path
    text = Path(current.text_path).read_text(encoding="utf-8")
    prior_text = text.replace(
        "Liquidity and Capital Resources", "Liquidity and Capital Resources\nCash declined versus last year."
    )
    dest = Path(current.text_path).with_name("0001140361-25-045801.txt")
    dest.write_text(prior_text, encoding="utf-8")
    upsert_filing(
        session,
        {
            "accession": "0001140361-25-045801",
            "cik": current.cik,
            "ticker": "PLAB",
            "form": "10-K",
            "filing_date": "2025-12-17",
            "text_path": str(dest),
            "parse_status": "ok",
        },
    )
    session.commit()


def test_section_diffs_become_events_without_llm(seeded: Path, tmp_path: Path) -> None:
    session = open_seeded_copy(seeded, tmp_path / "fi.db")
    _plant_prior_10k(session, tmp_path)
    result = process_changes(session, skill_dir=SKILL, tickers=["PLAB"], as_of="2026-12-28", use_llm=True)
    diffs = session.query(FiSectionDiff).all()
    changed = [row for row in diffs if (row.added_json or row.removed_json)]
    diff_events = session.query(FiEvent).filter(FiEvent.source == "diff").all()
    assert changed
    assert diff_events
    assert result["events"] >= len(diff_events)
    assert all(event.severity >= 1 and event.evidence for event in diff_events)
    session.close()


def test_llm_caller_summarizes_and_caches_section_diffs(seeded: Path, tmp_path: Path) -> None:
    session = open_seeded_copy(seeded, tmp_path / "fi.db")
    _plant_prior_10k(session, tmp_path)
    calls = {"n": 0}

    def caller(system, user, max_tokens=700):
        calls["n"] += 1
        quote = next(
            (line.strip()[:120] for line in user.splitlines() if len(line.strip()) > 40), "Section text changed."
        )
        payload = {
            "changes": [
                {
                    "change_type": "other",
                    "direction": "neutral",
                    "severity": 3,
                    "summary": "Section text changed versus the prior comparable filing.",
                    "evidence": quote,
                }
            ],
            "section_summary": "changed",
        }
        return json.dumps(payload), 12, 8

    first = process_changes(
        session,
        skill_dir=SKILL,
        tickers=["PLAB"],
        as_of="2026-12-28",
        use_llm=True,
        llm_caller=caller,
    )
    assert calls["n"] >= 1
    assert first["llm_calls"] >= 1
    assert session.query(FiLlmCache).count() >= 1
    assert session.query(FiEvent).filter(FiEvent.source == "diff", FiEvent.llm_used.is_(True)).count() >= 1
    second = process_changes(
        session,
        skill_dir=SKILL,
        tickers=["PLAB"],
        as_of="2026-12-28",
        use_llm=True,
        llm_caller=caller,
    )
    assert second["processed"] == 0
    assert second["skipped"] >= 1
    session.close()


def test_incremental_nightly_skips_processed_and_old_filings(seeded: Path, tmp_path: Path) -> None:
    session = open_seeded_copy(seeded, tmp_path / "fi.db")
    first = process_changes(session, skill_dir=SKILL, tickers=["PLAB"], as_of="2026-12-28", use_llm=False)
    assert first["processed"] >= 1
    assert session.query(FiEvent).filter(FiEvent.source == "8k", FiEvent.event_date < "2023-12-28").count() == 0
    processed_rows = session.query(FiFiling).filter(FiFiling.processed_at.isnot(None)).count()
    assert processed_rows >= first["processed"]
    assert all(
        row.processing_version == PROCESSING_VERSION
        for row in session.query(FiFiling).filter(FiFiling.ticker == "PLAB").all()
        if row.processed_at is not None
    )
    second = process_changes(session, skill_dir=SKILL, tickers=["PLAB"], as_of="2026-12-28", use_llm=False)
    assert second["processed"] == 0
    full = process_changes(session, skill_dir=SKILL, tickers=["PLAB"], as_of="2026-12-28", use_llm=False, full=True)
    assert full["processed"] > second["processed"]
    old_8k = session.query(FiEvent).filter(FiEvent.source == "8k", FiEvent.event_date < "2023-12-28").count()
    # Incremental window is 3 years; --full recreates older 8-K events.
    assert old_8k >= 1
    session.close()
