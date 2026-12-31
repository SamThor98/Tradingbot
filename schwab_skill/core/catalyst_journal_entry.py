"""Fast catalyst-call journal entry from cached research briefs.

Display and research only. Prefill reads a local research brief and classifies
the catalyst with the existing tier module. Appends go to an env-configured CSV
path. This module never places orders, never fetches paid data, and never
commits private journal rows.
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

from core.catalyst_tiers import TIER_NAMES, classify_catalyst_tier, load_catalyst_tiers_config
from core.four_pillars_config import canonical_pillar_id, pillar_4_label, pillar_labels
from core.research_brief_pillars import PILLAR_ORDER
from core.research_briefs import TICKER_RE, build_research_brief, normalize_ticker

LOG = logging.getLogger(__name__)

JOURNAL_PATH_ENV = "CATALYST_JOURNAL_PATH"
SKILL_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_DIR.parent
DEFAULT_JOURNAL_PATH = SKILL_DIR / "state" / "catalyst_journal.csv"
STOP_HELPER_MULT = 0.88
CONFIDENCE_VALUES = frozenset({"high", "medium", "low"})
ROW_TYPES = frozenset({"call", "theme_watch"})
FORMULA_PREFIXES = ("=", "+", "-", "@")
CSV_FIELDS: tuple[str, ...] = (
    "entry_id",
    "logged_at",
    "row_type",
    "ticker",
    "catalyst",
    "catalyst_tier",
    "tier_label",
    "pillar3_passes",
    "pillar1_score",
    "pillar1_pass",
    "pillar1_evidence",
    "pillar2_score",
    "pillar2_pass",
    "pillar2_evidence",
    "pillar3_score",
    "pillar3_pass",
    "pillar3_evidence",
    "pillar4_score",
    "pillar4_pass",
    "pillar4_evidence",
    "sam_confidence",
    "entry_price",
    "stop_price",
    "target_price",
    "trim_date",
    "notes",
    "pillars_passed",
    "all_four_high_confidence",
)
PILLAR_FIELD_PREFIX = {
    "capital_flows": "pillar1",
    "price_action_confirms": "pillar2",
    "catalyst_significance": "pillar3",
    "quality_growth_business": "pillar4",
}
FORBIDDEN_DIR_NAMES = frozenset({"tests", "core", "webapp", "scripts", "config"})
EVIDENCE_LIMIT = 400


class JournalEntryError(ValueError):
    """Validation or path error for a journal write/read."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def default_journal_path() -> Path:
    return DEFAULT_JOURNAL_PATH


def configured_journal_path(path: Path | str | None = None) -> Path:
    if path is not None:
        return Path(path)
    raw = (os.getenv(JOURNAL_PATH_ENV) or "").strip()
    if raw:
        return Path(raw)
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
    if canonical_pillar_id(pillar_id) == "quality_growth_business" and isinstance(evidence_raw, dict):
        payload["inflection"] = {
            "checks": evidence_raw.get("checks") or {},
            "pending_catalyst_tier": evidence_raw.get("pending_catalyst_tier"),
            "shrinking_revenue": evidence_raw.get("shrinking_revenue"),
            "tier1_shrinking_revenue_exception": evidence_raw.get("tier1_shrinking_revenue_exception"),
            "shrinking_revenue_note": evidence_raw.get("shrinking_revenue_note"),
            "fail_reason": evidence_raw.get("fail_reason"),
            "note": evidence_raw.get("note"),
        }
    return payload


