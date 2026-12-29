"""LLM cache, cap, invalid JSON, and evidence checks."""

from __future__ import annotations

from core.filing_intel.llm import (
    cache_key,
    complete_json,
    evidence_verified,
    parse_json_object,
    reset_budget,
)
from core.filing_intel.store import make_session


def test_cache_key_stable() -> None:
    a = cache_key("fi-change-v1", "m", "acc", "mda", "abc")
    b = cache_key("fi-change-v1", "m", "acc", "mda", "abc")
    c = cache_key("fi-change-v2", "m", "acc", "mda", "abc")
    assert a == b
    assert a != c


def test_invalid_json_and_evidence() -> None:
    assert parse_json_object("not json") is None
    assert parse_json_object('```json\n{"changes": []}\n```') == {"changes": []}
    assert evidence_verified(
        "repurchase of up to an additional $50 million",
        "Board authorized repurchase of up to an additional $50 million of stock",
    )
    assert not evidence_verified("invented quote", "actual passage")


def test_unpriced_llm_uses_default_prices_and_calls_model(tmp_path, monkeypatch) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "FILING_INTEL_LLM_PRICE_IN_PER_M", "FILING_INTEL_LLM_PRICE_OUT_PER_M")
    reset_budget()
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    calls = {"n": 0}

    def caller(system, user, max_tokens=700):
        calls["n"] += 1
        return '{"changes": [], "section_summary": "ok"}', 10, 4

    result = complete_json(
        session=session,
        kind="change",
        prompt_version="fi-change-v1",
        accession="a",
        section_key="mda",
        diff_sha256="d",
        system="s",
        user="u",
        passages="p",
        caller=caller,
    )
    assert result["llm_used"] is True
    assert calls["n"] == 1
    assert result["cost_usd"] > 0


def test_unavailable_llm_keeps_deterministic_changes(tmp_path, monkeypatch) -> None:
    from core.filing_intel.llm import reset_run_stats

    monkeypatch.setattr(
        "core.llm_endpoint.resolve_llm_endpoint", lambda: type("E", (), {"api_key": "", "model": "x"})()
    )
    reset_budget()
    reset_run_stats()
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    result = complete_json(
        session=session,
        kind="change",
        prompt_version="fi-change-v1",
        accession="a",
        section_key="mda",
        diff_sha256="d",
        system="s",
        user="u",
        passages="Board authorized a repurchase of $50 million.",
        fallback_added=["Board authorized a repurchase of $50 million."],
        fallback_removed=[],
        change_ratio=0.2,
    )
    assert result["llm_used"] is False
    assert result["changes"]
    assert "repurchase" in result["changes"][0]["evidence"].lower()
    session.close()
