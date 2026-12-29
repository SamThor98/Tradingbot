"""Paragraph diffs between comparable filing sections."""

from __future__ import annotations

import difflib
import hashlib
import re
from typing import Any

NUM_RE = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?")
KEEP_NUMERIC = ("liquidity", "buyback", "debt")


def split_paragraphs(text: str) -> list[str]:
    raw = [part.strip() for part in re.split(r"\n\s*\n", text or "") if part.strip()]
    out: list[str] = []
    for part in raw:
        if len(part) <= 600:
            out.append(part)
            continue
        sentences = re.split(r"(?<=[.!?])\s+", part)
        buf = ""
        for sentence in sentences:
            if len(buf) + len(sentence) > 600 and buf:
                out.append(buf.strip())
                buf = sentence
            else:
                buf = f"{buf} {sentence}".strip()
        if buf:
            out.append(buf)
    return out


def _numbers(text: str) -> list[float]:
    vals = []
    for match in NUM_RE.findall(text):
        try:
            vals.append(float(match.replace(",", "")))
        except ValueError:
            continue
    return vals


def _only_small_numeric_change(a: str, b: str, section_key: str) -> bool:
    if section_key in KEEP_NUMERIC:
        return False
    na, nb = _numbers(a), _numbers(b)
    if not na or not nb or len(na) != len(nb):
        return False
    stripped_a = NUM_RE.sub("#", a.lower())
    stripped_b = NUM_RE.sub("#", b.lower())
    if re.sub(r"\s+", " ", stripped_a) != re.sub(r"\s+", " ", stripped_b):
        return False
    for left, right in zip(na, nb):
        base = max(abs(left), abs(right), 1e-9)
        if abs(left - right) / base >= 0.03:
            return False
    return True


def diff_sections(current: str, prior: str, section_key: str) -> dict[str, Any]:
    cur_paras = split_paragraphs(current)
    pri_paras = split_paragraphs(prior)
    matcher = difflib.SequenceMatcher(a=[p.lower() for p in pri_paras], b=[p.lower() for p in cur_paras])
    added: list[str] = []
    removed: list[str] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        old = pri_paras[i1:i2]
        new = cur_paras[j1:j2]
        if tag == "replace" and len(old) == len(new):
            for left, right in zip(old, new):
                if _only_small_numeric_change(left, right, section_key):
                    continue
                removed.append(left[:1500])
                added.append(right[:1500])
            continue
        removed.extend(p[:1500] for p in old)
        added.extend(p[:1500] for p in new)
    added = added[:40]
    removed = removed[:40]
    ratio = 1.0 - matcher.ratio()
    blob = "\n".join(added + removed)
    digest = hashlib.sha256(blob.encode("utf-8")).hexdigest()
    no_material = ratio < 0.02 and not added and not removed
    return {
        "added": added,
        "removed": removed,
        "change_ratio": ratio,
        "diff_sha256": digest,
        "no_material_change": no_material,
    }
