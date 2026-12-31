"""Persistent Filing Intelligence accounting and cache recovery regressions (offline)."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from core.filing_intel import llm
from core.filing_intel.store import make_session
from webapp.models import FiLlmCache, FiRun

PASSAGE = "Board authorized a repurchase of $50 million."
AI_JSON = json.dumps(
    {
        "changes": [{"change_type": "buyback", "summary": "Expanded capital return.", "evidence": PASSAGE}],
        "section_summary": "Repurchase policy changed.",
    }
)


@pytest.fixture(autouse=True)
def _offline_model(monkeypatch):
    monkeypatch.setattr(llm, "get_filing_intel_llm_enabled", lambda *args: True)
    monkeypatch.setattr(llm, "get_filing_intel_llm_nightly_usd", lambda *args: 1.0)
    monkeypatch.setattr(llm, "get_filing_intel_llm_max_calls", lambda *args: 400)
    monkeypatch.setattr(llm, "token_prices", lambda *args: (10.0, 30.0))
    monkeypatch.setattr(llm, "_resolved_model_name", lambda: "fixture-model")

    def blocked(*args, **kwargs):
        raise AssertionError("live model must not be called")

    monkeypatch.setattr(llm, "_call_llm", blocked)
    llm.reset_budget()
    llm.reset_run_stats()


def _complete(session, caller, *, accession="a"):
    return llm.complete_json(
        session=session,
        kind="change",
        prompt_version=llm.CHANGE_PROMPT_VERSION,
        accession=accession,
        section_key="mda",
        diff_sha256="d",
        system="Summarize material changes.",
        user=PASSAGE,
        passages=PASSAGE,
        fallback_added=[PASSAGE],
        caller=caller,
        model_name="fixture-model",
    )


def _success(*args):
    return AI_JSON, 10, 5


def _cached_result_rows(session):
    return list(session.scalars(select(FiLlmCache).where(FiLlmCache.kind == "change")).all())


def test_invalid_json_retry_checks_shared_call_cap_before_provider(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "get_filing_intel_llm_max_calls", lambda *args: 1)
    url = f"sqlite:///{tmp_path / 'fi.db'}"
    attempts = []

    def invalid(*args):
        attempts.append(1)
        return "not json", 10, 5

    with make_session(url) as session:
        result = _complete(session, invalid)
        assert result["llm_used"] is False
        assert result["reason"] == "llm_cap_reached"
        assert result["attempts"] == 1
        assert llm.run_stats()["calls"] == 1
        assert _cached_result_rows(session) == []
    llm.reset_budget()  # A fresh process would have no in-memory budget either.
    with make_session(url) as reopened:
        state = llm.persistent_budget_state(reopened)
        assert state["calls"] == 1
        assert state["usd"] == pytest.approx(0.00025)
        result = _complete(reopened, invalid, accession="b")
        assert result["attempts"] == 0
    assert len(attempts) == 1


def test_unknown_charge_retains_reservation_and_blocks_next_attempt(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "get_filing_intel_llm_nightly_usd", lambda *args: 0.1)
    url = f"sqlite:///{tmp_path / 'fi.db'}"
    attempts = []

    def failing(*args):
        attempts.append(1)
        raise TimeoutError("fixture timeout")

    with make_session(url) as session:
        result = _complete(session, failing)
        assert result["reason"] == "llm_unreachable"
        assert result["attempts"] == 1
        assert result["changes"][0]["summary"] == PASSAGE
        assert result["cost_usd"] == pytest.approx(0.061)
    with make_session(url) as session:
        assert llm.persistent_budget_state(session)["usd"] == pytest.approx(0.061)
        assert _complete(session, failing, accession="b")["reason"] == "llm_cap_reached"
    assert len(attempts) == 1


def test_json_retry_counts_both_attempts_and_cache_hit_is_free(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'fi.db'}"
    responses = iter([("invalid", 10, 5), (AI_JSON, 20, 10)])
    with make_session(url) as session:
        result = _complete(session, lambda *_: next(responses))
        assert result["llm_used"] is True
        assert result["attempts"] == 2
        assert result["cost_usd"] == pytest.approx(0.00075)
        assert llm.run_stats()["calls"] == 2
        assert llm.persistent_budget_state(session)["calls"] == 2
    monkeypatch.setattr(llm, "get_filing_intel_llm_max_calls", lambda *_: 0)
    with make_session(url) as session:
        result = _complete(session, lambda *_: pytest.fail("cached summary must be free"))
        assert result["cache_hit"] is True
        assert result["attempts"] == 0
        assert result["cost_usd"] == 0
        assert llm.persistent_budget_state(session)["calls"] == 2


@pytest.mark.parametrize("mislabeled", [False, True])
def test_cached_fallback_never_blocks_recovery(tmp_path, mislabeled):
    with make_session(f"sqlite:///{tmp_path / 'fi.db'}") as session:
        key = llm.cache_key(llm.CHANGE_PROMPT_VERSION, "fixture-model", "a", "mda", "d")
        fallback = llm.deterministic_change_summary([PASSAGE], [])
        fallback["llm_used"] = mislabeled  # Old empty-LLM response bug.
        session.add(FiLlmCache(cache_key=key, kind="change", response_json=fallback))
        session.commit()
        assert _complete(session, _success)["llm_used"] is True
        assert session.get(FiLlmCache, key).response_json["changes"][0]["summary"] == "Expanded capital return."


def test_empty_model_response_is_not_a_successful_summary_or_cached(tmp_path):
    with make_session(f"sqlite:///{tmp_path / 'fi.db'}") as session:
        result = _complete(session, lambda *_: ('{"changes":[],"section_summary":"empty"}', 10, 5))
        assert result["reason"] == "llm_empty_changes"
        assert result["llm_used"] is False
        assert _cached_result_rows(session) == []
        assert _complete(session, _success)["llm_used"] is True


def test_concurrent_independent_connections_cannot_oversubscribe_call_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "get_filing_intel_llm_max_calls", lambda *args: 1)
    url = f"sqlite:///{tmp_path / 'fi.db'}"
    make_session(url).close()
    barrier = Barrier(2)

    def invoke(accession):
        engine = create_engine(url)
        try:
            with Session(engine, autoflush=False) as session:
                barrier.wait(timeout=10)
                return _complete(session, _success, accession=accession)
        finally:
            engine.dispose()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(invoke, ["a", "b"]))
    assert sum(result["llm_used"] is True for result in results) == 1
    with make_session(url) as session:
        assert llm.persistent_budget_state(session)["calls"] == 1


def test_same_day_legacy_run_usage_and_hard_caps_survive_deployment(tmp_path, monkeypatch):
    monkeypatch.setattr(llm, "get_filing_intel_llm_max_calls", lambda *_: 900)
    monkeypatch.setattr(llm, "get_filing_intel_llm_nightly_usd", lambda *_: 5.0)
    now = datetime.now(timezone.utc)
    with make_session(f"sqlite:///{tmp_path / 'fi.db'}") as session:
        session.add(FiRun(job="nightly", started_at=now, llm_calls=399, llm_cost_usd=0.9))
        session.commit()
        assert llm.persistent_budget_state(session, now=now) == {"calls": 399.0, "usd": 0.9}
        assert llm._reserve_persistent_budget(session, 0.2, now=now) is None
        assert llm._reserve_persistent_budget(session, 0.06, now=now) is not None
        assert llm._reserve_persistent_budget(session, 0.01, now=now) is None
        assert llm.persistent_budget_state(session, now=now)["calls"] == 400
        assert llm.persistent_budget_state(session, now=now + timedelta(days=1)) == {"calls": 0.0, "usd": 0.0}


@pytest.mark.parametrize("claim_verified", [False, True])
def test_unverified_cached_summary_does_not_block_grounded_retry(tmp_path, claim_verified):
    with make_session(f"sqlite:///{tmp_path / 'fi.db'}") as session:
        key = llm.cache_key(llm.CHANGE_PROMPT_VERSION, "fixture-model", "a", "mda", "d")
        unverified = {
            "llm_used": True,
            "changes": [
                {
                    "change_type": "buyback",
                    "summary": "Made up $100m.",
                    "evidence": "invented",
                    "evidence_verified": claim_verified,
                }
            ],
        }
        session.add(FiLlmCache(cache_key=key, kind="change", response_json=unverified))
        session.commit()

        # Dot policy: cached AI output is reused and re-verified against the
        # current passages; an ungrounded quote is kept but tagged unverified.
        def forbidden(*args, **kwargs):
            raise AssertionError("usable cached AI summary must not call the model")

        result = _complete(session, forbidden)
        assert result["cache_hit"] is True
        assert result["changes"][0]["summary"] == "Made up $100m."
        assert result["changes"][0]["evidence_verified"] is False
        assert "evidence_unverified" in result["changes"][0]["tags"]
