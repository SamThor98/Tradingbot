"""Fast catalyst-call journal entry from cached research briefs.

Display and research only. Prefill reads a local research brief and classifies
the catalyst with the existing tier module. Appends go to the same
env-configured CSV that the Wave 5 catalyst journal view reads. Existing rows
are preserved. This module never places orders, never fetches paid data, and
never commits private journal rows.
"""

from __future__ import annotations

import csv
import json
import logging
import math
import os
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from core.catalyst_scorecard import candidate_paths
from core.catalyst_tiers import TIER_NAMES, classify_catalyst_tier, load_catalyst_tiers_config
from core.four_pillars_config import canonical_pillar_id, is_pillar4_id, pillar_4_label, pillar_labels
from core.research_brief_pillars import PILLAR_ORDER
from core.research_briefs import TICKER_RE, build_research_brief, normalize_ticker

LOG = logging.getLogger(__name__)

JOURNAL_CSV_PATH_ENV = "CATALYST_JOURNAL_CSV_PATH"
JOURNAL_PATH_ENV = "CATALYST_JOURNAL_PATH"
SCORECARD_PATH_ENV = "CATALYST_SCORECARD_PATH"
SKILL_DIR = Path(__file__).resolve().parents[1]
DEFAULT_JOURNAL_PATH = SKILL_DIR / "data" / "catalyst_journal.csv"
STOP_HELPER_MULT = 0.88
CONFIDENCE_VALUES = frozenset({"high", "medium", "low"})
ROW_TYPES = frozenset({"call", "theme_watch"})
FORMULA_PREFIXES = ("=", "+", "-", "@")
WAVE5_CSV_FIELDS: tuple[str, ...] = (
    "entry_id",
    "entry_type",
    "date_logged",
    "ticker",
    "catalyst_type",
    "catalyst_detail",
    "expected_date_or_window",
    "odds_bullish_pct",
    "price_action_into",
    "bought",
    "entry_date",
    "entry_price",
    "outcome",
    "outcome_bullish",
    "outcome_date",
    "ret_5d_pct",
    "ret_20d_pct",
    "spy_ret_20d_pct",
    "excess_20d_vs_spy_pct",
    "ret_60d_pct",
    "exit_date",
    "exit_price",
    "ret_exit_pct",
    "notes",
    "pillar_capital_flows",
    "pillar_price_action",
    "pillar_catalyst_significance",
    "pillar_business_inflection",
    "sam_confidence",
    "p1_heavy_up_volume",
    "p1_key_levels_eaten",
    "p1_insider_form4",
    "p1_stock_personality",
)
ENTRY_EXTRA_FIELDS: tuple[str, ...] = (
    "catalyst_tier",
    "stop_price",
    "target_price",
    "trim_date",
)
CSV_FIELDS: tuple[str, ...] = WAVE5_CSV_FIELDS + ENTRY_EXTRA_FIELDS
PILLAR_CSV_KEYS = {
    "capital_flows": "pillar_capital_flows",
    "price_action_confirms": "pillar_price_action",
    "catalyst_significance": "pillar_catalyst_significance",
    "business_about_to_inflect": "pillar_business_inflection",
}
PILLAR_FIELD_PREFIX = {
    "capital_flows": "pillar1",
    "price_action_confirms": "pillar2",
    "catalyst_significance": "pillar3",
    "business_about_to_inflect": "pillar4",
}
FORBIDDEN_DIR_NAMES = frozenset({"tests", "core", "webapp", "scripts", "config"})
EVIDENCE_LIMIT = 400
P4_CHECK_MAP = {
    "revenue_growth_accelerating_qoq": "accelerating_revenue_growth",
    "margin_inflecting_up": "margins_inflecting_up",
    "losses_narrowing_to_profitability": "losses_narrowing",
    "hard_catalyst_trajectory_change": "tier_1_2_catalyst_pending",
}


