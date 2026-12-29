"""Section-diff events, LLM fallback, and incremental nightly processing."""

from __future__ import annotations

import json
from pathlib import Path

from filing_intel_support import FIXTURES

from core.filing_intel.changes import PROCESSING_VERSION, process_changes
from core.filing_intel.pipeline import seed_from_fixtures
from core.filing_intel.settings import cache_root
from core.filing_intel.store import make_session, upsert_filing
from webapp.models import FiEvent, FiFiling, FiLlmCache, FiSectionDiff

SKILL = Path(__file__).resolve().parents[1]


def _seed(tmp_path: Path, tickers: list[str] | None = None):
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    seed_from_fixtures(session, FIXTURES, skill_dir=SKILL, as_of="2026-12-28", tickers=tickers or ["PLAB"])
    return session


def _plant_prior_10k(session, tmp_path: Path) -> None:
    current = session.get(FiFiling, "0001140361-26-048501")
    assert current is not None and current.text_path
    text = Path(current.text_path).read_text(encoding="utf-8")
    prior_text = text.replace(
        "Liquidity and Capital Resources", "Liquidity and Capital Resources\nCash declined versus last year."
    )
    dest = cache_root(SKILL) / "filings" / current.cik / "0001140361-25-045801.txt"
    dest.parent.mkdir(parents=True, exist_ok=True)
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


def test_section_diffs_become_events_without_llm(tmp_path: Path) -> None:
    session = _seed(tmp_path)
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


def test_llm_caller_summarizes_and_caches_section_diffs(tmp_path: Path) -> None:
    session = _seed(tmp_path)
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


def test_incremental_nightly_skips_processed_and_old_filings(tmp_path: Path) -> None:
    session = _seed(tmp_path)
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
