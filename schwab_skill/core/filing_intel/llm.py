"""LLM adapter with cache, budget reservation, and deterministic fallback."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import threading
from contextvars import ContextVar
from datetime import datetime, time, timedelta, timezone
from typing import Any, Callable

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import Insert as PgInsert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import Insert as SQLiteInsert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from config import (
    get_filing_intel_llm_enabled,
    get_filing_intel_llm_max_calls,
    get_filing_intel_llm_nightly_usd,
    get_filing_intel_llm_price_in_per_m,
    get_filing_intel_llm_price_out_per_m,
)
from webapp.models import FiLlmCache, FiRun

from .settings import CHICAGO

LOG = logging.getLogger(__name__)

CHANGE_PROMPT_VERSION = "fi-change-v1"
EIGHTK_PROMPT_VERSION = "fi-8k-v1"
QA_PROMPT_VERSION = "fi-qa-v1"

_BUDGET_LOCK = threading.Lock()
_BUDGET: dict[str, dict[str, float]] = {}
# Per invocation context, so concurrent dashboard requests do not reset job telemetry.
_RUN_STATS: ContextVar[dict[str, float]] = ContextVar(
    "filing_intel_run_stats", default={"calls": 0.0, "cost_usd": 0.0, "cache_hits": 0.0}
)
_BUDGET_KIND = "budget-reservation"
_MAX_NIGHTLY_USD = 1.0
_MAX_NIGHTLY_CALLS = 400
_MAX_COMPLETION_TOKENS = 700
_LLM_TIMEOUT_SEC = 60.0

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
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE).strip()
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    return cleaned


def _slice_json_blob(text: str) -> str | None:
    """Return the first JSON object or array, including a truncated prefix."""
    start = None
    for idx, char in enumerate(text):
        if char in "{[":
            start = idx
            break
    if start is None:
        return None
    stack: list[str] = []
    in_str = False
    escape = False
    pairs = {"}": "{", "]": "["}
    for idx, char in enumerate(text[start:], start):
        if in_str:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_str = False
            continue
        if char == '"':
            in_str = True
        elif char in "{[":
            stack.append(char)
        elif char in "}]":
            if not stack or stack[-1] != pairs[char]:
                return text[start:]
            stack.pop()
            if not stack:
                return text[start : idx + 1]
    return text[start:]


def _repair_truncated_json(blob: str) -> str:
    """Close a truncated object/array so a cut-off completion can still parse."""
    stack: list[str] = []
    in_str = False
    escape = False
    pairs = {"}": "{", "]": "["}
    for char in blob:
        if in_str:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_str = False
            continue
        if char == '"':
            in_str = True
        elif char in "{[":
            stack.append(char)
        elif char in "}]" and stack and stack[-1] == pairs[char]:
            stack.pop()
    repaired = blob
    if in_str:
        repaired += '"'
    repaired = re.sub(r",\s*$", "", repaired)
    while stack:
        opener = stack.pop()
        repaired += "}" if opener == "{" else "]"
    return repaired


def _strip_trailing_commas(blob: str) -> str:
    """Drop commas before } or ] without rewriting commas that sit inside strings."""
    out: list[str] = []
    in_str = False
    escape = False
    idx = 0
    length = len(blob)
    while idx < length:
        char = blob[idx]
        if in_str:
            out.append(char)
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_str = False
            idx += 1
            continue
        if char == '"':
            in_str = True
            out.append(char)
            idx += 1
            continue
        if char == ",":
            look = idx + 1
            while look < length and blob[look].isspace():
                look += 1
            if look < length and blob[look] in "}]":
                idx += 1
                continue
        out.append(char)
        idx += 1
    return "".join(out)


def _coerce_json_object(data: Any) -> dict[str, Any] | None:
    if isinstance(data, dict):
        return data
    if isinstance(data, list) and data and all(isinstance(item, dict) for item in data):
        if any("summary" in item or "change_type" in item for item in data):
            return {"changes": data, "section_summary": ""}
    return None


def _load_json_value(blob: str) -> Any:
    try:
        return json.loads(blob)
    except json.JSONDecodeError:
        stripped = _strip_trailing_commas(blob)
        if stripped != blob:
            try:
                return json.loads(stripped)
            except json.JSONDecodeError:
                blob = stripped
        try:
            return json.loads(_repair_truncated_json(blob))
        except json.JSONDecodeError:
            return None


def parse_json_object(text: str) -> dict[str, Any] | None:
    cleaned = _strip_fences(text)
    coerced = _coerce_json_object(_load_json_value(cleaned))
    if coerced is not None:
        return coerced
    # Prose can contain `{ticker}` before the real object. Try every opener.
    for idx, char in enumerate(cleaned):
        if char not in "{[":
            continue
        blob = _slice_json_blob(cleaned[idx:])
        if not blob:
            continue
        coerced = _coerce_json_object(_load_json_value(blob))
        if coerced is not None:
            return coerced
    return None


def _parsed_has_changes(parsed: dict[str, Any] | None) -> bool:
    if not parsed:
        return False
    rows = parsed.get("changes")
    if not isinstance(rows, list):
        return False
    return any(isinstance(item, dict) and str(item.get("summary") or "").strip() for item in rows)


def evidence_verified(evidence: str, passages: str) -> bool:
    needle = re.sub(r"\s+", " ", (evidence or "")).strip()
    hay = re.sub(r"\s+", " ", passages or "")
    return bool(needle) and needle in hay


def _tag_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(tag) for tag in value if tag]


def reverify_payload(payload: dict[str, Any], passages: str) -> dict[str, Any]:
    """Recheck cached or fresh evidence against the current passages before labeling verified."""
    out = dict(payload)
    inference = (not bool(out.get("llm_used"))) or str(out.get("statement_kind") or "") == "inference"
    changes: list[dict[str, Any]] = []
    for item in out.get("changes") or []:
        if not isinstance(item, dict):
            continue
        row = dict(item)
        evidence = str(row.get("evidence") or "")[:400]
        quote_ok = evidence_verified(evidence, passages)
        kind = str(row.get("statement_kind") or ("inference" if inference else "extracted"))
        verified_claim = bool(quote_ok) and kind != "inference"
        tags = [tag for tag in _tag_list(row.get("tags")) if tag not in {"evidence_unverified", "inference"}]
        if kind == "inference" and "inference" not in tags:
            tags.append("inference")
        if not quote_ok and "evidence_unverified" not in tags:
            tags.append("evidence_unverified")
        row["evidence"] = evidence
        row["statement_kind"] = kind
        row["evidence_verified"] = verified_claim
        row["tags"] = tags
        changes.append(row)
    out["changes"] = changes
    if inference:
        out["statement_kind"] = "inference"
        out["evidence_verified"] = False
    else:
        out["statement_kind"] = str(out.get("statement_kind") or "extracted")
        out["evidence_verified"] = bool(changes) and all(bool(row.get("evidence_verified")) for row in changes)
    return out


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


def _budget_day(now: datetime | None = None) -> datetime:
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(CHICAGO)


def _budget_key(day: datetime) -> str:
    return hashlib.sha256(f"fi-nightly-budget-v1|{day.date().isoformat()}".encode()).hexdigest()


def _legacy_budget_state(session: Session, day: datetime) -> dict[str, float]:
    """Carry forward already logged usage on the first day of deployment.

    Prior versions reset their process-local counters; historical logs are the
    best available lower bound. New reservations include failed attempts and persist
    before the model is invoked.
    """
    start = datetime.combine(day.date(), time.min, tzinfo=CHICAGO).astimezone(timezone.utc)
    end = datetime.combine(day.date() + timedelta(days=1), time.min, tzinfo=CHICAGO).astimezone(timezone.utc)
    calls, cost = session.execute(
        select(func.coalesce(func.sum(FiRun.llm_calls), 0), func.coalesce(func.sum(FiRun.llm_cost_usd), 0.0)).where(
            FiRun.job.in_(("nightly", "changes", "retry-summaries")), FiRun.started_at >= start, FiRun.started_at < end
        )
    ).one()
    return {"calls": max(0.0, float(calls or 0)), "usd": max(0.0, float(cost or 0.0))}


def persistent_budget_state(session: Session, *, now: datetime | None = None) -> dict[str, float]:
    """Read-only cross-process budget usage for the actual Chicago calendar date."""
    day = _budget_day(now)
    key = _budget_key(day)
    row = session.execute(
        select(FiLlmCache.prompt_tokens, FiLlmCache.cost_usd).where(
            FiLlmCache.cache_key == key, FiLlmCache.kind == _BUDGET_KIND
        )
    ).one_or_none()
    if row is not None:
        return {"calls": float(row[0] or 0), "usd": float(row[1] or 0)}
    return _legacy_budget_state(session, day)


def _reserve_persistent_budget(
    session: Session, cost: float, skill_dir=None, *, now: datetime | None = None
) -> str | None:
    """Atomically reserve one attempt, before invoking a provider.

    Uses a namespaced row in the existing FiLlmCache table, not a new migration:
    prompt_tokens stores the attempt count for this dedicated kind, cost_usd the
    spend plus outstanding reservations. Response cache keys cannot collide with
    the daily key. Conditional UPSERT serializes concurrent SQLite and Postgres
    writers. The reservation survives process crashes and resets.
    """
    day = _budget_day(now)
    key = _budget_key(day)
    cap = min(_MAX_NIGHTLY_USD, get_filing_intel_llm_nightly_usd(skill_dir))
    max_calls = min(_MAX_NIGHTLY_CALLS, get_filing_intel_llm_max_calls(skill_dir))
    if not math.isfinite(cost) or cost < 0 or cost > cap or max_calls < 1:
        return None
    # No provider call when the database cannot make an atomic reservation.
    dialect = session.get_bind().dialect.name
    ins: SQLiteInsert | PgInsert
    if dialect == "sqlite":
        ins = sqlite_insert(FiLlmCache)
    elif dialect == "postgresql":
        ins = pg_insert(FiLlmCache)
    else:
        return None
    # Existing daily rows are authoritative. Include pre-upgrade run usage only
    # when creating the first row; concurrent creation uses the conflict update.
    first_calls, first_cost = 1, cost
    if session.scalar(select(FiLlmCache.cache_key).where(FiLlmCache.cache_key == key)) is None:
        seed = _legacy_budget_state(session, day)
        first_calls += int(seed["calls"])
        first_cost += seed["usd"]
        if first_calls > max_calls or first_cost > cap:
            return None
    statement = (
        ins.values(
            cache_key=key,
            kind=_BUDGET_KIND,
            prompt_tokens=first_calls,
            cost_usd=first_cost,
            response_json={"date_ct": day.date().isoformat()},
        )
        .on_conflict_do_update(
            index_elements=[FiLlmCache.cache_key],
            set_={
                "prompt_tokens": func.coalesce(FiLlmCache.prompt_tokens, 0) + 1,
                "cost_usd": func.coalesce(FiLlmCache.cost_usd, 0.0) + cost,
            },
            where=(
                (FiLlmCache.kind == _BUDGET_KIND)
                & (func.coalesce(FiLlmCache.prompt_tokens, 0) + 1 <= max_calls)
                & (func.coalesce(FiLlmCache.cost_usd, 0.0) + cost <= cap)
            ),
        )
        .returning(FiLlmCache.cache_key)
    )
    reserved_key = session.execute(statement).scalar_one_or_none()
    session.commit()
    return reserved_key


def _reconcile_persistent_budget(session: Session, key: str, reserved: float, actual: float) -> None:
    # A timeout or missing usage report may still have incurred spend: never
    # refund unknown usage. The caller may reconcile only known actual cost.
    session.execute(
        update(FiLlmCache)
        .where(FiLlmCache.cache_key == key, FiLlmCache.kind == _BUDGET_KIND)
        .values(cost_usd=FiLlmCache.cost_usd - reserved + actual)
    )
    session.commit()


def reserve_budget(scope: str, cost: float, calls: int, skill_dir=None) -> bool:
    cap = get_filing_intel_llm_nightly_usd(skill_dir)
    max_calls = get_filing_intel_llm_max_calls(skill_dir)
    if scope == "nightly":
        cap = min(_MAX_NIGHTLY_USD, cap)
        max_calls = min(_MAX_NIGHTLY_CALLS, max_calls)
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
    _RUN_STATS.set({"calls": 0.0, "cost_usd": 0.0, "cache_hits": 0.0})


def run_stats() -> dict[str, float]:
    return dict(_RUN_STATS.get())


def _note_llm_call(*, cost_usd: float, cache_hit: bool = False) -> None:
    state = run_stats()
    if cache_hit:
        state["cache_hits"] += 1
    else:
        state["calls"] += 1
        state["cost_usd"] += float(cost_usd or 0.0)
    _RUN_STATS.set(state)


def coerce_severity(value: Any, default: int = 2) -> int:
    try:
        severity = int(value)
    except (TypeError, ValueError):
        severity = default
    return max(1, min(5, severity))


def coerce_amount(value: Any) -> float | None:
    """Model output is untrusted. Anything but a finite number is Unknown."""
    if value is None or isinstance(value, bool):
        return None
    try:
        amount = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return amount if math.isfinite(amount) else None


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
    passages = "\n".join(list(added or []) + list(removed or []))
    payload = {
        "changes": [
            {
                "change_type": change_type,
                "direction": direction,
                "severity": severity,
                "temporary_vs_structural": "unclear",
                "floor_impact": "none",
                "summary": first[:200],
                "evidence": first[:400],
                "statement_kind": "inference",
            }
        ]
        if (added or removed)
        else [],
        "section_summary": "Deterministic summary; LLM unavailable or capped.",
        "llm_used": False,
        "statement_kind": "inference",
        "evidence_verified": False,
    }
    return reverify_payload(payload, passages)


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
    fallback["attempts"] = 0
    return fallback


def _response_format_rejected(exc: Exception) -> bool:
    text = f"{exc.__class__.__name__} {exc}".lower()
    return "response_format" in text or "response format" in text or "json_object" in text


def _message_text(message: Any) -> str:
    content = getattr(message, "content", None)
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                parts.append(str(item.get("text") or ""))
            else:
                parts.append(str(getattr(item, "text", "") or ""))
        return "".join(parts).strip()
    return str(content or "").strip()


def _call_llm(system: str, user: str, max_tokens: int = 700) -> tuple[str, int, int]:
    from core.llm_endpoint import resolve_llm_endpoint

    endpoint = resolve_llm_endpoint()
    if not endpoint.api_key:
        return "", 0, 0
    from openai import OpenAI

    client = OpenAI(
        api_key=endpoint.api_key,
        base_url=endpoint.base_url or None,
        max_retries=0,
        timeout=_LLM_TIMEOUT_SEC,
    )
    request = {
        "model": endpoint.model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "max_tokens": max_tokens,
    }
    try:
        resp = client.chat.completions.create(**request, response_format={"type": "json_object"})
    except Exception as exc:
        if not _response_format_rejected(exc):
            raise
        LOG.info("Filing Intelligence JSON mode rejected; retrying without response_format")
        resp = client.chat.completions.create(**request)
    usage = getattr(resp, "usage", None)
    prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
    completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
    text = _message_text(resp.choices[0].message)
    return text, prompt_tokens, completion_tokens


def _usable_cached_summary(payload: dict[str, Any], *, passages: str, added: list[str], removed: list[str]) -> bool:
    if payload.get("llm_used") is not True or payload.get("reason"):
        return False
    changes = payload.get("changes")
    if not isinstance(changes, list):
        return False
    if not (added or removed):
        return True
    # Older versions cached deterministic substitutions with llm_used=True when
    # the model returned an empty list. They are not genuine AI summaries.
    first = (added or removed)[0]
    # Evidence is re-verified against the current passages by the caller; an
    # unverified AI quote stays an AI summary (tagged), so it remains cacheable.
    return bool(changes) and all(
        isinstance(item, dict)
        and isinstance(item.get("summary"), str)
        and bool(item["summary"].strip())
        and (item["summary"], item.get("evidence")) != (first[:200], first[:400])
        for item in changes
    )


def _reserved_cost(system: str, user: str, skill_dir=None) -> float:
    # UTF-8 byte length bounds common model tokenizers conservatively, including
    # extra chat framing. Compacted prompts stay well below the old 4k floor on
    # short sections, but the floor remains so a reservation cannot undershoot
    # a provider that reports more tokens than the character estimate.
    tokens = max(4000, len(system.encode("utf-8")) + len(user.encode("utf-8")) + 128)
    return estimate_cost(tokens, _MAX_COMPLETION_TOKENS, skill_dir)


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
        if (
            cached
            and cached.response_json
            and _usable_cached_summary(cached.response_json, passages=passages, added=added, removed=removed)
        ):
            payload = dict(cached.response_json)
            payload["cache_hit"] = True
            payload["cost_usd"] = 0.0
            payload["attempts"] = 0
            _note_llm_call(cost_usd=0.0, cache_hit=True)
            return reverify_payload(payload, passages)
    if not get_filing_intel_llm_enabled(skill_dir) or not _prices_available(skill_dir):
        return _fallback_summary(added, removed, reason="llm_unavailable_or_unpriced", change_ratio=change_ratio)
    if caller is None:
        from core.llm_endpoint import resolve_llm_endpoint

        if not resolve_llm_endpoint().api_key:
            return _fallback_summary(added, removed, reason="llm_unavailable", change_ratio=change_ratio)
    invoke = caller or _call_llm
    attempts = 0
    cost = 0.0
    pin = pout = 0
    parsed = None

    def fallback(reason: str) -> dict[str, Any]:
        result = _fallback_summary(added, removed, reason=reason, change_ratio=change_ratio, cost_usd=cost)
        result["attempts"] = attempts
        return result

    prompt = user
    last_good: dict[str, Any] | None = None
    for attempt_idx in range(2):
        reserved = _reserved_cost(system, prompt, skill_dir)
        reservation_key = None
        persistent = session is not None and scope == "nightly"
        if persistent and session is not None:
            reservation_key = _reserve_persistent_budget(session, reserved, skill_dir)
            if reservation_key is None:
                return fallback("llm_cap_reached")
        elif not reserve_budget(scope, reserved, 1, skill_dir):
            return fallback("llm_cap_reached")
        attempts += 1
        try:
            text, input_tokens, output_tokens = invoke(system, prompt)
        except Exception as exc:
            # Exception text could contain endpoint details/headers; log its type only.
            LOG.warning("Filing Intelligence LLM call failed: %s", type(exc).__name__)
            cost += reserved  # unknown usage: retain the durable reservation
            _note_llm_call(cost_usd=reserved)
            return fallback("llm_unreachable")
        actual = reserved
        if input_tokens > 0 and output_tokens >= 0:
            pin += input_tokens
            pout += output_tokens
            actual = estimate_cost(input_tokens, output_tokens, skill_dir)
            if reservation_key is not None and session is not None:
                _reconcile_persistent_budget(session, reservation_key, reserved, actual)
            else:
                reconcile_budget(scope, reserved, actual)
        cost += actual
        _note_llm_call(cost_usd=actual)
        parsed = parse_json_object(text)
        if parsed is not None:
            last_good = parsed
            if _parsed_has_changes(parsed) or not (added or removed):
                break
        if attempt_idx == 0:
            if parsed is None:
                LOG.info(
                    "Filing Intelligence JSON parse failed kind=%s accession=%s chars=%s",
                    kind,
                    accession,
                    len(text or ""),
                )
                prompt = user + "\nReturn valid JSON only."
            else:
                prompt = (
                    user + "\nThe passages contain differences. Return JSON with at least one change object. "
                    "Do not return an empty changes list."
                )
            continue
        break
    parsed = last_good
    LOG.info("Filing Intelligence LLM call kind=%s accession=%s cost_usd=%.6f", kind, accession, cost)
    if parsed is None:
        return fallback("invalid_json")
    changes = []
    raw_changes = parsed.get("changes")
    for item in raw_changes if isinstance(raw_changes, list) else []:
        if not isinstance(item, dict) or not isinstance(item.get("summary"), str) or not item["summary"].strip():
            continue
        change_type = str(item.get("change_type") or "other")
        if change_type not in CHANGE_TYPES:
            change_type = "other"
        severity = coerce_severity(item.get("severity"), 2)
        evidence = str(item.get("evidence") or "")[:400]
        changes.append(
            {
                **item,
                "change_type": change_type,
                "severity": severity,
                "evidence": evidence,
                "statement_kind": str(item.get("statement_kind") or "extracted"),
            }
        )
    if not changes and (added or removed):
        return fallback("llm_empty_changes")
    result = reverify_payload(
        {
            "changes": changes,
            "section_summary": parsed.get("section_summary") or "",
            "llm_used": True,
            "cost_usd": cost,
            "prompt_tokens": pin,
            "completion_tokens": pout,
            "cache_hit": False,
            "statement_kind": "extracted",
            "attempts": attempts,
        },
        passages,
    )
    if session is not None and _usable_cached_summary(result, passages=passages, added=added, removed=removed):
        session.merge(
            FiLlmCache(
                cache_key=key,
                kind=kind,
                response_json=result,
                prompt_tokens=pin,
                completion_tokens=pout,
                cost_usd=cost,
            )
        )
        session.commit()
    return result