class JournalEntryError(ValueError):
    """Validation or path error for a journal write/read."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def default_journal_path() -> Path:
    return DEFAULT_JOURNAL_PATH


def configured_journal_path(path: Path | str | None = None) -> Path:
    if path is not None:
        return Path(path)
    csv_configured = (os.getenv(JOURNAL_CSV_PATH_ENV) or "").strip()
    if csv_configured:
        return Path(csv_configured)
    scorecard_configured = (os.getenv(SCORECARD_PATH_ENV) or "").strip()
    if scorecard_configured.lower().endswith(".csv"):
        return Path(scorecard_configured)
    legacy = (os.getenv(JOURNAL_PATH_ENV) or "").strip()
    if legacy:
        return Path(legacy)
    for candidate in candidate_paths():
        if candidate.suffix.lower() == ".csv" and candidate.is_file():
            return candidate
    return default_journal_path()


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    text = str(value).strip().lower()
    if text in {"true", "yes", "1", "pass", "passed"}:
        return True
    if text in {"false", "no", "0", "fail", "failed"}:
        return False
    return None


def _as_score(value: Any) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise JournalEntryError("pillar score must be an integer 1-5 or empty")
    try:
        score = int(value)
    except (TypeError, ValueError) as exc:
        raise JournalEntryError("pillar score must be an integer 1-5 or empty") from exc
    if score < 1 or score > 5:
        raise JournalEntryError("pillar score must be an integer 1-5 or empty")
    return score


def sanitize_csv_text(value: Any) -> str:
    """Prefix spreadsheet formula starters so a CSV cell cannot execute."""
    text = "" if value is None else str(value)
    stripped = text.lstrip()
    if stripped[:1] in FORMULA_PREFIXES:
        return "'" + text
    return text


def unsanitize_csv_text(value: Any) -> str:
    text = "" if value is None else str(value)
    if text.startswith("'") and text.lstrip("'")[:1] in FORMULA_PREFIXES:
        return text[1:]
    return text


def concise_evidence(evidence: Any) -> str:
    if evidence is None:
        return ""
    if isinstance(evidence, str):
        return evidence.strip()[:EVIDENCE_LIMIT]
    if isinstance(evidence, dict):
        for key in ("note", "reason", "summary"):
            raw = evidence.get(key)
            if isinstance(raw, str) and raw.strip():
                return raw.strip()[:EVIDENCE_LIMIT]
        events = evidence.get("events") or evidence.get("direct_hits") or []
        if isinstance(events, list):
            summaries = [
                str(row.get("summary") or "").strip()
                for row in events
                if isinstance(row, dict) and str(row.get("summary") or "").strip()
            ]
            if summaries:
                return "; ".join(summaries[:3])[:EVIDENCE_LIMIT]
        try:
            blob = json.dumps(evidence, default=str, separators=(",", ":"))
        except TypeError:
            blob = str(evidence)
        return blob[:EVIDENCE_LIMIT]
    return str(evidence).strip()[:EVIDENCE_LIMIT]


def _pillar_map(pillars: list[dict[str, Any]] | None) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in pillars or []:
        if isinstance(row, dict) and row.get("id"):
            out[canonical_pillar_id(row["id"])] = row
    return out


def catalyst_summary_from_brief(brief: dict[str, Any]) -> str:
    pillars = _pillar_map(brief.get("pillars") if isinstance(brief.get("pillars"), list) else [])
    catalyst = pillars.get("catalyst_significance") or {}
    summary = concise_evidence(catalyst.get("evidence"))
    if summary:
        return summary
    return ""


def reference_close_from_brief(brief: dict[str, Any]) -> float | None:
    pillars = _pillar_map(brief.get("pillars") if isinstance(brief.get("pillars"), list) else [])
    price_action = pillars.get("price_action_confirms") or {}
    raw_evidence = price_action.get("evidence")
    evidence: dict[str, Any] = raw_evidence if isinstance(raw_evidence, dict) else {}
    close = _finite(evidence.get("close"))
    if close is not None:
        return round(close, 4)
    for criterion in brief.get("criteria") or []:
        if not isinstance(criterion, dict):
            continue
        if criterion.get("id") in {"technical_alignment", "price_action"}:
            close = _finite(criterion.get("close"))
            if close is not None:
                return round(close, 4)
    return None


def suggested_stop_price(entry_price: float | None) -> float | None:
    if entry_price is None:
        return None
    return round(float(entry_price) * STOP_HELPER_MULT, 2)


def _check_from_subitem(item: Any) -> bool | None:
    if not isinstance(item, dict):
        return None
    score = item.get("score")
    if isinstance(score, bool) or score is None:
        return None
    try:
        number = float(score)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number >= 4


def inflection_from_pillar(row: dict[str, Any]) -> dict[str, Any]:
    evidence_raw = row.get("evidence")
    evidence: dict[str, Any] = evidence_raw if isinstance(evidence_raw, dict) else {}
    sub_items_raw = row.get("sub_items")
    sub_items: dict[str, Any] = sub_items_raw if isinstance(sub_items_raw, dict) else {}
    checks: dict[str, Any] = {}
    raw_checks_val = evidence.get("checks")
    raw_checks: dict[str, Any] = raw_checks_val if isinstance(raw_checks_val, dict) else {}
    for criterion_id, alias in P4_CHECK_MAP.items():
        if alias in raw_checks:
            checks[alias] = raw_checks.get(alias)
        elif criterion_id in raw_checks:
            checks[alias] = raw_checks.get(criterion_id)
        else:
            checks[alias] = _check_from_subitem(sub_items.get(criterion_id))
    shrinking = evidence.get("shrinking_revenue")
    latest_qoq = evidence.get("latest_qoq_pct")
    if shrinking is None and isinstance(latest_qoq, (int, float)):
        shrinking = float(latest_qoq) < 0
    return {
        "checks": checks,
        "pending_catalyst_tier": evidence.get("pending_catalyst_tier") or evidence.get("catalyst_tier"),
        "shrinking_revenue": shrinking,
        "tier1_shrinking_revenue_exception": evidence.get("tier1_shrinking_revenue_exception"),
        "shrinking_revenue_note": evidence.get("shrinking_revenue_note")
        or "Shrinking revenue is allowed only when a Tier 1 (binary) catalyst is pending.",
        "fail_reason": evidence.get("fail_reason") or evidence.get("reason"),
        "note": evidence.get("note"),
        "sub_items": sub_items,
    }


def _prefill_pillar(row: dict[str, Any], pillar_id: str) -> dict[str, Any]:
    score = row.get("score")
    passed = bool(row.get("passed")) if row.get("passed") is not None else bool(isinstance(score, int) and score >= 4)
    status = str(row.get("status") or ("measured" if score is not None else "unmeasured"))
    labels = pillar_labels()
    evidence_raw = row.get("evidence")
    payload: dict[str, Any] = {
        "id": pillar_id,
        "label": str(row.get("label") or labels.get(pillar_id) or pillar_id),
        "score": score if isinstance(score, int) else None,
        "status": status,
        "passed": passed,
        "evidence": concise_evidence(evidence_raw),
    }
    if is_pillar4_id(pillar_id):
        payload["inflection"] = inflection_from_pillar(row)
        payload["legacy_id"] = row.get("legacy_id") or "quality_growth_business"
    return payload


def prefill_journal_entry(ticker: str, catalyst_text: str | None = None) -> dict[str, Any]:
    """Build a read-only journal prefill from the cached research brief."""
    symbol = normalize_ticker(ticker)
    if symbol is None or not TICKER_RE.fullmatch(str(ticker or "").strip().upper()):
        raise JournalEntryError("invalid_ticker")
    if str(ticker).strip() != symbol:
        raise JournalEntryError("invalid_ticker")
    brief = build_research_brief(symbol)
    summary = (catalyst_text or "").strip() or catalyst_summary_from_brief(brief)
    classified = classify_catalyst_tier(text=summary or None)
    if classified.get("tier") not in (1, 2, 3, 4) and brief.get("catalyst_tier") in (1, 2, 3, 4):
        classified = classify_catalyst_tier(explicit_tier=brief.get("catalyst_tier"), text=summary or None)
    pillars_in = brief.get("pillars") if isinstance(brief.get("pillars"), list) else []
    by_id = _pillar_map(pillars_in)
    pillars = [_prefill_pillar(by_id.get(pillar_id) or {}, pillar_id) for pillar_id in PILLAR_ORDER]
    close = reference_close_from_brief(brief)
    load_catalyst_tiers_config()
    labels = pillar_labels()
    pillar4 = by_id.get(PILLAR_ORDER[-1]) or {}
    inflection = inflection_from_pillar(pillar4)
    return {
        "ticker": symbol,
        "catalyst": summary,
        "catalyst_tier": classified.get("tier"),
        "tier_label": classified.get("tier_label") or TIER_NAMES.get(classified.get("tier") or 0) or "Unclassified",
        "short_label": classified.get("short_label"),
        "pillar3_passes": bool(classified.get("pillar3_eligible")),
        "tier_rule_note": classified.get("rule_note"),
        "matched_by": classified.get("matched_by"),
        "pillars": pillars,
        "pillar_labels": labels,
        "pillar_4_label": pillar_4_label(),
        "pending_catalyst_tier": classified.get("tier") if classified.get("tier") in (1, 2, 3, 4) else brief.get("catalyst_tier"),
        "pillar4_inflection": inflection,
        "reference_close": close,
        "suggested_entry": close,
        "suggested_stop": suggested_stop_price(close),
        "stop_helper_pct": -12.0,
        "as_of": brief.get("as_of"),
        "brief_verdict": brief.get("verdict"),
        "display_only": True,
        "execution_enabled": False,
        "places_order": False,
        "llm_spend_usd": 0.0,
    }


def _raw_parts(path: Path) -> tuple[str, ...]:
    return tuple(part for part in Path(path).parts if part not in {"", "."})


def resolve_safe_journal_path(path: Path | str | None = None) -> Path:
    raw = configured_journal_path(path)
    if any(part == ".." for part in _raw_parts(raw)):
        raise JournalEntryError("journal_path_traversal")
    resolved = raw.expanduser()
    if not resolved.is_absolute():
        resolved = (Path.cwd() / resolved).resolve()
    else:
        resolved = resolved.resolve()
    if resolved.suffix.lower() != ".csv":
        raise JournalEntryError("journal_path_must_be_csv")
    parts = [part.lower() for part in resolved.parts]
    if any(part.startswith(".env") or part in {".secrets", "secrets"} for part in parts):
        raise JournalEntryError("journal_path_forbidden")
    name = resolved.name.lower()
    if name.startswith(".env") or "secret" in name:
        raise JournalEntryError("journal_path_forbidden")
    skill = SKILL_DIR.resolve()
    try:
        relative = resolved.relative_to(skill)
    except ValueError:
        relative = None
    if relative is not None:
        top = relative.parts[0] if relative.parts else ""
        if top in FORBIDDEN_DIR_NAMES:
            raise JournalEntryError("journal_path_forbidden")
    return resolved


def _optional_price(value: Any, field: str) -> float | None:
    if value is None or value == "":
        return None
    number = _finite(value)
    if number is None:
        raise JournalEntryError(f"{field}_must_be_numeric")
    if number <= 0:
        raise JournalEntryError(f"{field}_must_be_positive")
    return round(number, 4)


def _optional_trim_date(value: Any) -> str | None:
    if value is None or value == "":
        return None
    text = str(value).strip()[:10]
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as exc:
        raise JournalEntryError("trim_date_must_be_yyyy_mm_dd") from exc


def _pillar_payload(payload: dict[str, Any], index: int, pillar_id: str) -> dict[str, Any]:
    prefix = PILLAR_FIELD_PREFIX[pillar_id]
    nested = None
    pillars = payload.get("pillars")
    if isinstance(pillars, list):
        for row in pillars:
            if isinstance(row, dict) and canonical_pillar_id(row.get("id")) == pillar_id:
                nested = row
                break
        if nested is None and len(pillars) >= index:
            candidate = pillars[index - 1]
            if isinstance(candidate, dict):
                nested = candidate
    score_raw = payload.get(f"{prefix}_score")
    pass_raw = payload.get(f"{prefix}_pass")
    evidence_raw = payload.get(f"{prefix}_evidence")
    csv_key = PILLAR_CSV_KEYS[pillar_id]
    if score_raw is None:
        score_raw = payload.get(csv_key)
    if nested is not None:
        if score_raw is None:
            score_raw = nested.get("score")
        if pass_raw is None:
            pass_raw = nested.get("passed", nested.get("pass"))
        if evidence_raw is None:
            evidence_raw = nested.get("evidence")
    if pass_raw is None and evidence_raw is None and score_raw is None:
        raise JournalEntryError(f"{prefix}_required")
    passed = _as_bool(pass_raw)
    score = _as_score(score_raw)
    if passed is None and score is not None:
        passed = score >= 4
    if passed is None:
        raise JournalEntryError(f"{prefix}_pass_required")
    if evidence_raw is None:
        evidence_raw = ""
    return {
        "id": pillar_id,
        "score": score,
        "passed": passed,
        "evidence": concise_evidence(evidence_raw) if not isinstance(evidence_raw, str) else str(evidence_raw).strip()[:EVIDENCE_LIMIT],
    }


def validate_journal_payload(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise JournalEntryError("payload_must_be_object")
    ticker_raw = payload.get("ticker")
    symbol = normalize_ticker(str(ticker_raw).strip().upper() if ticker_raw is not None else "")
    if symbol is None:
        raise JournalEntryError("invalid_ticker")
    catalyst = str(payload.get("catalyst") or payload.get("catalyst_detail") or "").strip()
    if not catalyst:
        raise JournalEntryError("catalyst_required")
    tier_raw = payload.get("catalyst_tier")
    if isinstance(tier_raw, bool) or tier_raw is None or tier_raw == "":
        raise JournalEntryError("catalyst_tier_must_be_1_to_4")
    try:
        tier = int(tier_raw)
    except (TypeError, ValueError) as exc:
        raise JournalEntryError("catalyst_tier_must_be_1_to_4") from exc
    if tier not in (1, 2, 3, 4):
        raise JournalEntryError("catalyst_tier_must_be_1_to_4")
    confidence = str(payload.get("sam_confidence") or "").strip().lower()
    if confidence not in CONFIDENCE_VALUES:
        raise JournalEntryError("sam_confidence_must_be_high_medium_or_low")
    row_type = str(payload.get("row_type") or payload.get("entry_type") or "call").strip().lower() or "call"
    if row_type not in ROW_TYPES:
        raise JournalEntryError("row_type_must_be_call_or_theme_watch")
    pillars = [_pillar_payload(payload, index, pillar_id) for index, pillar_id in enumerate(PILLAR_ORDER, start=1)]
    pillars_passed = sum(1 for row in pillars if row["passed"])
    classified = classify_catalyst_tier(explicit_tier=tier, text=catalyst)
    all_four = pillars_passed == 4 and tier in (1, 2) and confidence == "high"
    notes = str(payload.get("notes") or "")
    catalyst_type = str(payload.get("catalyst_type") or classified.get("matched_value") or classified.get("catalyst_type") or "").strip()
    if not catalyst_type:
        catalyst_type = "catalyst"
    return {
        "row_type": row_type,
        "ticker": symbol,
        "catalyst": catalyst,
        "catalyst_type": catalyst_type,
        "catalyst_tier": tier,
        "tier_label": str(classified.get("tier_label") or TIER_NAMES.get(tier) or ""),
        "pillar3_passes": bool(classified.get("pillar3_eligible")),
        "pillars": pillars,
        "sam_confidence": confidence,
        "entry_price": _optional_price(payload.get("entry_price"), "entry_price"),
        "stop_price": _optional_price(payload.get("stop_price"), "stop_price"),
        "target_price": _optional_price(payload.get("target_price"), "target_price"),
        "trim_date": _optional_trim_date(payload.get("trim_date")),
        "notes": notes,
        "pillars_passed": pillars_passed,
        "all_four_high_confidence": all_four,
    }


def _score_text(score: int | None) -> str:
    return "" if score is None else str(score)


def _csv_row_from_entry(entry: dict[str, Any], fieldnames: list[str]) -> dict[str, str]:
    pillars = {canonical_pillar_id(row.get("id")): row for row in entry["pillars"]}
    logged_at = str(entry["logged_at"])
    date_logged = logged_at[:10] if logged_at else ""
    notes = str(entry["notes"] or "")
    extras = []
    if entry.get("stop_price") is not None and "stop_price" not in fieldnames:
        extras.append(f"stop {entry['stop_price']}")
    if entry.get("target_price") is not None and "target_price" not in fieldnames:
        extras.append(f"target {entry['target_price']}")
    if entry.get("trim_date") and "trim_date" not in fieldnames:
        extras.append(f"trim {entry['trim_date']}")
    if extras:
        notes = f"{notes} | {'; '.join(extras)}".strip(" |")
    mapped = {
        "entry_id": str(entry["entry_id"]),
        "entry_type": str(entry["row_type"]),
        "date_logged": date_logged,
        "logged_at": logged_at,
        "ticker": str(entry["ticker"]),
        "catalyst_type": sanitize_csv_text(entry.get("catalyst_type") or "catalyst"),
        "catalyst_detail": sanitize_csv_text(entry["catalyst"]),
        "catalyst": sanitize_csv_text(entry["catalyst"]),
        "catalyst_tier": str(entry["catalyst_tier"]),
        "tier_label": sanitize_csv_text(entry["tier_label"]),
        "pillar3_passes": "true" if entry["pillar3_passes"] else "false",
        "sam_confidence": str(entry["sam_confidence"]),
        "entry_date": date_logged,
        "entry_price": "" if entry["entry_price"] is None else str(entry["entry_price"]),
        "stop_price": "" if entry["stop_price"] is None else str(entry["stop_price"]),
        "target_price": "" if entry["target_price"] is None else str(entry["target_price"]),
        "trim_date": "" if not entry["trim_date"] else str(entry["trim_date"]),
        "notes": sanitize_csv_text(notes),
        "pillars_passed": str(entry["pillars_passed"]),
        "all_four_high_confidence": "true" if entry["all_four_high_confidence"] else "false",
        "pillar_capital_flows": _score_text((pillars.get("capital_flows") or {}).get("score")),
        "pillar_price_action": _score_text((pillars.get("price_action_confirms") or {}).get("score")),
        "pillar_catalyst_significance": _score_text((pillars.get("catalyst_significance") or {}).get("score")),
        "pillar_business_inflection": _score_text((pillars.get("business_about_to_inflect") or {}).get("score")),
        "pillar_quality_growth": _score_text((pillars.get("business_about_to_inflect") or {}).get("score")),
    }
    for index, pillar_id in enumerate(PILLAR_ORDER, start=1):
        pillar = pillars.get(pillar_id) or {}
        mapped[f"pillar{index}_score"] = _score_text(pillar.get("score") if isinstance(pillar.get("score"), int) else None)
        mapped[f"pillar{index}_pass"] = "true" if pillar.get("passed") else "false"
        mapped[f"pillar{index}_evidence"] = sanitize_csv_text(pillar.get("evidence") or "")
    return {field: mapped.get(field, "") for field in fieldnames}


def _entry_from_csv_row(raw: dict[str, Any]) -> dict[str, Any]:
    def _num(key: str) -> float | None:
        return _finite(raw.get(key))

    def _int(key: str) -> int | None:
        value = raw.get(key)
        if value is None or value == "":
            return None
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return None

    wave5 = bool(raw.get("catalyst_detail") or raw.get("date_logged") or raw.get("pillar_business_inflection") or raw.get("entry_type"))
    pillars = []
    if wave5:
        scores = {
            "capital_flows": _int("pillar_capital_flows") if raw.get("pillar_capital_flows") not in (None, "") else _int("pillar1_score"),
            "price_action_confirms": _int("pillar_price_action") if raw.get("pillar_price_action") not in (None, "") else _int("pillar2_score"),
            "catalyst_significance": _int("pillar_catalyst_significance")
            if raw.get("pillar_catalyst_significance") not in (None, "")
            else _int("pillar3_score"),
            "business_about_to_inflect": _int("pillar_business_inflection")
            if raw.get("pillar_business_inflection") not in (None, "")
            else (_int("pillar_quality_growth") if raw.get("pillar_quality_growth") not in (None, "") else _int("pillar4_score")),
        }
        for pillar_id in PILLAR_ORDER:
            score = scores.get(pillar_id)
            pillars.append(
                {
                    "id": pillar_id,
                    "score": score,
                    "passed": bool(isinstance(score, int) and score >= 4),
                    "evidence": "",
                }
            )
        catalyst = unsanitize_csv_text(raw.get("catalyst_detail") or raw.get("catalyst"))
        logged_at = str(raw.get("date_logged") or raw.get("logged_at") or "")
        row_type = str(raw.get("entry_type") or raw.get("row_type") or "call")
    else:
        for index, pillar_id in enumerate(PILLAR_ORDER, start=1):
            pillars.append(
                {
                    "id": pillar_id,
                    "score": _int(f"pillar{index}_score"),
                    "passed": bool(_as_bool(raw.get(f"pillar{index}_pass"))),
                    "evidence": unsanitize_csv_text(raw.get(f"pillar{index}_evidence")),
                }
            )
        catalyst = unsanitize_csv_text(raw.get("catalyst"))
        logged_at = str(raw.get("logged_at") or "")
        row_type = str(raw.get("row_type") or "call")
    pillars_passed = _int("pillars_passed")
    if pillars_passed is None:
        pillars_passed = sum(1 for row in pillars if row["passed"])
    classified = classify_catalyst_tier(
        explicit_tier=raw.get("catalyst_tier"),
        text=catalyst or None,
        catalyst_type=str(raw.get("catalyst_type") or "") or None,
    )
    return {
        "entry_id": str(raw.get("entry_id") or ""),
        "logged_at": logged_at,
        "row_type": row_type,
        "ticker": str(raw.get("ticker") or ""),
        "catalyst": catalyst,
        "catalyst_tier": classified.get("tier") if classified.get("tier") in (1, 2, 3, 4) else _int("catalyst_tier"),
        "tier_label": unsanitize_csv_text(raw.get("tier_label")) or str(classified.get("tier_label") or ""),
        "pillar3_passes": bool(_as_bool(raw.get("pillar3_passes")))
        if raw.get("pillar3_passes") not in (None, "")
        else bool(classified.get("pillar3_eligible")),
        "pillars": pillars,
        "sam_confidence": str(raw.get("sam_confidence") or ""),
        "entry_price": _num("entry_price"),
        "stop_price": _num("stop_price"),
        "target_price": _num("target_price"),
        "trim_date": str(raw.get("trim_date") or "") or None,
        "notes": unsanitize_csv_text(raw.get("notes")),
        "pillars_passed": pillars_passed or 0,
        "all_four_high_confidence": bool(_as_bool(raw.get("all_four_high_confidence"))),
        "places_order": False,
        "date_logged": str(raw.get("date_logged") or logged_at or "")[:10],
        "resolved": bool(_as_bool(raw.get("resolved"))) if raw.get("resolved") not in (None, "") else False,
        "ret_20d_pct": _num("ret_20d_pct"),
        "excess_20d_vs_spy_pct": _num("excess_20d_vs_spy_pct"),
        "sidecar_only": bool(_as_bool(raw.get("sidecar_only"))) if raw.get("sidecar_only") not in (None, "") else False,
    }


def _read_csv_table(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.is_file():
        return list(CSV_FIELDS), []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = [str(name) for name in (reader.fieldnames or []) if name]
        rows = [{str(key): ("" if value is None else str(value)) for key, value in row.items() if key} for row in reader]
    if not fieldnames:
        fieldnames = list(CSV_FIELDS)
    return fieldnames, rows


def _atomic_write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")
    with tmp_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp_path, path)


def append_journal_entry(payload: dict[str, Any], path: Path | None = None) -> dict[str, Any]:
    """Validate and append one journal row. Existing rows stay unchanged."""
    target = resolve_safe_journal_path(path)
    validated = validate_journal_payload(payload)
    entry = {
        **validated,
        "entry_id": str(uuid.uuid4()),
        "logged_at": utc_now_iso(),
        "places_order": False,
        "display_only": True,
    }
    fieldnames, existing = _read_csv_table(target)
    if not target.is_file():
        fieldnames = list(CSV_FIELDS)
    existing.append(_csv_row_from_entry(entry, fieldnames))
    _atomic_write_csv(target, fieldnames, existing)
    LOG.info("Appended catalyst journal entry %s for %s", entry["entry_id"], entry["ticker"])
    return entry


def list_recent_entries(limit: int = 20, path: Path | None = None) -> list[dict[str, Any]]:
    target = resolve_safe_journal_path(path)
    raw_rows: list[dict[str, Any]] = []
    if target.is_file():
        _fieldnames, raw_rows = _read_csv_table(target)
    try:
        from core.discretionary_calls import merged_journal_rows

        raw_rows = merged_journal_rows(csv_path=target)
    except Exception as exc:
        LOG.warning("Discretionary sidecar merge skipped: %s", exc)
    rows = [_entry_from_csv_row(row) for row in raw_rows]
    rows.reverse()
    cap = 20 if limit is None else int(limit)
    if cap < 1:
        cap = 1
    if cap > 200:
        cap = 200
    return rows[:cap]
