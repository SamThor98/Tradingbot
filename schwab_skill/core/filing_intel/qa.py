"""Local BM25 retrieval and cited filing Q&A."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from config import get_filing_intel_qa_daily_usd, get_filing_intel_qa_max_tokens
from core.json_shapes import list_or_empty
from core.point_in_time import market_today
from webapp.models import FiCompany, FiFiling, FiQaLog

from .changes import available_as_of, canonicalize_clock
from .llm import (
    QA_PROMPT_VERSION,
    _call_llm,
    estimate_cost,
    parse_json_object,
    reconcile_budget,
    reserve_budget,
)
from .store import utcnow

TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
XBRL_MEMBER_RE = re.compile(r"\b[a-z]{2,6}:[A-Za-z0-9]+Member\b")
STOPWORDS = {
    "a",
    "about",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "did",
    "do",
    "does",
    "for",
    "from",
    "had",
    "has",
    "have",
    "how",
    "in",
    "into",
    "is",
    "it",
    "its",
    "of",
    "on",
    "or",
    "say",
    "said",
    "says",
    "that",
    "the",
    "their",
    "them",
    "there",
    "these",
    "this",
    "to",
    "was",
    "were",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "with",
}
SYNONYMS: dict[str, tuple[str, ...]] = {
    "buyback": ("repurchase", "repurchases", "buybacks", "authorization"),
    "buybacks": ("repurchase", "repurchases", "buyback", "authorization"),
    "repurchase": ("buyback", "buybacks", "repurchases", "authorization"),
    "repurchases": ("buyback", "repurchase", "buybacks"),
    "authorization": ("repurchase", "buyback", "authorized"),
    "atm": ("atthemarket", "offering", "sales"),
    "convertible": ("convertibles", "notes", "debt"),
    "debt": ("notes", "convertible", "facility"),
}

QA_SYSTEM = (
    "Answer only from the supplied filing passages. "
    "Return JSON with keys answer (string) and citations "
    "(list of {accession, quote}). Quotes must be copied from the passages. "
    "If the passages do not contain the answer, set answer to null."
)


def tokenize(text: str, *, drop_stopwords: bool = True) -> list[str]:
    tokens = [tok.lower() for tok in TOKEN_RE.findall(text or "")]
    if not drop_stopwords:
        return tokens
    return [tok for tok in tokens if tok not in STOPWORDS and len(tok) > 1]


def expand_query_tokens(question: str) -> list[str]:
    tokens = tokenize(question)
    expanded: list[str] = []
    seen: set[str] = set()
    blob = (question or "").lower()
    extras: list[str] = []
    if "buyback" in blob or "repurchase" in blob:
        extras.extend(["repurchase", "buyback", "authorization", "repurchases"])
    if "atm" in blob or "at-the-market" in blob or "at the market" in blob:
        extras.extend(["market", "offering", "sales", "agreement"])
    if "convertible" in blob:
        extras.extend(["convertible", "notes", "debt"])
    for tok in tokens + extras:
        for item in (tok, *SYNONYMS.get(tok, ())):
            if item not in seen and item not in STOPWORDS:
                seen.add(item)
                expanded.append(item)
    return expanded


def chunk_document(
    text: str,
    *,
    target_min: int = 800,
    target_max: int = 1500,
    overlap: int = 200,
) -> list[str]:
    raw_parts = [re.sub(r"\s+", " ", part).strip() for part in re.split(r"\n\s*\n", text or "") if part.strip()]
    parts: list[str] = []
    for part in raw_parts:
        if XBRL_MEMBER_RE.search(part) and len(part) < 240:
            continue
        if len(part) <= target_max:
            parts.append(part)
            continue
        sentences = re.split(r"(?<=[.!?])\s+", part)
        buf = ""
        for sentence in sentences:
            if buf and len(buf) + 1 + len(sentence) > target_max:
                parts.append(buf.strip())
                buf = sentence
            else:
                buf = f"{buf} {sentence}".strip()
        if buf:
            parts.append(buf.strip())
    chunks: list[str] = []
    buf = ""
    for part in parts:
        if not buf:
            buf = part
            continue
        if len(buf) < target_min or len(buf) + 1 + len(part) <= target_max:
            buf = f"{buf} {part}".strip()
            if len(buf) >= target_max:
                chunks.append(buf[:target_max] if len(buf) > target_max + 200 else buf)
                buf = buf[-overlap:] if overlap and len(buf) > overlap else ""
            continue
        chunks.append(buf)
        tail = buf[-overlap:] if overlap else ""
        buf = f"{tail} {part}".strip()
    if buf:
        if chunks and len(buf) < 240:
            chunks[-1] = f"{chunks[-1]} {buf}".strip()
        else:
            chunks.append(buf)
    return [chunk for chunk in chunks if len(chunk) >= 40] or ([text[:target_max]] if text else [])


def bm25_rank(query: str, docs: list[str], k1: float = 1.5, b: float = 0.75) -> list[tuple[int, float]]:
    tokenized = [tokenize(doc) for doc in docs]
    q = expand_query_tokens(query)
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
    as_of: str | None = None,
) -> list[dict[str, Any]]:
    companies = {row.ticker: row for row in session.scalars(select(FiCompany)).all()}
    chosen = tickers or detect_tickers(question, set(companies))
    filings = session.scalars(select(FiFiling).where(FiFiling.ticker.in_(chosen or [""]))).all() if chosen else []
    as_of_clock = canonicalize_clock(as_of or market_today())
    filings = [filing for filing in filings if available_as_of(filing, as_of_clock)]
    if "10-k" in question.lower():
        filings = [f for f in filings if str(f.form).startswith("10-K")] or filings
    if "10-q" in question.lower():
        filings = [f for f in filings if str(f.form).startswith("10-Q")] or filings
    passages = []
    dates = [str(f.filing_date or "") for f in filings if f.filing_date]
    newest = max(dates) if dates else ""
    for filing in filings:
        text = _read_text(filing.text_path)
        if filing.text_path:
            exhibit = _read_text(str(filing.text_path).replace(".txt", "_ex99.txt"))
            if exhibit:
                text = f"{text}\n\n{exhibit}".strip()
        if not text:
            continue
        for chunk in chunk_document(text):
            passages.append(
                {
                    "accession": filing.accession,
                    "form": filing.form,
                    "filing_date": filing.filing_date,
                    "section_key": "document",
                    "text": chunk[:1800],
                    "ticker": filing.ticker,
                }
            )
    if not passages:
        return []
    ranked = bm25_rank(question, [p["text"] for p in passages])
    boosted: list[tuple[int, float]] = []
    for idx, score in ranked:
        item = passages[idx]
        form = str(item.get("form") or "")
        boost = 1.0
        if form.startswith("8-K"):
            boost *= 1.45
        elif form.startswith("10-Q"):
            boost *= 1.08
        filed = str(item.get("filing_date") or "")
        if newest and filed:
            boost *= 1.20 if filed == newest else 1.05 if filed >= newest[:4] + "-01-01" else 1.0
        boosted.append((idx, score * boost))
    boosted.sort(key=lambda row: row[1], reverse=True)
    cap = max_tokens or get_filing_intel_qa_max_tokens(skill_dir)
    kept: list[dict[str, Any]] = []
    used = 0
    for idx, score in boosted:
        if score <= 0 and kept:
            break
        picked: dict[str, Any] = dict(passages[idx])
        tokens = max(1, len(tokenize(picked["text"], drop_stopwords=False)))
        if used + tokens > cap and kept:
            break
        picked["score"] = score
        kept.append(picked)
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


def _passage_citations(passages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "accession": p["accession"],
            "form": p["form"],
            "filing_date": p["filing_date"],
            "section_key": p["section_key"],
            "quote": p["text"][:300],
        }
        for p in passages[:5]
    ]


def _passages_payload(
    passages: list[dict[str, Any]],
    *,
    status: str,
    cost_usd: float = 0.0,
) -> dict[str, Any]:
    return {
        "answer": None,
        "citations": _passage_citations(passages),
        "not_found": False,
        "citations_verified": True,
        "passages_used": passages,
        "cost_usd": cost_usd,
        "status": status,
    }


def _log_qa(session: Session, question: str, tickers: list[str] | None, payload: dict[str, Any]) -> None:
    session.add(
        FiQaLog(
            asked_at=utcnow(),
            question=question,
            tickers_json=tickers or [],
            answer=payload.get("answer"),
            citations_json=payload.get("citations") or [],
            cost_usd=float(payload.get("cost_usd") or 0.0),
            status=str(payload.get("status") or ""),
        )
    )
    session.commit()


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
        payload: dict[str, Any] = {
            "answer": None,
            "citations": [],
            "not_found": True,
            "citations_verified": False,
            "passages_used": [],
            "cost_usd": 0.0,
            "status": "no_evidence",
        }
        _log_qa(session, question, tickers, payload)
        return payload
    from core.llm_endpoint import resolve_llm_endpoint

    endpoint = resolve_llm_endpoint()
    if not endpoint.api_key and llm_caller is None:
        payload = _passages_payload(passages, status="llm_unavailable")
        _log_qa(session, question, tickers, payload)
        return payload

    reserved = estimate_cost(4000, 700, skill_dir)
    daily_cap = get_filing_intel_qa_daily_usd(skill_dir)
    if reserved > daily_cap or not reserve_budget("qa", reserved, 1, skill_dir):
        payload = _passages_payload(passages, status="passages_only")
        payload["reason"] = "llm_cap_reached"
        _log_qa(session, question, tickers, payload)
        return payload

    blob = "\n\n".join(f"[{p['accession']} {p['form']} {p['filing_date']}]\n{p['text']}" for p in passages)
    user = f"Question: {question}\n\nPassages:\n{blob}\n\nPrompt {QA_PROMPT_VERSION}"
    invoke = llm_caller or _call_llm
    try:
        text, pin, pout = invoke(QA_SYSTEM, user, 700)
    except Exception:
        reconcile_budget("qa", reserved, 0.0)
        payload = _passages_payload(passages, status="passages_only")
        payload["reason"] = "llm_unreachable"
        _log_qa(session, question, tickers, payload)
        return payload
    actual = estimate_cost(pin, pout, skill_dir)
    reconcile_budget("qa", reserved, actual)
    if not (text or "").strip():
        payload = _passages_payload(passages, status="passages_only", cost_usd=actual)
        payload["reason"] = "llm_unreachable"
        _log_qa(session, question, tickers, payload)
        return payload
    parsed = parse_json_object(text)
    if parsed is None:
        payload = _passages_payload(passages, status="passages_only", cost_usd=actual)
        payload["reason"] = "invalid_json"
        _log_qa(session, question, tickers, payload)
        return payload
    citations = list_or_empty(parsed.get("citations"))
    verified, ok = verify_citations(
        [c for c in citations if isinstance(c, dict)],
        passages,
    )
    answer = parsed.get("answer")
    payload = {
        "answer": None if answer in (None, "") else str(answer),
        "citations": verified or _passage_citations(passages),
        "not_found": answer in (None, ""),
        "citations_verified": ok,
        "passages_used": passages,
        "cost_usd": actual,
        "status": "ok" if answer not in (None, "") else "not_found",
        "prompt_tokens": pin,
        "completion_tokens": pout,
    }
    _log_qa(session, question, tickers, payload)
    return payload
