"""LLM adapter with cache, budget reservation, and deterministic fallback."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
from typing import Any, Callable

from sqlalchemy.orm import Session

from config import (
    get_filing_intel_llm_enabled,
    get_filing_intel_llm_max_calls,
    get_filing_intel_llm_nightly_usd,
    get_filing_intel_llm_price_in_per_m,
    get_filing_intel_llm_price_out_per_m,
)
from webapp.models import FiLlmCache

LOG = logging.getLogger(__name__)

CHANGE_PROMPT_VERSION = "fi-change-v1"
EIGHTK_PROMPT_VERSION = "fi-8k-v1"
QA_PROMPT_VERSION = "fi-qa-v1"

_BUDGET_LOCK = threading.Lock()
_BUDGET: dict[str, dict[str, float]] = {}
_RUN_LOCK = threading.Lock()
_RUN_STATS: dict[str, float] = {"calls": 0.0, "cost_usd": 0.0, "cache_hits": 0.0}

CHANGE_TYPES = {
    "buyback",
    "guidance_up",
    "guidance_down",
    "guidance_withdrawn",
    "demand_slowdown",
    "demand_recovery",
    "margin_pressure",
    "margin_recovery",
    "liquidity_strengthened",
    "liquidity_weakened",
    "debt_increase",
    "debt_repaid",
    "dilution_or_offering",
    "going_concern",
    "restatement_or_controls",
    "legal_or_regulatory",
    "customer_concentration",
    "impairment_or_restructuring",
    "merger_or_termination",
    "management_change",
    "accounting_change",
    "risk_factor_added",
    "risk_factor_removed",
    "other",
    "insider_buy",
}


def cache_key(prompt_version: str, model: str, accession: str, section_key: str, diff_sha256: str) -> str:
    raw = "|".join([prompt_version, model, accession, section_key, diff_sha256])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _strip_fences(text: str) -> str:
    cleaned = (text or "").strip()
    cleaned = re.sub(r"^```(?:json)?", "", cleaned).strip()
    cleaned = re.sub(r"```$", "", cleaned).strip()
    return cleaned


def parse_json_object(text: str) -> dict[str, Any] | None:
    try:
        data = json.loads(_strip_fences(text))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def evidence_verified(evidence: str, passages: str) -> bool:
    needle = re.sub(r"\s+", " ", (evidence or "")).strip()
    hay = re.sub(r"\s+", " ", passages or "")
    return bool(needle) and needle in hay


# Conservative USD per million tokens when operator price keys are unset.
# Caps still apply; unknown models use the high bound so the $1 nightly cap binds early.
_DEFAULT_PRICES_PER_M: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1": (2.00, 8.00),
    "grok-4.6": (5.00, 15.00),
    "grok-4": (5.00, 15.00),
    "grok-3": (3.00, 15.00),
    "grok-3-mini": (0.30, 0.50),
}
_CONSERVATIVE_DEFAULT = (10.00, 30.00)


def _resolved_model_name() -> str:
    try:
        from core.llm_endpoint import resolve_llm_endpoint

        return str(resolve_llm_endpoint().model or "").strip().lower()
    except Exception:
        return ""


def default_token_prices(model: str | None = None) -> tuple[float, float]:
    name = (model or _resolved_model_name()).strip().lower()
    if name in _DEFAULT_PRICES_PER_M:
        return _DEFAULT_PRICES_PER_M[name]
    for key, prices in _DEFAULT_PRICES_PER_M.items():
        if name.startswith(key):
            return prices
    if name.startswith("grok"):
        return _DEFAULT_PRICES_PER_M["grok-4.6"]
    if name.startswith("gpt-4o-mini"):
        return _DEFAULT_PRICES_PER_M["gpt-4o-mini"]
    return _CONSERVATIVE_DEFAULT


def token_prices(skill_dir=None) -> tuple[float, float]:
    pin = get_filing_intel_llm_price_in_per_m(skill_dir)
    pout = get_filing_intel_llm_price_out_per_m(skill_dir)
    if pin > 0 and pout > 0:
        return pin, pout
    default_in, default_out = default_token_prices()
    return (pin if pin > 0 else default_in, pout if pout > 0 else default_out)


def _prices_available(skill_dir=None) -> bool:
    pin, pout = token_prices(skill_dir)
    return pin > 0 and pout > 0


def estimate_cost(prompt_tokens: int, completion_tokens: int, skill_dir=None) -> float:
    pin, pout = token_prices(skill_dir)
    return (prompt_tokens / 1_000_000.0) * pin + (completion_tokens / 1_000_000.0) * pout


def reserve_budget(scope: str, cost: float, calls: int, skill_dir=None) -> bool:
    cap = get_filing_intel_llm_nightly_usd(skill_dir)
    max_calls = get_filing_intel_llm_max_calls(skill_dir)
    with _BUDGET_LOCK:
        state = _BUDGET.setdefault(scope, {"usd": 0.0, "calls": 0.0})
        if state["usd"] + cost > cap or state["calls"] + calls > max_calls:
            return False
        state["usd"] += cost
        state["calls"] += calls
        return True


def reconcile_budget(scope: str, reserved: float, actual: float) -> None:
    with _BUDGET_LOCK:
        state = _BUDGET.setdefault(scope, {"usd": 0.0, "calls": 0.0})
        state["usd"] = max(0.0, state["usd"] - reserved + actual)


def budget_state(scope: str) -> dict[str, float]:
    with _BUDGET_LOCK:
        return dict(_BUDGET.get(scope, {"usd": 0.0, "calls": 0.0}))


def reset_budget(scope: str | None = None) -> None:
    with _BUDGET_LOCK:
        if scope is None:
            _BUDGET.clear()
        else:
            _BUDGET.pop(scope, None)


def reset_run_stats() -> None:
    with _RUN_LOCK:
        _RUN_STATS["calls"] = 0.0
        _RUN_STATS["cost_usd"] = 0.0
        _RUN_STATS["cache_hits"] = 0.0


def run_stats() -> dict[str, float]:
    with _RUN_LOCK:
        return dict(_RUN_STATS)


def _note_llm_call(*, cost_usd: float, cache_hit: bool = False) -> None:
    with _RUN_LOCK:
        if cache_hit:
            _RUN_STATS["cache_hits"] += 1
            return
        _RUN_STATS["calls"] += 1
        _RUN_STATS["cost_usd"] += float(cost_usd or 0.0)


def magnitude_severity(added: list[str], removed: list[str], change_ratio: float | None = None) -> int:
    passages = list(added or []) + list(removed or [])
    chars = sum(len(item) for item in passages)
    ratio = float(change_ratio or 0.0)
    if ratio >= 0.35 or chars >= 8000 or len(passages) >= 20:
        return 4
    if ratio >= 0.15 or chars >= 2500 or len(passages) >= 8:
        return 3
    if ratio >= 0.04 or chars >= 400 or len(passages) >= 2:
        return 2
    return 1


def _guess_change_type(text: str) -> tuple[str, str]:
    blob = (text or "").lower()
    if any(token in blob for token in ("repurchase", "buyback", "buy back")):
        return "buyback", "bullish"
    if "going concern" in blob:
        return "going_concern", "bearish"
    if any(token in blob for token in ("convertible", "senior notes", "credit facility")):
        return "debt_increase", "bearish"
    if any(token in blob for token in ("at-the-market", "at the market", "sales agreement")):
        return "dilution_or_offering", "bearish"
    if "guidance" in blob or "outlook" in blob:
        return "other", "neutral"
    return "other", "neutral"


def deterministic_change_summary(
    added: list[str],
    removed: list[str],
    *,
    change_ratio: float | None = None,
) -> dict[str, Any]:
    first = (added or removed or ["No material change."])[0]
    change_type, direction = _guess_change_type(first)
    severity = magnitude_severity(added, removed, change_ratio)
    return {
        "changes": [
            {
                "change_type": change_type,
                "direction": direction,
                "severity": severity,
                "temporary_vs_structural": "unclear",
                "floor_impact": "none",
                "summary": first[:200],
                "evidence": first[:400],
            }
        ]
        if (added or removed)
        else [],
        "section_summary": "Deterministic summary; LLM unavailable or capped.",
        "llm_used": False,
    }


def _fallback_summary(
    added: list[str] | None,
    removed: list[str] | None,
    *,
    reason: str,
    change_ratio: float | None = None,
    cost_usd: float = 0.0,
) -> dict[str, Any]:
    fallback = deterministic_change_summary(added or [], removed or [], change_ratio=change_ratio)
    fallback["reason"] = reason
    fallback["cost_usd"] = cost_usd
    return fallback


def _call_llm(system: str, user: str, max_tokens: int = 700) -> tuple[str, int, int]:
    from core.llm_endpoint import resolve_llm_endpoint

    endpoint = resolve_llm_endpoint()
    if not endpoint.api_key:
        return "", 0, 0
    from openai import OpenAI

    client = OpenAI(api_key=endpoint.api_key, base_url=endpoint.base_url or None)
    resp = client.chat.completions.create(
        model=endpoint.model,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        max_tokens=max_tokens,
    )
    usage = getattr(resp, "usage", None)
    prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
    completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
    text = (resp.choices[0].message.content or "").strip()
    return text, prompt_tokens, completion_tokens


def complete_json(
    *,
    session: Session | None,
    kind: str,
    prompt_version: str,
    accession: str,
    section_key: str,
    diff_sha256: str,
    system: str,
    user: str,
    passages: str,
    skill_dir=None,
    scope: str = "nightly",
    caller: Callable[..., tuple[str, int, int]] | None = None,
    model_name: str = "resolved",
    fallback_added: list[str] | None = None,
    fallback_removed: list[str] | None = None,
    change_ratio: float | None = None,
) -> dict[str, Any]:
    resolved_model = model_name
    if resolved_model == "resolved":
        resolved_model = _resolved_model_name() or "resolved"
    key = cache_key(prompt_version, resolved_model, accession, section_key, diff_sha256)
    added = list(fallback_added or [])
    removed = list(fallback_removed or [])
    if session is not None:
        cached = session.get(FiLlmCache, key)
        if cached and cached.response_json:
            payload = dict(cached.response_json)
            payload["cache_hit"] = True
            payload["cost_usd"] = 0.0
            _note_llm_call(cost_usd=0.0, cache_hit=True)
            if not payload.get("changes") and (added or removed):
                filled = _fallback_summary(added, removed, reason="cache_empty_changes", change_ratio=change_ratio)
                filled["cache_hit"] = True
                filled["llm_used"] = bool(payload.get("llm_used"))
                return filled
            return payload
    if not get_filing_intel_llm_enabled(skill_dir) or not _prices_available(skill_dir):
        return _fallback_summary(added, removed, reason="llm_unavailable_or_unpriced", change_ratio=change_ratio)
    if caller is None:
        from core.llm_endpoint import resolve_llm_endpoint

        if not resolve_llm_endpoint().api_key:
            return _fallback_summary(added, removed, reason="llm_unavailable", change_ratio=change_ratio)
    reserved = estimate_cost(4000, 700, skill_dir)
    if not reserve_budget(scope, reserved, 1, skill_dir):
        return _fallback_summary(added, removed, reason="llm_cap_reached", change_ratio=change_ratio)
    invoke = caller or _call_llm
    try:
        text, pin, pout = invoke(system, user)
        parsed = parse_json_object(text)
        if parsed is None:
            text, pin2, pout2 = invoke(system, user + "\nReturn valid JSON only.")
            pin += pin2
            pout += pout2
            parsed = parse_json_object(text)
    except Exception as exc:
        LOG.warning("Filing Intelligence LLM call failed: %s", exc)
        reconcile_budget(scope, reserved, 0.0)
        _note_llm_call(cost_usd=0.0)
        return _fallback_summary(added, removed, reason="llm_unreachable", change_ratio=change_ratio)
    actual = estimate_cost(pin, pout, skill_dir)
    reconcile_budget(scope, reserved, actual)
    _note_llm_call(cost_usd=actual)
    LOG.info("Filing Intelligence LLM call kind=%s accession=%s cost_usd=%.6f", kind, accession, actual)
    if parsed is None:
        return _fallback_summary(added, removed, reason="invalid_json", change_ratio=change_ratio, cost_usd=actual)
    changes = []
    for item in parsed.get("changes") or []:
        if not isinstance(item, dict):
            continue
        change_type = str(item.get("change_type") or "other")
        if change_type not in CHANGE_TYPES:
            change_type = "other"
        severity = int(item.get("severity") or 2)
        severity = max(1, min(5, severity))
        evidence = str(item.get("evidence") or "")[:400]
        verified = evidence_verified(evidence, passages)
        tags = [] if verified else ["evidence_unverified"]
        changes.append(
            {
                **item,
                "change_type": change_type,
                "severity": severity,
                "evidence": evidence,
                "evidence_verified": verified,
                "tags": tags,
            }
        )
    if not changes and (added or removed):
        filled = _fallback_summary(
            added, removed, reason="llm_empty_changes", change_ratio=change_ratio, cost_usd=actual
        )
        filled["llm_used"] = True
        filled["prompt_tokens"] = pin
        filled["completion_tokens"] = pout
        filled["cache_hit"] = False
        filled["section_summary"] = parsed.get("section_summary") or filled.get("section_summary")
        changes = list(filled.get("changes") or [])
    result = {
        "changes": changes,
        "section_summary": parsed.get("section_summary") or "",
        "llm_used": True,
        "cost_usd": actual,
        "prompt_tokens": pin,
        "completion_tokens": pout,
        "cache_hit": False,
    }
    if session is not None:
        session.merge(
            FiLlmCache(
                cache_key=key,
                kind=kind,
                response_json=result,
                prompt_tokens=pin,
                completion_tokens=pout,
                cost_usd=actual,
            )
        )
        session.commit()
    return result
