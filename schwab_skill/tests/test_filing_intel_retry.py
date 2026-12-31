"""Targeted periodic-filing summary recovery: fixtures only."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import select

from core.filing_intel.brief import brief_watermark, preview_brief, set_brief_baseline
from core.filing_intel.changes import (
    MAX_SUMMARY_RETRY_ATTEMPTS,
    _events_from_summary,
    retry_summaries,
    summary_event_counts,
)
from core.filing_intel.llm import deterministic_change_summary, reset_budget
from core.filing_intel.settings import sha256_text
from core.filing_intel.store import make_session, seed_watchlist
from webapp.models import FiEvent, FiFiling, FiLlmCache, FiSectionDiff

ADDED = ["Board authorized a repurchase of $50 million.", "Cash increased to $120 million."]
STAMP = datetime(2026, 12, 29, 15, 0, tzinfo=timezone.utc)
MARK = datetime(2026, 12, 29, 16, 39, tzinfo=timezone.utc)


@pytest.fixture
def recovery_db(tmp_path, monkeypatch):
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "FILING_INTEL_LLM_NIGHTLY_USD", "FILING_INTEL_LLM_MAX_CALLS")
    monkeypatch.setenv("FILING_INTEL_LLM_ENABLED", "true")
    reset_budget()
    db_url = f"sqlite:///{tmp_path / 'fi-retry.db'}"
    return db_url, make_session(db_url)


def _fallback(session, *, accession="0000123456-26-000001", ticker="PLAB", stamp=STAMP):
    filing = FiFiling(
        accession=accession,
        ticker=ticker,
        cik="0000123456",
        form="10-K",
        filing_date="2026-12-29",
        processed_at=stamp,
        processing_version="2",
    )
    diff = FiSectionDiff(
        accession=accession,
        prior_accession="0000123456-25-000001",
        section_key="mda",
        added_json=ADDED,
        removed_json=[],
        diff_sha256=sha256_text("\n".join(ADDED)),
        change_ratio=0.3,
    )
    payload = _events_from_summary(
        filing,
        "mda",
        ADDED,
        [],
        deterministic_change_summary(ADDED, [], change_ratio=0.3),
    )[0]
    row = FiEvent(**payload, created_at=stamp)
    session.add_all([filing, diff, row])
    session.commit()
    return row


def _caller(system, user):
    return (
        json.dumps(
            {
                "changes": [
                    {
                        "change_type": "buyback",
                        "direction": "bullish",
                        "severity": 3,
                        "summary": "New capital-return capacity.",
                        "evidence": ADDED[0],
                    },
                    {
                        "change_type": "liquidity_strengthened",
                        "direction": "bullish",
                        "severity": 3,
                        "summary": "Cash balance improved.",
                        "evidence": ADDED[1],
                    },
                ],
                "section_summary": "Capital return and cash.",
            }
        ),
        100,
        30,
    )


def _events(session):
    return list(session.scalars(select(FiEvent).order_by(FiEvent.id)))


def test_retry_dry_run_and_two_changes_preserve_identity_and_brief(recovery_db, tmp_path: Path) -> None:
    _, session = recovery_db
    seed_watchlist(session)
    row = _fallback(session)
    original_id, original_key, original_created = row.id, row.event_key, row.created_at
    set_brief_baseline(session, now=MARK, brief_date="2026-12-29")

    def forbidden(*args):
        raise AssertionError("dry-run must not invoke caller")

    dry = retry_summaries(session, skill_dir=tmp_path, dry_run=True, llm_caller=forbidden)
    assert dry["retry_candidates"] == 1 and dry["retry_attempted"] == 0
    assert dry["fallback_count"] == 1
    assert not session.scalars(select(FiLlmCache)).all()
    assert _events(session)[0].summary == ADDED[0]
    result = retry_summaries(session, skill_dir=tmp_path, llm_caller=_caller)
    assert result["retry_upgraded"] == 1
    assert result["fallback_count"] == 0 and result["ai_event_count"] == 2
    rows = _events(session)
    assert [event.summary for event in rows] == ["New capital-return capacity.", "Cash balance improved."]
    assert all(
        event.llm_used and event.created_at == original_created and event.event_date == "2026-12-29" for event in rows
    )
    assert rows[0].id == original_id and rows[0].event_key == original_key
    assert brief_watermark(session) == MARK
    preview = preview_brief(session, "2026-12-30", {}, now=datetime(2026, 12, 30, 14, tzinfo=timezone.utc))
    assert not preview["would_post"]
    assert preview["event_ids"] == []
    again = retry_summaries(session, skill_dir=tmp_path, llm_caller=forbidden)
    assert again["retry_attempted"] == 0 and len(_events(session)) == 2


def test_retry_changes_primary_key_semantics_and_does_not_rewrite_good_ai(recovery_db, tmp_path: Path) -> None:
    _, session = recovery_db
    placeholder = _fallback(session)
    initial_id, initial_key = placeholder.id, placeholder.event_key
    filing = session.get(FiFiling, placeholder.accession)
    assert filing is not None
    payload = _events_from_summary(
        filing,
        "mda",
        ADDED,
        [],
        {
            "llm_used": True,
            "changes": [
                {
                    "change_type": "liquidity_strengthened",
                    "summary": "Existing independently good summary.",
                    "evidence": ADDED[1],
                    "direction": "bullish",
                    "severity": 3,
                },
            ],
        },
    )[0]
    session.add(FiEvent(**payload, created_at=STAMP))
    session.commit()

    def caller(system, user):
        return (
            json.dumps(
                {
                    "changes": [
                        {
                            "change_type": "other",
                            "summary": "A different capital-return interpretation.",
                            "evidence": ADDED[0],
                            "direction": "neutral",
                            "severity": 3,
                        },
                        {
                            "change_type": "liquidity_strengthened",
                            "summary": "Do not overwrite existing.",
                            "evidence": ADDED[1],
                            "direction": "bullish",
                            "severity": 3,
                        },
                    ]
                }
            ),
            100,
            25,
        )

    result = retry_summaries(session, skill_dir=tmp_path, llm_caller=caller)
    assert result["retry_upgraded"] == 1 and result["ai_event_count"] == 2
    rows = _events(session)
    assert rows[0].id == initial_id and rows[0].event_key == initial_key
    assert rows[0].summary == "A different capital-return interpretation."
    assert rows[1].summary == "Existing independently good summary."


def test_retries_persist_across_sessions_on_failure(recovery_db, tmp_path: Path, monkeypatch) -> None:
    db_url, session = recovery_db
    row = _fallback(session)
    row_id = row.id
    state = {"calls": 0}

    def fail(**kwargs):
        state["calls"] += 1
        return {"llm_used": False, "reason": "llm_unreachable"}

    monkeypatch.setattr("core.filing_intel.changes._section_summary", fail)
    for _ in range(MAX_SUMMARY_RETRY_ATTEMPTS):
        result = retry_summaries(session, skill_dir=tmp_path)
        assert result["retry_failed"] == 1 and result["fallback_count"] == 1
        session.close()
        session = make_session(db_url)
    exhausted = retry_summaries(session, skill_dir=tmp_path)
    assert exhausted["retry_exhausted"] == 1 and exhausted["retry_attempted"] == 0
    assert state["calls"] == MAX_SUMMARY_RETRY_ATTEMPTS
    original = session.get(FiEvent, row_id)
    assert original is not None and original.summary == ADDED[0] and not original.llm_used


@pytest.mark.parametrize("reason", ["llm_cap_reached", "llm_unavailable", "llm_unavailable_or_unpriced"])
def test_deferred_retry_keeps_original_and_does_not_exhaust(recovery_db, tmp_path: Path, monkeypatch, reason) -> None:
    _, session = recovery_db
    _fallback(session)
    with monkeypatch.context() as m:
        m.setattr("core.filing_intel.changes._section_summary", lambda **kwargs: {"llm_used": False, "reason": reason})
        for _ in range(MAX_SUMMARY_RETRY_ATTEMPTS + 1):
            result = retry_summaries(session, skill_dir=tmp_path)
            assert result["retry_deferred"] == 1 and result["fallback_count"] == 1
    result = retry_summaries(session, skill_dir=tmp_path, llm_caller=_caller)
    assert result["retry_exhausted"] == 0 and result["retry_upgraded"] == 1


def test_retry_skips_new_fallback_and_prioritizes_bench(recovery_db, tmp_path: Path) -> None:
    _, session = recovery_db
    _fallback(session, accession="0000123456-26-000002", ticker="OTHER")
    _fallback(session, accession="0000123456-26-000003", ticker="NTCT")
    _fallback(
        session,
        accession="0000123456-26-000004",
        ticker="KLIC",
        stamp=datetime(2026, 12, 29, 17, 0, tzinfo=timezone.utc),
    )
    result = retry_summaries(session, skill_dir=tmp_path, before=MARK, limit=1, llm_caller=_caller)
    assert result["retry_candidates"] == 2 and result["retry_upgraded"] == 1
    assert {event.ticker for event in _events(session) if event.llm_used} == {"NTCT"}
    assert summary_event_counts(session) == {"fallback_count": 2, "ai_event_count": 2}


def test_retry_keeps_unverified_ai_quote_but_tags_it(recovery_db, tmp_path: Path, monkeypatch) -> None:
    """Dot policy: an AI summary whose quote is not verbatim stays AI, tagged unverified."""
    _, session = recovery_db
    _fallback(session)
    with monkeypatch.context() as m:
        m.setattr(
            "core.filing_intel.changes._section_summary",
            lambda **kwargs: {
                "llm_used": True,
                "changes": [{"summary": "Unproven assertion.", "evidence": "invented"}],
            },
        )
        result = retry_summaries(session, skill_dir=tmp_path)
    assert result["retry_upgraded"] == 1 and result["fallback_count"] == 0
    rows = _events(session)
    assert len(rows) == 1 and rows[0].llm_used
    assert "evidence_unverified" in (rows[0].tags_json or [])


def test_retry_rejects_ambiguous_diff(recovery_db, tmp_path: Path) -> None:
    _, session = recovery_db
    row = _fallback(session)
    changed = [ADDED[0], "A different comparable section."]
    session.add(
        FiSectionDiff(
            accession=row.accession,
            prior_accession="0000123456-24-000001",
            section_key="mda",
            added_json=changed,
            removed_json=[],
            diff_sha256=sha256_text("\n".join(changed)),
        )
    )
    session.commit()
    result = retry_summaries(session, skill_dir=tmp_path, llm_caller=_caller)
    assert result["retry_unmatched"] == 1 and result["retry_attempted"] == 0
    assert row.summary == ADDED[0] and not row.llm_used
