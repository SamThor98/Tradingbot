"""Offline coverage for Dec 31 summary-retry failures, drain order, and caps."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from sqlalchemy import select

from core.filing_intel.changes import (
    _MAX_PROMPT_PASSAGE_BUDGET,
    _events_from_summary,
    change_user_prompt,
    compact_change_passages,
    retry_summaries,
)
from core.filing_intel.llm import (
    _MAX_NIGHTLY_CALLS,
    _MAX_NIGHTLY_USD,
    complete_json,
    evidence_verified,
    parse_json_object,
    reset_budget,
    reset_run_stats,
)
from core.filing_intel.settings import sha256_text
from core.filing_intel.store import make_session, seed_watchlist
from webapp.models import FiEvent, FiFiling, FiLlmCache, FiSectionDiff

ADDED = ["Board authorized a repurchase of $50 million.", "Cash increased to $120 million."]
STAMP = datetime(2026, 12, 29, 15, 0, tzinfo=timezone.utc)
PASSAGE = ADDED[0]


@pytest.fixture
def recovery_db(tmp_path, monkeypatch):
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(
        monkeypatch,
        "FILING_INTEL_LLM_NIGHTLY_USD",
        "FILING_INTEL_LLM_MAX_CALLS",
        "FILING_INTEL_LLM_PRICE_IN_PER_M",
        "FILING_INTEL_LLM_PRICE_OUT_PER_M",
    )
    monkeypatch.setenv("FILING_INTEL_LLM_ENABLED", "true")
    reset_budget()
    reset_run_stats()
    db_url = f"sqlite:///{tmp_path / 'fi-rel.db'}"
    return db_url, make_session(db_url)


def _fallback(
    session,
    *,
    accession: str,
    ticker: str,
    filing_date: str = "2026-12-29",
    added: list[str] | None = None,
    removed: list[str] | None = None,
    section_key: str = "mda",
    stamp: datetime = STAMP,
):
    added = list(ADDED if added is None else added)
    removed = list([] if removed is None else removed)
    filing = FiFiling(
        accession=accession,
        ticker=ticker,
        cik="0000123456",
        form="10-Q",
        filing_date=filing_date,
        processed_at=stamp,
        processing_version="2",
    )
    diff = FiSectionDiff(
        accession=accession,
        prior_accession="0000123456-25-000001",
        section_key=section_key,
        added_json=added,
        removed_json=removed,
        diff_sha256=sha256_text("\n".join(added + removed)),
        change_ratio=0.3,
    )
    from core.filing_intel.llm import deterministic_change_summary

    payload = _events_from_summary(
        filing,
        section_key,
        added,
        removed,
        deterministic_change_summary(added, removed, change_ratio=0.3),
    )[0]
    session.add_all([filing, diff, FiEvent(**payload, created_at=stamp)])
    session.commit()
    return payload


def _ai_reply(evidence: str = PASSAGE) -> tuple[str, int, int]:
    return (
        json.dumps(
            {
                "changes": [
                    {
                        "change_type": "buyback",
                        "direction": "bullish",
                        "severity": 3,
                        "summary": "New capital-return capacity.",
                        "evidence": evidence,
                    }
                ],
                "section_summary": "Capital return.",
            }
        ),
        80,
        40,
    )


def test_parse_json_recovers_fences_prose_commas_arrays_and_truncation() -> None:
    assert parse_json_object('```json\n{"changes": []}\n```') == {"changes": []}
    wrapped = 'Here is the result:\n{"changes": [{"summary": "Buyback", "evidence": "x"}]}\nThanks.'
    parsed = parse_json_object(wrapped)
    assert parsed is not None and parsed["changes"][0]["summary"] == "Buyback"
    trailing = '{"changes": [{"summary": "Cash rose", "evidence": "Cash increased",}],}'
    parsed = parse_json_object(trailing)
    assert parsed is not None and parsed["changes"][0]["summary"] == "Cash rose"
    array = '[{"change_type": "buyback", "summary": "Repurchase authorized", "evidence": "repurchase"}]'
    parsed = parse_json_object(array)
    assert parsed is not None and parsed["changes"][0]["summary"] == "Repurchase authorized"
    truncated = (
        '{"changes": [{"change_type": "buyback", "summary": "New program", "evidence": "Board authorized a repurchase"'
    )
    parsed = parse_json_object(truncated)
    assert parsed is not None and parsed["changes"][0]["summary"] == "New program"
    prose_braces = 'Use {ticker} then {"changes": [{"summary": "Buyback", "evidence": "x"}]}'
    parsed = parse_json_object(prose_braces)
    assert parsed is not None and parsed["changes"][0]["summary"] == "Buyback"
    comma_in_string = '{"changes": [{"summary": "Cash rose,}", "evidence": "x",}],}'
    parsed = parse_json_object(comma_in_string)
    assert parsed is not None and parsed["changes"][0]["summary"] == "Cash rose,}"
    assert parse_json_object("not json") is None
    assert _MAX_NIGHTLY_USD == 1.0
    assert _MAX_NIGHTLY_CALLS == 400


def test_compact_prompt_bounds_dec31_sized_mda_diffs() -> None:
    added = [("Revenue discussion paragraph %s. " % idx) + ("word " * 280) for idx in range(40)]
    removed = [("Prior revenue paragraph %s. " % idx) + ("word " * 280) for idx in range(40)]
    clipped_added, clipped_removed, omitted = compact_change_passages(added, removed)
    prompt = change_user_prompt("NTCT", "mda", added, removed)
    assert omitted > 0
    assert clipped_added and clipped_removed
    assert sum(len(item) for item in clipped_added + clipped_removed) <= _MAX_PROMPT_PASSAGE_BUDGET
    assert len(prompt) < 7000
    assert "Omitted later passages:" in prompt
    assert added[0][:40] in prompt or clipped_added[0][:40] in prompt
    quote = clipped_added[0][:80]
    assert evidence_verified(quote, "\n".join(added + removed))


def test_truncated_or_prose_json_upgrades_without_a_second_call(recovery_db, tmp_path: Path) -> None:
    _, session = recovery_db
    _fallback(session, accession="0000123456-26-000011", ticker="PLAB")
    calls = {"n": 0}

    def caller(system, user):
        calls["n"] += 1
        body, pin, pout = _ai_reply()
        return "Sure.\n```json\n" + body[:-1], pin, pout

    result = retry_summaries(session, skill_dir=tmp_path, llm_caller=caller)
    assert calls["n"] == 1
    assert result["retry_upgraded"] == 1 and result["retry_failed"] == 0
    assert result["fallback_count"] == 0


def test_empty_changes_retries_once_then_upgrades(recovery_db, tmp_path: Path) -> None:
    _, session = recovery_db
    _fallback(session, accession="0000123456-26-000012", ticker="PEGA", section_key="controls")
    calls = {"n": 0}

    def caller(system, user):
        calls["n"] += 1
        if calls["n"] == 1:
            return '{"changes":[],"section_summary":"none"}', 40, 12
        assert "at least one change" in user
        return _ai_reply()

    result = retry_summaries(session, skill_dir=tmp_path, llm_caller=caller)
    assert calls["n"] == 2
    assert result["retry_upgraded"] == 1
    assert result["llm_calls"] == 2


def test_empty_passages_do_not_call_the_model(recovery_db, tmp_path: Path) -> None:
    _, session = recovery_db
    filing = FiFiling(
        accession="0000123456-26-000013",
        ticker="USLM",
        cik="0000123456",
        form="10-Q",
        filing_date="2026-12-29",
        processed_at=STAMP,
        processing_version="2",
    )
    session.add(filing)
    session.commit()

    def forbidden(*_args):
        raise AssertionError("empty passages must not invoke the model")

    from core.filing_intel.changes import _section_summary

    summary = _section_summary(
        session=session,
        filing=filing,
        section_key="mda",
        added=["   "],
        removed=[],
        diff_sha256="abc",
        skill_dir=tmp_path,
        use_llm=True,
        llm_caller=forbidden,
    )
    assert summary["reason"] == "empty_passages"
    assert summary["llm_used"] is False


def test_retry_prioritizes_bench_then_watchlist_then_recency(recovery_db, tmp_path: Path) -> None:
    _, session = recovery_db
    seed_watchlist(session)
    _fallback(session, accession="0000123456-26-000021", ticker="ITRI", filing_date="2026-12-20")
    _fallback(session, accession="0000123456-26-000022", ticker="BOOT", filing_date="2026-12-18")
    _fallback(session, accession="0000123456-26-000023", ticker="NTCT", filing_date="2026-11-05")
    _fallback(session, accession="0000123456-26-000024", ticker="KLIC", filing_date="2026-12-01")
    seen: list[str] = []

    def caller(system, user):
        for ticker in ("NTCT", "KLIC", "BOOT", "ITRI"):
            if f"Ticker {ticker} " in user:
                seen.append(ticker)
                break
        return _ai_reply()

    result = retry_summaries(session, skill_dir=tmp_path, llm_caller=caller)
    assert result["retry_upgraded"] == 4
    assert seen == ["KLIC", "NTCT", "BOOT", "ITRI"]


def test_retry_dry_run_is_read_only_and_makes_no_model_call(recovery_db, tmp_path: Path) -> None:
    db_url, session = recovery_db
    _fallback(session, accession="0000123456-26-000031", ticker="PLAB")
    session.close()
    from core.filing_intel.jobs import run_job

    def forbidden(*_args):
        raise AssertionError("dry-run must not invoke caller")

    dry = run_job(
        "retry-summaries",
        skill_dir=tmp_path,
        dry_run=True,
        db_url=db_url,
        force=True,
    )
    assert dry["status"] == "ok" and dry["dry_run"] is True and dry["writes"] is False
    assert dry["retry_candidates"] == 1 and dry["retry_attempted"] == 0
    session = make_session(db_url)
    assert session.scalars(select(FiLlmCache)).all() == []
    assert session.scalars(select(FiEvent).where(FiEvent.llm_used.is_(False))).first() is not None
    session.close()
    dry_direct = retry_summaries(make_session(db_url), skill_dir=tmp_path, dry_run=True, llm_caller=forbidden)
    assert dry_direct["retry_attempted"] == 0


def test_nightly_dollar_cap_stops_retry_before_overspend(recovery_db, tmp_path: Path, monkeypatch) -> None:
    _, session = recovery_db
    monkeypatch.setattr("core.filing_intel.llm.get_filing_intel_llm_nightly_usd", lambda *args: 0.062)
    monkeypatch.setattr("core.filing_intel.llm.token_prices", lambda *args: (10.0, 30.0))
    _fallback(session, accession="0000123456-26-000041", ticker="PLAB")
    _fallback(session, accession="0000123456-26-000042", ticker="NTCT")
    calls = {"n": 0}

    def caller(system, user):
        calls["n"] += 1
        return _ai_reply()

    result = retry_summaries(session, skill_dir=tmp_path, llm_caller=caller)
    assert calls["n"] == 1
    assert result["retry_upgraded"] == 1
    assert result["retry_deferred"] == 1
    assert result["retry_stopped"] == "llm_cap_reached"
    from core.filing_intel.llm import persistent_budget_state

    state = persistent_budget_state(session)
    assert state["usd"] <= 0.062 + 1e-9
    assert state["calls"] == 1


def test_nightly_call_cap_is_hard(recovery_db, tmp_path: Path, monkeypatch) -> None:
    _, session = recovery_db
    monkeypatch.setattr("core.filing_intel.llm.get_filing_intel_llm_max_calls", lambda *args: 1)
    _fallback(session, accession="0000123456-26-000051", ticker="PLAB")
    _fallback(session, accession="0000123456-26-000052", ticker="STAA")
    calls = {"n": 0}

    def caller(system, user):
        calls["n"] += 1
        return _ai_reply()

    result = retry_summaries(session, skill_dir=tmp_path, llm_caller=caller)
    assert calls["n"] == 1
    assert result["retry_upgraded"] == 1
    assert result["retry_deferred"] == 1
    from core.filing_intel.llm import persistent_budget_state

    assert persistent_budget_state(session)["calls"] == 1


def test_complete_json_invalid_then_valid_uses_two_calls_inside_cap(tmp_path, monkeypatch) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "FILING_INTEL_LLM_PRICE_IN_PER_M", "FILING_INTEL_LLM_PRICE_OUT_PER_M")
    monkeypatch.setenv("FILING_INTEL_LLM_ENABLED", "true")
    reset_budget()
    reset_run_stats()
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    responses = iter([("not-json", 10, 5), _ai_reply()])

    result = complete_json(
        session=session,
        kind="change",
        prompt_version="fi-change-v1",
        accession="a",
        section_key="mda",
        diff_sha256="d",
        system="s",
        user=PASSAGE,
        passages=PASSAGE,
        caller=lambda *_: next(responses),
        fallback_added=[PASSAGE],
        fallback_removed=[],
        model_name="fixture-model",
    )
    assert result["llm_used"] is True
    assert result["attempts"] == 2
    session.close()


def test_merge_retry_pass_sums_attempts_without_recounting_exhausted() -> None:
    from core.filing_intel.jobs import _merge_retry_pass

    base = {
        "retry_attempted": 100,
        "retry_upgraded": 90,
        "retry_failed": 10,
        "retry_exhausted": 5,
        "retry_deferred": 0,
        "retry_busy": 0,
        "retry_unmatched": 2,
        "llm_calls": 12,
        "llm_cache_hits": 1,
        "llm_cost_usd": 0.2,
        "retry_fail_reasons": {"invalid_json": 8, "empty_passages": 2},
        "retry_fail_class": {"transient": 8, "permanent": 2},
        "fallback_count": 20,
        "ai_event_count": 90,
        "retry_candidates": 20,
        "retry_stopped": None,
    }
    follow = {
        "retry_attempted": 20,
        "retry_upgraded": 18,
        "retry_failed": 2,
        "retry_exhausted": 5,
        "retry_deferred": 0,
        "retry_busy": 0,
        "retry_unmatched": 2,
        "llm_calls": 3,
        "llm_cache_hits": 0,
        "llm_cost_usd": 0.05,
        "retry_fail_reasons": {"invalid_json": 2},
        "retry_fail_class": {"transient": 2, "permanent": 0},
        "fallback_count": 2,
        "ai_event_count": 108,
        "retry_candidates": 2,
        "retry_stopped": None,
    }
    _merge_retry_pass(base, follow)
    assert base["retry_attempted"] == 120
    assert base["retry_upgraded"] == 108
    assert base["retry_failed"] == 12
    assert base["retry_exhausted"] == 5
    assert base["retry_unmatched"] == 2
    assert base["llm_calls"] == 15
    assert base["llm_cost_usd"] == pytest.approx(0.25)
    assert base["retry_fail_reasons"] == {"invalid_json": 10, "empty_passages": 2}
    assert base["retry_fail_class"] == {"transient": 10, "permanent": 2}
    assert base["fallback_count"] == 2
    assert base["retry_candidates"] == 2
