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


def deterministic_change_summary(added: list[str], removed: list[str]) -> dict[str, Any]:
    first = (added or removed or ["No material change."])[0]
    return {
        "changes": [
            {
                "change_type": "other",
                "direction": "neutral",
                "severity": 2,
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
) -> dict[str, Any]:
    key = cache_key(prompt_version, model_name, accession, section_key, diff_sha256)
    if session is not None:
        cached = session.get(FiLlmCache, key)
        if cached and cached.response_json:
            payload = dict(cached.response_json)
            payload["cache_hit"] = True
            payload["cost_usd"] = 0.0
            return payload
    if not get_filing_intel_llm_enabled(skill_dir) or not _prices_available(skill_dir):
        fallback = deterministic_change_summary([], [])
        fallback["reason"] = "llm_unavailable_or_unpriced"
        return fallback
    if caller is None:
        from core.llm_endpoint import resolve_llm_endpoint

        if not resolve_llm_endpoint().api_key:
            fallback = deterministic_change_summary([], [])
            fallback["reason"] = "llm_unavailable"
            return fallback
    reserved = estimate_cost(4000, 700, skill_dir)
    if not reserve_budget(scope, reserved, 1, skill_dir):
        fallback = deterministic_change_summary([], [])
        fallback["reason"] = "llm_cap_reached"
        return fallback
    invoke = caller or _call_llm
    text, pin, pout = invoke(system, user)
    parsed = parse_json_object(text)
    if parsed is None:
        text, pin2, pout2 = invoke(system, user + "\nReturn valid JSON only.")
        pin += pin2
        pout += pout2
        parsed = parse_json_object(text)
    actual = estimate_cost(pin, pout, skill_dir)
    reconcile_budget(scope, reserved, actual)
    if parsed is None:
        fallback = deterministic_change_summary([], [])
        fallback["reason"] = "invalid_json"
        fallback["cost_usd"] = actual
        return fallback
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
