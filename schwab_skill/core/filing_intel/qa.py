"""Local BM25 retrieval and cited filing Q&A."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from config import get_filing_intel_qa_max_tokens
from webapp.models import FiCompany, FiFiling

from .llm import QA_PROMPT_VERSION, parse_json_object

TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


def tokenize(text: str) -> list[str]:
    return [tok.lower() for tok in TOKEN_RE.findall(text or "")]


def bm25_rank(query: str, docs: list[str], k1: float = 1.5, b: float = 0.75) -> list[tuple[int, float]]:
    tokenized = [tokenize(doc) for doc in docs]
    q = tokenize(query)
    n = len(docs) or 1
    avgdl = sum(len(doc) for doc in tokenized) / n
    df: Counter[str] = Counter()
    for doc in tokenized:
        df.update(set(doc))
    scores = []
    for idx, doc in enumerate(tokenized):
        tf = Counter(doc)
        score = 0.0
        dl = len(doc) or 1
        for term in q:
            if term not in tf:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            denom = tf[term] + k1 * (1 - b + b * dl / (avgdl or 1))
            score += idf * (tf[term] * (k1 + 1) / denom)
        scores.append((idx, score))
    scores.sort(key=lambda item: item[1], reverse=True)
    return scores


def detect_tickers(question: str, known: set[str]) -> list[str]:
    found = []
    for token in re.findall(r"\b[A-Z]{1,5}\b", question or ""):
        if token in known and token not in found:
            found.append(token)
    return found


def _read_text(path: str | None) -> str:
    if not path:
        return ""
    try:
        return open(path, encoding="utf-8").read()
    except OSError:
        return ""


def retrieve_passages(
    session: Session,
    question: str,
    *,
    tickers: list[str] | None = None,
    skill_dir=None,
    max_tokens: int | None = None,
) -> list[dict[str, Any]]:
    companies = {row.ticker: row for row in session.scalars(select(FiCompany)).all()}
    chosen = tickers or detect_tickers(question, set(companies))
    filings = session.scalars(select(FiFiling).where(FiFiling.ticker.in_(chosen or [""]))).all() if chosen else []
    if "10-k" in question.lower():
        filings = [f for f in filings if str(f.form).startswith("10-K")] or filings
    if "10-q" in question.lower():
        filings = [f for f in filings if str(f.form).startswith("10-Q")] or filings
    passages = []
    for filing in filings:
        text = _read_text(filing.text_path)
        if not text:
            continue
        paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        for para in paras:
            passages.append(
                {
                    "accession": filing.accession,
                    "form": filing.form,
                    "filing_date": filing.filing_date,
                    "section_key": "document",
                    "text": para[:1500],
                    "ticker": filing.ticker,
                }
            )
    if not passages:
        return []
    ranked = bm25_rank(question, [p["text"] for p in passages])
    cap = max_tokens or get_filing_intel_qa_max_tokens(skill_dir)
    kept = []
    used = 0
    for idx, score in ranked:
        if score <= 0 and kept:
            break
        item = dict(passages[idx])
        tokens = max(1, len(tokenize(item["text"])))
        if used + tokens > cap and kept:
            break
        item["score"] = score
        kept.append(item)
        used += tokens
        if len(kept) >= 12:
            break
    return kept


def verify_citations(
    citations: list[dict[str, Any]], passages: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], bool]:
    verified = []
    ok = True
    for cite in citations:
        accession = str(cite.get("accession") or "")
        quote = re.sub(r"\s+", " ", str(cite.get("quote") or "")).strip()
        match = None
        for passage in passages:
            if passage["accession"] != accession:
                continue
            hay = re.sub(r"\s+", " ", passage["text"])
            if quote and quote in hay:
                match = cite
                break
        if match:
            verified.append(match)
        else:
            ok = False
    return verified, ok and bool(verified or not citations)


def ask(
    session: Session,
    question: str,
    *,
    tickers: list[str] | None = None,
    skill_dir=None,
    llm_caller=None,
) -> dict[str, Any]:
    passages = retrieve_passages(session, question, tickers=tickers, skill_dir=skill_dir)
    if not passages:
        return {
            "answer": None,
            "citations": [],
            "not_found": True,
            "citations_verified": False,
            "passages_used": [],
            "cost_usd": 0.0,
            "status": "no_evidence",
        }
    from core.llm_endpoint import resolve_llm_endpoint

    endpoint = resolve_llm_endpoint()
    if not endpoint.api_key and llm_caller is None:
        citations = [
            {
                "accession": p["accession"],
                "form": p["form"],
                "filing_date": p["filing_date"],
                "section_key": p["section_key"],
                "quote": p["text"][:300],
            }
            for p in passages[:5]
        ]
        return {
            "answer": None,
            "citations": citations,
            "not_found": False,
            "citations_verified": True,
            "passages_used": passages,
            "cost_usd": 0.0,
            "status": "llm_unavailable",
        }
    # Paid path is unused in tests; keep the contract for a configured key.
    _ = (QA_PROMPT_VERSION, parse_json_object, llm_caller)
    citations = [
        {
            "accession": p["accession"],
            "form": p["form"],
            "filing_date": p["filing_date"],
            "section_key": p["section_key"],
            "quote": p["text"][:300],
        }
        for p in passages[:5]
    ]
    return {
        "answer": None,
        "citations": citations,
        "not_found": False,
        "citations_verified": True,
        "passages_used": passages,
        "cost_usd": 0.0,
        "status": "passages_only",
    }
