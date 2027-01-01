"""Discretionary-call scorecard.

Hidden until 24 independent resolved prospective calls have 20 completed
sessions. Answers whether Sam's calls beat SPY, IWM, and RSP, and which of
the four questions predicts outcomes. Blank seeded scores are ignored. The
+0.30R floor is not claimed before 155 independent resolved prospective calls.
"""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path
from typing import Any

from core.discretionary_call_resolve import add_sessions
from core.discretionary_calls import QUESTION_IDS, QUESTION_LABELS, load_ledger_rows

FIRST_READ_RESOLVED = 24
EDGE_PROOF_N = 155
HIGH_MIN = 4
LOW_MAX = 2
MIN_QUESTION_N = 4


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)


def _rank(values: list[float]) -> list[float]:
    indexed = sorted(enumerate(values), key=lambda item: item[1])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg
        i = j + 1
    return ranks


def spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) != len(ys) or len(xs) < 3:
        return None
    rx = _rank(xs)
    ry = _rank(ys)
    mx = sum(rx) / len(rx)
    my = sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    if dx == 0 or dy == 0:
        return None
    return num / (dx * dy)


def spearman_pvalue(rho: float | None, n: int) -> float | None:
    if rho is None or n < 4:
        return None
    if abs(rho) >= 1:
        return 0.0
    t_stat = rho * math.sqrt((n - 2) / (1.0 - rho * rho))
    # Normal approximation is acceptable at the 24-call first read.
    z = abs(t_stat)
    p = math.erfc(z / math.sqrt(2.0))
    return min(1.0, max(0.0, p))


def _welch_pvalue(a: list[float], b: list[float]) -> float | None:
    if len(a) < 2 or len(b) < 2:
        return None
    ma = sum(a) / len(a)
    mb = sum(b) / len(b)
    va = sum((x - ma) ** 2 for x in a) / (len(a) - 1)
    vb = sum((x - mb) ** 2 for x in b) / (len(b) - 1)
    se = math.sqrt(va / len(a) + vb / len(b))
    if se == 0:
        return 0.0 if ma != mb else 1.0
    z = abs(ma - mb) / se
    return min(1.0, max(0.0, math.erfc(z / math.sqrt(2.0))))


def _question_score(call: dict[str, Any], question_id: str) -> int | None:
    questions = call.get("questions") if isinstance(call.get("questions"), list) else []
    for row in questions:
        if isinstance(row, dict) and row.get("id") == question_id:
            score = row.get("score")
            if isinstance(score, int) and 1 <= score <= 5:
                return score
            return None
    return None


def _question_confidence(call: dict[str, Any], question_id: str) -> str | None:
    questions = call.get("questions") if isinstance(call.get("questions"), list) else []
    for row in questions:
        if isinstance(row, dict) and row.get("id") == question_id:
            text = str(row.get("confidence") or "").strip().lower()
            return text if text in {"high", "medium", "low"} else None
    return None


def _independent(calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop overlapping holds on the same ticker."""
    ordered = sorted(calls, key=lambda row: (str(row.get("entry_session") or ""), str(row.get("ticker") or "")))
    kept: list[dict[str, Any]] = []
    busy_until: dict[str, date] = {}
    for row in ordered:
        ticker = str(row.get("ticker") or "")
        raw = str(row.get("entry_session") or "")[:10]
        try:
            start = date.fromisoformat(raw)
        except ValueError:
            continue
        until = busy_until.get(ticker)
        if until is not None and start <= until:
            continue
        kept.append(row)
        busy_until[ticker] = add_sessions(start, 19)
    return kept


def _resolved_pairs(path: Path | None = None) -> list[dict[str, Any]]:
    rows = load_ledger_rows(path)
    outcomes: dict[str, dict[str, Any]] = {}
    for row in rows:
        if row.get("record_type") == "outcome" and int(row.get("horizon") or 0) == 20:
            outcomes[str(row.get("entry_id") or "")] = row
    paired: list[dict[str, Any]] = []
    for row in rows:
        if row.get("record_type") != "call":
            continue
        if not row.get("prospective"):
            continue
        outcome = outcomes.get(str(row.get("entry_id") or ""))
        if not outcome:
            continue
        paired.append({**row, "outcome": outcome, "entry_session": outcome.get("entry_session")})
    return paired


def _hidden() -> dict[str, Any]:
    return {
        "ready": False,
        "scorecard": None,
        "places_order": False,
    }


def build_scorecard(path: Path | None = None) -> dict[str, Any]:
    paired = _resolved_pairs(path)
    independent = _independent(paired)
    if len(independent) < FIRST_READ_RESOLVED:
        return _hidden()
    beat = {}
    for key, field in (("spy", "excess_vs_spy"), ("iwm", "excess_vs_iwm"), ("rsp", "excess_vs_rsp")):
        values = [float(row["outcome"][field]) for row in independent if row["outcome"].get(field) is not None]
        mean = _mean(values)
        beat[key] = {
            "n": len(values),
            "mean_excess": mean,
            "beat": None if mean is None else mean > 0,
        }
    beat_all = all(beat[key]["beat"] is True for key in ("spy", "iwm", "rsp"))
    questions = []
    for qid in QUESTION_IDS:
        xs: list[float] = []
        ys: list[float] = []
        high: list[float] = []
        low: list[float] = []
        conf_x: list[float] = []
        conf_y: list[float] = []
        conf_map = {"low": 1.0, "medium": 2.0, "high": 3.0}
        for row in independent:
            excess = row["outcome"].get("excess_vs_spy")
            if excess is None:
                continue
            score = _question_score(row, qid)
            if score is not None:
                xs.append(float(score))
                ys.append(float(excess))
                if score >= HIGH_MIN:
                    high.append(float(excess))
                elif score <= LOW_MAX:
                    low.append(float(excess))
            conf = _question_confidence(row, qid)
            if conf is not None:
                conf_x.append(conf_map[conf])
                conf_y.append(float(excess))
        rho = spearman(xs, ys)
        enough = len(xs) >= MIN_QUESTION_N and rho is not None
        questions.append(
            {
                "id": qid,
                "label": QUESTION_LABELS[qid],
                "n": len(xs),
                "enough": enough,
                "rank_correlation": rho if enough else None,
                "rank_pvalue": spearman_pvalue(rho, len(xs)) if enough else None,
                "high_n": len(high),
                "low_n": len(low),
                "high_mean_excess": _mean(high) if enough else None,
                "low_mean_excess": _mean(low) if enough else None,
                "high_minus_low": None if not enough or not high or not low else (_mean(high) or 0) - (_mean(low) or 0),
                "split_pvalue": _welch_pvalue(high, low) if enough else None,
                "confidence_n": len(conf_x),
                "confidence_rank_correlation": spearman(conf_x, conf_y) if len(conf_x) >= MIN_QUESTION_N else None,
                "confidence_rank_pvalue": spearman_pvalue(spearman(conf_x, conf_y), len(conf_x))
                if len(conf_x) >= MIN_QUESTION_N
                else None,
            }
        )
    r_values = [
        float(row["outcome"]["r_multiple"]) for row in independent if row["outcome"].get("r_multiple") is not None
    ]
    n_ind = len(independent)
    return {
        "ready": True,
        "places_order": False,
        "scorecard": {
            "resolved_prospective": len(paired),
            "independent": n_ind,
            "early": n_ind < EDGE_PROOF_N,
            "label": "Early" if n_ind < EDGE_PROOF_N else None,
            "mean_r": _mean(r_values),
            "beat": beat,
            "beat_all": beat_all,
            "questions": questions,
            "edge_claim_allowed": False,
        },
    }
