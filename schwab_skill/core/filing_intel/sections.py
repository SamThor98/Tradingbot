"""Extract 10-K/10-Q sections from untruncated normalized text."""

from __future__ import annotations

import re
from typing import Any

ITEM_RE = re.compile(
    r"(?im)(?:^|\n)\s*(?:part\s+[ivx]+\s+)?"
    r"item\s+(\d+[a-c]?)\s*[\.\:\-\u2014\u2013]?\s*([^\n]{0,80})"
)
LIQUIDITY_RE = re.compile(r"(?im)(?:^|\n)\s*liquidity and capital resources\b")
SUBSEQUENT_RE = re.compile(r"(?im)(?:^|\n)\s*subsequent events\b")
GUIDANCE_RE = re.compile(r"(?i)\b(guidance|outlook|expect|anticipate)\b.{0,80}\b(fy|fiscal|quarter|year|20\d{2})\b")
INCORP_RE = re.compile(r"(?i)incorporated by reference")
PAGE_NUM_RE = re.compile(r"^\s*\d{1,3}\s*$")

SECTION_ENDS = {
    "risk_factors": ("1B", "1C", "2"),
    "mda": ("7A", "8", "3", "4"),
    "legal": ("2", "1A", "4", "5"),
    "market_risk": ("8", "9"),
    "controls": ("9B", "9C"),
}


def _norm_item(code: str) -> str:
    return code.upper().replace("ITEM", "").strip()


def _find_item_spans(text: str) -> list[tuple[str, int, str]]:
    hits = []
    for match in ITEM_RE.finditer(text):
        hits.append((_norm_item(match.group(1)), match.start(), match.group(0)))
    return hits


def _best_span(text: str, start_codes: tuple[str, ...], end_codes: tuple[str, ...]) -> tuple[int, int] | None:
    hits = _find_item_spans(text)
    candidates: list[tuple[int, int, int]] = []
    for idx, (code, start, raw) in enumerate(hits):
        if code not in start_codes:
            continue
        end = len(text)
        for later_code, later_start, _ in hits[idx + 1 :]:
            if later_code in end_codes or later_code != code:
                end = later_start
                break
        following = text[start:end]
        # TOC rows are short or followed by a page number.
        score = len(following)
        tail = text[start : min(len(text), start + 80)]
        if PAGE_NUM_RE.search(tail.split("\n")[-1] if "\n" in tail else ""):
            score -= 5000
        if score < 400:
            score -= 2000
        candidates.append((score, start, end))
    if not candidates:
        return None
    candidates.sort()
    _score, start, end = candidates[-1]
    return start, end


def _slice(text: str, span: tuple[int, int] | None, key: str, extractor: str) -> dict[str, Any]:
    if span is None:
        return {
            "section_key": key,
            "start_char": None,
            "end_char": None,
            "char_count": 0,
            "extractor": "missing",
            "text": "",
        }
    start, end = span
    body = text[start:end].strip()
    extractor_used = extractor
    if INCORP_RE.search(body[:300]) and len(body) < 1500:
        extractor_used = "missing"
        body = ""
    return {
        "section_key": key,
        "start_char": start,
        "end_char": end,
        "char_count": len(body),
        "extractor": extractor_used,
        "text": body,
    }


def extract_sections(text: str, form: str) -> list[dict[str, Any]]:
    form = (form or "").upper()
    sections: list[dict[str, Any]] = []
    if form.startswith("10-K"):
        mapping = {
            "risk_factors": (("1A",), ("1B", "1C", "2")),
            "mda": (("7",), ("7A", "8")),
            "legal": (("3",), ("4", "5")),
            "market_risk": (("7A",), ("8",)),
            "controls": (("9A",), ("9B", "9C")),
        }
    elif form.startswith("10-Q"):
        mapping = {
            "mda": (("2",), ("3", "4")),
            "risk_factors": (("1A",), ("2",)),
            "legal": (("1",), ("1A", "2")),
            "market_risk": (("3",), ("4",)),
            "controls": (("4",), ("5",)),
        }
    else:
        mapping = {}
    extracted: dict[str, dict[str, Any]] = {}
    for key, (starts, ends) in mapping.items():
        extracted[key] = _slice(text, _best_span(text, starts, ends), key, "item_heading")
        sections.append(extracted[key])
    mda = extracted.get("mda", {}).get("text") or text
    liq_match = LIQUIDITY_RE.search(mda)
    if liq_match:
        start = liq_match.start()
        rest = mda[start + 10 :]
        end_rel = len(mda)
        next_head = re.search(
            r"(?im)\n\s*(critical accounting|contractual obligations|results of operations|item\s+\d)",
            rest,
        )
        if next_head:
            end_rel = start + 10 + next_head.start()
        body = mda[start:end_rel].strip()
        sections.append(
            {
                "section_key": "liquidity",
                "start_char": start,
                "end_char": end_rel,
                "char_count": len(body),
                "extractor": "fallback_regex",
                "text": body,
            }
        )
    else:
        sections.append(_slice(text, None, "liquidity", "missing"))
    sub = SUBSEQUENT_RE.search(text)
    if sub:
        body = text[sub.start() : sub.start() + 4000]
        sections.append(
            {
                "section_key": "subsequent_events",
                "start_char": sub.start(),
                "end_char": sub.start() + len(body),
                "char_count": len(body),
                "extractor": "fallback_regex",
                "text": body,
            }
        )
    guidance_bits = [m.group(0) for m in GUIDANCE_RE.finditer(mda)]
    if guidance_bits:
        body = "\n".join(guidance_bits[:40])
        sections.append(
            {
                "section_key": "guidance",
                "start_char": None,
                "end_char": None,
                "char_count": len(body),
                "extractor": "fallback_regex",
                "text": body,
            }
        )
    return sections
