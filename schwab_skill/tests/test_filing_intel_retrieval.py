"""Ask-your-filings retrieval eval on recorded fixtures."""

from __future__ import annotations

import json
from pathlib import Path

from filing_intel_support import FIXTURES

from core.filing_intel.pipeline import seed_from_fixtures
from core.filing_intel.qa import ask, chunk_document, retrieve_passages
from core.filing_intel.store import make_session

SKILL = Path(__file__).resolve().parents[1]

EVAL_CASES = (
    {
        "id": "plab_buyback",
        "question": "what did PLAB say about buybacks?",
        "tickers": ["PLAB"],
        "expected": {"0000810136-26-000013"},
    },
    {
        "id": "pega_repurchase_expansion",
        "question": "PEGA repurchase expansion",
        "tickers": ["PEGA"],
        "expected": {"0001013857-26-000058", "0001013857-26-000017"},
    },
    {
        "id": "itri_convertible_debt",
        "question": "ITRI convertible debt",
        "tickers": ["ITRI"],
        "expected": {"0000780571-26-000033", "0000780571-26-000233"},
    },
    {
        "id": "ufpi_atm",
        "question": "UFPI ATM",
        "tickers": ["UFPI"],
        "expected": {"0001104659-26-122507", "0001104659-26-019567"},
    },
)


def _seed(tmp_path: Path):
    session = make_session(f"sqlite:///{tmp_path / 'qa.db'}")
    seed_from_fixtures(
        session,
        FIXTURES,
        skill_dir=SKILL,
        as_of="2026-12-28",
        tickers=["PLAB", "PEGA", "ITRI", "UFPI"],
    )
    return session


def test_chunk_document_builds_paragraph_passages() -> None:
    text = "\n\n".join(
        [
            "FORM 8-K",
            "Item 8.01 Other Events.",
            "The board authorized the repurchase of up to an additional $50 million of common stock. " * 8,
            "The authorization does not obligate the company to repurchase any shares.",
        ]
    )
    chunks = chunk_document(text)
    assert chunks
    assert max(len(chunk) for chunk in chunks) <= 1800
    assert any(len(chunk) >= 200 for chunk in chunks)
    assert any("repurchase of up to an additional $50 million" in chunk for chunk in chunks)


def test_retrieval_eval_expected_accessions(tmp_path: Path) -> None:
    session = _seed(tmp_path)
    for case in EVAL_CASES:
        passages = retrieve_passages(session, case["question"], tickers=case["tickers"], skill_dir=SKILL)
        assert passages, case["id"]
        top = passages[0]
        assert "Quantitative and Qualitative Disclosures about Market Risk" not in top["text"]
        hit = {str(row["accession"]) for row in passages[:5]}
        expected = {str(item) for item in case["expected"]}
        assert hit & expected, f"{case['id']} missed {expected} got {hit}"
        assert all(len(row["text"]) >= 40 for row in passages[:5])
    session.close()


def test_plab_buyback_question_returns_cited_answer(tmp_path: Path) -> None:
    session = _seed(tmp_path)

    def caller(system, user, max_tokens=700):
        assert "0000810136-26-000013" in user
        quote = "repurchase of up to an additional $50 million"
        assert quote in user.lower() or "repurchase of up to an additional $50 million" in user
        # Copy a quote that exists in the retrieved passage block.
        start = user.lower().find("repurchase")
        snippet = user[start : start + 80].split("\n")[0]
        return (
            json.dumps(
                {
                    "answer": "PLAB authorized a $50 million buyback on December 28, 2026.",
                    "citations": [{"accession": "0000810136-26-000013", "quote": snippet[:60]}],
                }
            ),
            20,
            12,
        )

    # Use a quote copied from the 8-K passage after retrieval.
    passages = retrieve_passages(session, "what did PLAB say about buybacks?", tickers=["PLAB"], skill_dir=SKILL)
    target = next(row for row in passages if row["accession"] == "0000810136-26-000013")
    quote = "repurchase of up to an additional $50 million"
    if quote not in target["text"]:
        quote = target["text"][:80]

    def citing_caller(system, user, max_tokens=700):
        return (
            json.dumps(
                {
                    "answer": "PLAB's December 28, 2026 8-K authorized a $50 million buyback.",
                    "citations": [{"accession": "0000810136-26-000013", "quote": quote}],
                }
            ),
            24,
            16,
        )

    result = ask(
        session,
        "what did PLAB say about buybacks?",
        tickers=["PLAB"],
        skill_dir=SKILL,
        llm_caller=citing_caller,
    )
    assert result["status"] == "ok"
    assert result["answer"]
    assert any(cite.get("accession") == "0000810136-26-000013" for cite in result["citations"])
    session.close()