def prefill_journal_entry(ticker: str, catalyst_text: str | None = None) -> dict[str, Any]:
    """Build a read-only journal prefill from the cached research brief."""
    symbol = normalize_ticker(ticker)
    if symbol is None or not TICKER_RE.fullmatch(str(ticker or "").strip().upper()):
        raise JournalEntryError("invalid_ticker")
    if str(ticker).strip() != symbol:
        raise JournalEntryError("invalid_ticker")
    brief = build_research_brief(symbol, catalyst_text=catalyst_text)
    summary = (catalyst_text or "").strip() or catalyst_summary_from_brief(brief)
    classified = classify_catalyst_tier(text=summary or None)
    classified_tier = classified.get("tier") if isinstance(classified.get("tier"), int) else None
    if classified_tier is not None and classified_tier != brief.get("pending_catalyst_tier"):
        brief = build_research_brief(symbol, catalyst_text=summary or None, catalyst_tier=classified_tier)
    pillars_in = brief.get("pillars") if isinstance(brief.get("pillars"), list) else []
    by_id = _pillar_map(pillars_in)
    pillars = [_prefill_pillar(by_id.get(pillar_id) or {}, pillar_id) for pillar_id in PILLAR_ORDER]
    close = reference_close_from_brief(brief)
    load_catalyst_tiers_config()
    labels = pillar_labels()
    pillar4 = by_id.get("quality_growth_business") or {}
    raw_pillar4_evidence = pillar4.get("evidence")
    pillar4_evidence: dict[str, Any] = raw_pillar4_evidence if isinstance(raw_pillar4_evidence, dict) else {}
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
        "pending_catalyst_tier": brief.get("pending_catalyst_tier"),
        "pillar4_inflection": {
            "checks": pillar4_evidence.get("checks") or {},
            "pending_catalyst_tier": pillar4_evidence.get("pending_catalyst_tier"),
            "shrinking_revenue": pillar4_evidence.get("shrinking_revenue"),
            "tier1_shrinking_revenue_exception": pillar4_evidence.get("tier1_shrinking_revenue_exception"),
            "shrinking_revenue_note": pillar4_evidence.get("shrinking_revenue_note"),
            "fail_reason": pillar4_evidence.get("fail_reason"),
            "note": pillar4_evidence.get("note"),
        },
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
    skill = SKILL_DIR.resolve()
    try:
        relative = resolved.relative_to(skill)
    except ValueError:
        relative = None
    if relative is not None:
        top = relative.parts[0] if relative.parts else ""
        if top in FORBIDDEN_DIR_NAMES:
            raise JournalEntryError("journal_path_forbidden")
        if top != "state" and _is_under_repo(resolved):
            # Runtime journal stays in gitignored state/ or outside the repo.
            if top not in {"state"}:
                raise JournalEntryError("journal_path_forbidden")
    elif _is_under_repo(resolved):
        # Repo paths outside schwab_skill/state are refused so private rows
        # cannot land on a tracked file.
        state_root = (SKILL_DIR / "state").resolve()
        try:
            resolved.relative_to(state_root)
        except ValueError as exc:
            raise JournalEntryError("journal_path_forbidden") from exc
    return resolved


