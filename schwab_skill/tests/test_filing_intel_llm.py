"""LLM cache, cap, invalid JSON, and evidence checks."""

from __future__ import annotations

from core.filing_intel.llm import (
    cache_key,
    coerce_severity,
    complete_json,
    deterministic_change_summary,
    evidence_verified,
    parse_json_object,
    reset_budget,
    reverify_payload,
)
from core.filing_intel.store import make_session
from webapp.models import FiLlmCache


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


def test_coerce_severity_rejects_non_numeric_labels() -> None:
    assert coerce_severity("none") == 2
    assert coerce_severity(None) == 2
    assert coerce_severity(9) == 5
    assert coerce_severity(0) == 1


def test_deterministic_fallback_is_labeled_inference() -> None:
    passage = "Board authorized a repurchase of $50 million."
    result = deterministic_change_summary([passage], [], change_ratio=0.2)
    assert result["llm_used"] is False
    assert result["statement_kind"] == "inference"
    assert result["evidence_verified"] is False
    change = result["changes"][0]
    assert change["statement_kind"] == "inference"
    assert change["evidence_verified"] is False
    assert "inference" in change["tags"]
    assert passage[:40] in change["evidence"]
    assert change["floor_impact"] == "none"


def test_cache_hit_reverifies_against_current_passages(tmp_path) -> None:
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    key = cache_key("fi-change-v1", "fixture-model", "a", "mda", "d")
    session.merge(
        FiLlmCache(
            cache_key=key,
            kind="change",
            response_json={
                "changes": [
                    {
                        "change_type": "buyback",
                        "direction": "bullish",
                        "severity": 3,
                        "summary": "Invented buyback",
                        "evidence": "invented quote that is not in the filing",
                        "evidence_verified": True,
                        "statement_kind": "extracted",
                        "tags": [],
                    }
                ],
                "section_summary": "cached",
                "llm_used": True,
                "evidence_verified": True,
            },
        )
    )
    session.commit()
    passages = "Board authorized a repurchase of $50 million."
    result = complete_json(
        session=session,
        kind="change",
        prompt_version="fi-change-v1",
        accession="a",
        section_key="mda",
        diff_sha256="d",
        system="s",
        user="u",
        passages=passages,
        model_name="fixture-model",
        fallback_added=[passages],
        fallback_removed=[],
    )
    assert result["cache_hit"] is True
    change = result["changes"][0]
    assert change["evidence"] == "invented quote that is not in the filing"
    assert change["evidence_verified"] is False
    assert "evidence_unverified" in change["tags"]
    assert result["evidence_verified"] is False
    session.close()


def test_verified_quote_requires_current_passages() -> None:
    payload = {
        "llm_used": True,
        "statement_kind": "extracted",
        "changes": [
            {
                "change_type": "other",
                "evidence": "repurchase of $50 million",
                "evidence_verified": True,
                "statement_kind": "extracted",
            }
        ],
    }
    matched = reverify_payload(payload, "Board authorized a repurchase of $50 million.")
    assert matched["changes"][0]["evidence_verified"] is True
    missed = reverify_payload(payload, "Cash declined versus last year.")
    assert missed["changes"][0]["evidence_verified"] is False
    assert "evidence_unverified" in missed["changes"][0]["tags"]


def test_empty_llm_evidence_is_not_fabricated(tmp_path, monkeypatch) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "FILING_INTEL_LLM_PRICE_IN_PER_M", "FILING_INTEL_LLM_PRICE_OUT_PER_M")
    reset_budget()
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")

    def caller(system, user, max_tokens=700):
        return (
            '{"changes": [{"change_type": "other", "direction": "neutral", "severity": 2, '
            '"summary": "changed", "evidence": ""}], "section_summary": "ok"}',
            10,
            4,
        )

    passage = "Liquidity declined because cash fell versus last year after the plant shutdown."
    result = complete_json(
        session=session,
        kind="change",
        prompt_version="fi-change-v1",
        accession="empty-ev",
        section_key="mda",
        diff_sha256="empty",
        system="s",
        user="u",
        passages=passage,
        caller=caller,
        fallback_added=[passage],
        fallback_removed=[],
        model_name="fixture-model",
    )
    change = result["changes"][0]
    assert change["evidence"] == ""
    assert change["evidence_verified"] is False
    assert "evidence_unverified" in change["tags"]
    session.close()