def _is_under_repo(path: Path) -> bool:
    try:
        path.resolve().relative_to(REPO_ROOT.resolve())
        return True
    except ValueError:
        return False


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
    if passed is None:
        raise JournalEntryError(f"{prefix}_pass_required")
    if evidence_raw is None:
        raise JournalEntryError(f"{prefix}_evidence_required")
    return {
        "score": _as_score(score_raw),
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
    catalyst = str(payload.get("catalyst") or "").strip()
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
    row_type = str(payload.get("row_type") or "call").strip().lower() or "call"
    if row_type not in ROW_TYPES:
        raise JournalEntryError("row_type_must_be_call_or_theme_watch")
    pillars = [_pillar_payload(payload, index, pillar_id) for index, pillar_id in enumerate(PILLAR_ORDER, start=1)]
    pillars_passed = sum(1 for row in pillars if row["passed"])
    classified = classify_catalyst_tier(explicit_tier=tier, text=catalyst)
    all_four = pillars_passed == 4 and tier in (1, 2) and confidence == "high"
    notes = str(payload.get("notes") or "")
    return {
        "row_type": row_type,
        "ticker": symbol,
        "catalyst": catalyst,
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


def _csv_row_from_entry(entry: dict[str, Any]) -> dict[str, str]:
    pillars = entry["pillars"]
    row = {
        "entry_id": str(entry["entry_id"]),
        "logged_at": str(entry["logged_at"]),
        "row_type": str(entry["row_type"]),
        "ticker": str(entry["ticker"]),
        "catalyst": sanitize_csv_text(entry["catalyst"]),
        "catalyst_tier": str(entry["catalyst_tier"]),
        "tier_label": sanitize_csv_text(entry["tier_label"]),
        "pillar3_passes": "true" if entry["pillar3_passes"] else "false",
        "sam_confidence": str(entry["sam_confidence"]),
        "entry_price": "" if entry["entry_price"] is None else str(entry["entry_price"]),
        "stop_price": "" if entry["stop_price"] is None else str(entry["stop_price"]),
        "target_price": "" if entry["target_price"] is None else str(entry["target_price"]),
        "trim_date": "" if not entry["trim_date"] else str(entry["trim_date"]),
        "notes": sanitize_csv_text(entry["notes"]),
        "pillars_passed": str(entry["pillars_passed"]),
        "all_four_high_confidence": "true" if entry["all_four_high_confidence"] else "false",
    }
    for index, pillar in enumerate(pillars, start=1):
        row[f"pillar{index}_score"] = "" if pillar["score"] is None else str(pillar["score"])
        row[f"pillar{index}_pass"] = "true" if pillar["passed"] else "false"
        row[f"pillar{index}_evidence"] = sanitize_csv_text(pillar["evidence"])
    return row


def _entry_from_csv_row(raw: dict[str, Any]) -> dict[str, Any]:
    def _num(key: str) -> float | None:
        return _finite(raw.get(key))

    def _int(key: str) -> int | None:
        value = raw.get(key)
        if value is None or value == "":
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    pillars = []
    for index, pillar_id in enumerate(PILLAR_ORDER, start=1):
        pillars.append(
            {
                "id": pillar_id,
                "score": _int(f"pillar{index}_score"),
                "passed": bool(_as_bool(raw.get(f"pillar{index}_pass"))),
                "evidence": unsanitize_csv_text(raw.get(f"pillar{index}_evidence")),
            }
        )
    return {
        "entry_id": str(raw.get("entry_id") or ""),
        "logged_at": str(raw.get("logged_at") or ""),
        "row_type": str(raw.get("row_type") or "call"),
        "ticker": str(raw.get("ticker") or ""),
        "catalyst": unsanitize_csv_text(raw.get("catalyst")),
        "catalyst_tier": _int("catalyst_tier"),
        "tier_label": unsanitize_csv_text(raw.get("tier_label")),
        "pillar3_passes": bool(_as_bool(raw.get("pillar3_passes"))),
        "pillars": pillars,
        "sam_confidence": str(raw.get("sam_confidence") or ""),
        "entry_price": _num("entry_price"),
        "stop_price": _num("stop_price"),
        "target_price": _num("target_price"),
        "trim_date": str(raw.get("trim_date") or "") or None,
        "notes": unsanitize_csv_text(raw.get("notes")),
        "pillars_passed": _int("pillars_passed") or 0,
        "all_four_high_confidence": bool(_as_bool(raw.get("all_four_high_confidence"))),
        "places_order": False,
    }


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return [dict(row) for row in reader]


def _atomic_write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(path.name + ".tmp")
    with tmp_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(CSV_FIELDS), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in CSV_FIELDS})
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp_path, path)


def append_journal_entry(payload: dict[str, Any], path: Path | None = None) -> dict[str, Any]:
    """Validate and append one journal row. Never places an order."""
    target = resolve_safe_journal_path(path)
    validated = validate_journal_payload(payload)
    entry = {
        **validated,
        "entry_id": str(uuid.uuid4()),
        "logged_at": utc_now_iso(),
        "places_order": False,
        "display_only": True,
    }
    existing = _read_csv_rows(target)
    existing.append(_csv_row_from_entry(entry))
    _atomic_write_csv(target, existing)
    LOG.info("Appended catalyst journal entry %s for %s", entry["entry_id"], entry["ticker"])
    return entry


def list_recent_entries(limit: int = 20, path: Path | None = None) -> list[dict[str, Any]]:
    target = resolve_safe_journal_path(path)
    if not target.is_file():
        return []
    rows = [_entry_from_csv_row(row) for row in _read_csv_rows(target)]
    rows.reverse()
    cap = 20 if limit is None else int(limit)
    if cap < 1:
        cap = 1
    if cap > 200:
        cap = 200
    return rows[:cap]
