"""Sam's discretionary trade-call journal.

Four questions, each with a 1-5 score and a confidence. New calls live in a
hash-chained sidecar so private notes stay out of git and the public anchor.
The existing catalyst CSV is never rewritten. Observation only: logging a
call never places an order.
"""

from __future__ import annotations

import csv
import logging
import math
import os
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from core.catalyst_journal_entry import configured_journal_path, resolve_safe_journal_path
from core.catalyst_tiers import classify_catalyst_tier
from core.discretionary_call_ledger import (
    GENESIS,
    CallLedger,
    CallLedgerError,
    ledger_lock,
    utc_now_iso,
    verify_file,
)
from core.research_briefs import TICKER_RE, normalize_ticker

LOG = logging.getLogger(__name__)

CHICAGO = ZoneInfo("America/Chicago")
CALLS_PATH_ENV = "DISCRETIONARY_CALLS_PATH"
LIVE_LEDGER_DIR = Path(r"C:\TB_data\forward_ledger")
EVAL_CLOCK_DATE = date(2026, 12, 29)
QUESTION_IDS = (
    "capital_flows",
    "price_action",
    "catalyst_significance",
    "business_inflection",
)
QUESTION_LABELS = {
    "capital_flows": "Capital flowing in",
    "price_action": "Price action confirming",
    "catalyst_significance": "Catalyst significance",
    "business_inflection": "Business about to inflect",
}
CONFIDENCE_VALUES = frozenset({"high", "medium", "low"})
STOP_TIER_PCT = {1: 0.25, 2: 0.12, 3: 0.12, 4: 0.12}
NOTE_LIMIT = 1000
CATALYST_TYPE_LIMIT = 80
SKILL_DIR = Path(__file__).resolve().parents[1]


class DiscretionaryCallError(ValueError):
    """Validation or path error for a discretionary call."""


def chicago_today() -> date:
    return datetime.now(CHICAGO).date()


def parse_utc(value: Any) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def chicago_date_of(value: Any) -> date | None:
    stamp = parse_utc(value) if not isinstance(value, datetime) else value
    if stamp is None:
        return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(CHICAGO).date()


def _strict_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None or value == "":
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            return None
        return int(value)
    text = str(value).strip()
    if not text:
        return None
    body = text[1:] if text[:1] in {"+", "-"} else text
    if not body.isdigit():
        return None
    return int(text)


def default_calls_path(csv_path: Path | str | None = None) -> Path:
    configured = (os.getenv(CALLS_PATH_ENV) or "").strip()
    if configured:
        return Path(configured)
    csv_hint = Path(csv_path) if csv_path is not None else None
    if csv_hint is None:
        csv_configured = (os.getenv("CATALYST_JOURNAL_CSV_PATH") or "").strip()
        if csv_configured:
            csv_hint = Path(csv_configured)
    if csv_hint is not None:
        resolved_csv = csv_hint.expanduser()
        try:
            resolved_csv = resolved_csv.resolve()
        except OSError:
            resolved_csv = resolved_csv
        live_inputs = (LIVE_LEDGER_DIR / "inputs").resolve() if LIVE_LEDGER_DIR.exists() else LIVE_LEDGER_DIR / "inputs"
        if resolved_csv.parent == live_inputs or LIVE_LEDGER_DIR in resolved_csv.parents:
            return LIVE_LEDGER_DIR / "discretionary_calls.jsonl"
        return resolved_csv.parent / "discretionary_calls.jsonl"
    if LIVE_LEDGER_DIR.is_dir():
        return LIVE_LEDGER_DIR / "discretionary_calls.jsonl"
    return SKILL_DIR / "data" / "discretionary_calls.jsonl"


def resolve_safe_calls_path(path: Path | str | None = None, csv_path: Path | str | None = None) -> Path:
    raw = Path(path) if path is not None else default_calls_path(csv_path)
    if any(part == ".." for part in raw.parts):
        raise DiscretionaryCallError("calls_path_traversal")
    resolved = raw.expanduser()
    if not resolved.is_absolute():
        resolved = (Path.cwd() / resolved).resolve()
    else:
        resolved = resolved.resolve()
    if resolved.suffix.lower() != ".jsonl":
        raise DiscretionaryCallError("calls_path_must_be_jsonl")
    parts = [part.lower() for part in resolved.parts]
    if any(part.startswith(".env") or part in {".secrets", "secrets"} for part in parts):
        raise DiscretionaryCallError("calls_path_forbidden")
    name = resolved.name.lower()
    if name.startswith(".env") or "secret" in name:
        raise DiscretionaryCallError("calls_path_forbidden")
    return resolved


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _as_score(value: Any, field: str) -> int:
    score = _strict_int(value)
    if score is None or score < 1 or score > 5:
        raise DiscretionaryCallError(f"{field}_must_be_1_to_5")
    return score


def _optional_score(value: Any) -> int | None:
    score = _strict_int(value)
    if score is None or score < 1 or score > 5:
        return None
    return score


def _as_confidence(value: Any, field: str) -> str:
    text = str(value or "").strip().lower()
    if text not in CONFIDENCE_VALUES:
        raise DiscretionaryCallError(f"{field}_must_be_high_medium_or_low")
    return text


def _optional_confidence(value: Any) -> str | None:
    text = str(value or "").strip().lower()
    return text if text in CONFIDENCE_VALUES else None


def _parse_date(value: Any, field: str) -> str:
    if value is None or str(value).strip() == "":
        parsed = chicago_today()
    else:
        text = str(value).strip()[:10]
        try:
            parsed = date.fromisoformat(text)
        except ValueError as exc:
            raise DiscretionaryCallError(f"{field}_must_be_yyyy_mm_dd") from exc
    if parsed > chicago_today():
        raise DiscretionaryCallError("date_cannot_be_future")
    return parsed.isoformat()


def _optional_price(value: Any) -> float | None:
    if value is None or value == "":
        return None
    number = _finite(value)
    if number is None:
        raise DiscretionaryCallError("entry_must_be_numeric")
    if number <= 0:
        raise DiscretionaryCallError("entry_must_be_positive")
    return round(number, 4)


def _question_payload(payload: dict[str, Any], question_id: str) -> dict[str, Any]:
    nested = None
    questions = payload.get("questions")
    if isinstance(questions, list):
        for row in questions:
            if isinstance(row, dict) and str(row.get("id") or "") == question_id:
                nested = row
                break
    elif isinstance(questions, dict):
        raw = questions.get(question_id)
        if isinstance(raw, dict):
            nested = raw
    score_raw = payload.get(f"{question_id}_score")
    conf_raw = payload.get(f"{question_id}_confidence")
    if nested is not None:
        if score_raw is None:
            score_raw = nested.get("score")
        if conf_raw is None:
            conf_raw = nested.get("confidence")
    return {
        "id": question_id,
        "score": _as_score(score_raw, f"{question_id}_score"),
        "confidence": _as_confidence(conf_raw, f"{question_id}_confidence"),
    }


def validate_call_payload(payload: dict[str, Any], *, require_scores: bool = True) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise DiscretionaryCallError("payload_must_be_object")
    ticker_raw = payload.get("ticker")
    symbol = normalize_ticker(str(ticker_raw).strip().upper() if ticker_raw is not None else "")
    if symbol is None or not TICKER_RE.fullmatch(symbol):
        raise DiscretionaryCallError("invalid_ticker")
    call_date = _parse_date(payload.get("date") or payload.get("call_date") or payload.get("date_logged"), "date")
    stop_raw = payload.get("stop_tier") if payload.get("stop_tier") not in (None, "") else payload.get("catalyst_tier")
    stop_tier = _strict_int(stop_raw)
    if stop_tier not in STOP_TIER_PCT:
        raise DiscretionaryCallError("stop_tier_must_be_1_to_4")
    catalyst_type = str(payload.get("catalyst_type") or payload.get("type") or "").strip()
    if not catalyst_type:
        raise DiscretionaryCallError("catalyst_type_required")
    if len(catalyst_type) > CATALYST_TYPE_LIMIT:
        raise DiscretionaryCallError("catalyst_type_too_long")
    questions: list[dict[str, Any]] = []
    if require_scores:
        questions = [_question_payload(payload, question_id) for question_id in QUESTION_IDS]
    note = str(payload.get("note") or payload.get("notes") or "")
    if len(note) > NOTE_LIMIT:
        raise DiscretionaryCallError("note_too_long")
    client_token = str(payload.get("client_token") or payload.get("idempotency_key") or "").strip()
    if client_token and (len(client_token) > 80 or not all(ch.isalnum() or ch in "-_" for ch in client_token)):
        raise DiscretionaryCallError("client_token_invalid")
    classified = classify_catalyst_tier(explicit_tier=stop_tier, text=catalyst_type)
    entry_raw = payload.get("entry") if payload.get("entry") not in (None, "") else payload.get("entry_price")
    entry_price = _optional_price(entry_raw)
    return {
        "ticker": symbol,
        "call_date": call_date,
        "entry_price": entry_price,
        "entry_rule": "explicit_price" if entry_price is not None else "next_session_open",
        "stop_tier": stop_tier,
        "stop_pct": STOP_TIER_PCT[stop_tier],
        "catalyst_type": catalyst_type,
        "catalyst_tier": classified.get("tier") if classified.get("tier") in (1, 2, 3, 4) else stop_tier,
        "questions": questions,
        "note": note,
        "client_token": client_token or None,
        "overall_conviction": payload.get("overall_conviction"),
    }


def call_defaults(ticker: str | None = None) -> dict[str, Any]:
    symbol = ""
    if ticker:
        symbol = normalize_ticker(str(ticker).strip().upper()) or ""
        if not symbol:
            raise DiscretionaryCallError("invalid_ticker")
    return {
        "ticker": symbol,
        "date": chicago_today().isoformat(),
        "entry": None,
        "entry_blank_means": "next_session_open",
        "stop_tier": None,
        "catalyst_type": "",
        "questions": [
            {"id": qid, "label": QUESTION_LABELS[qid], "score": None, "confidence": None} for qid in QUESTION_IDS
        ],
        "note": "",
        "places_order": False,
        "model_scores_prefilled": False,
    }


def _call_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [row for row in rows if row.get("record_type") == "call"]


def _outcome_map(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        if row.get("record_type") != "outcome":
            continue
        entry_id = str(row.get("entry_id") or "")
        if not entry_id:
            continue
        horizon = int(row.get("horizon") or 0)
        bucket = out.setdefault(entry_id, {})
        bucket[horizon] = row
    return out


def _existing_token(rows: list[dict[str, Any]], token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    for row in rows:
        if row.get("record_type") == "call" and row.get("client_token") == token:
            return row
    return None


def _existing_seed(rows: list[dict[str, Any]], source_entry_id: str) -> dict[str, Any] | None:
    for row in rows:
        if row.get("record_type") == "call" and row.get("source_entry_id") == source_entry_id:
            return row
    return None


def public_call(row: dict[str, Any], outcomes: dict[int, dict[str, Any]] | None = None) -> dict[str, Any]:
    questions = row.get("questions") if isinstance(row.get("questions"), list) else []
    by_id = {str(item.get("id")): item for item in questions if isinstance(item, dict)}
    outcome_20 = (outcomes or {}).get(20) or {}
    resolved = bool(outcome_20.get("resolved_20d"))
    payload = {
        "entry_id": row.get("entry_id"),
        "ticker": row.get("ticker"),
        "date_logged": row.get("call_date"),
        "call_date": row.get("call_date"),
        "logged_at": row.get("logged_at"),
        "catalyst_type": row.get("catalyst_type"),
        "catalyst_tier": row.get("stop_tier") or row.get("catalyst_tier"),
        "stop_tier": row.get("stop_tier"),
        "entry_price": row.get("entry_price"),
        "entry_rule": row.get("entry_rule"),
        "note": row.get("note") or "",
        "notes": row.get("note") or "",
        "questions": [
            {
                "id": qid,
                "label": QUESTION_LABELS[qid],
                "score": (by_id.get(qid) or {}).get("score"),
                "confidence": (by_id.get(qid) or {}).get("confidence"),
            }
            for qid in QUESTION_IDS
        ],
        "pillar_capital_flows": (by_id.get("capital_flows") or {}).get("score"),
        "pillar_price_action": (by_id.get("price_action") or {}).get("score"),
        "pillar_catalyst_significance": (by_id.get("catalyst_significance") or {}).get("score"),
        "pillar_business_inflection": (by_id.get("business_inflection") or {}).get("score"),
        "seeded": bool(row.get("seeded")),
        "prospective": bool(row.get("prospective")),
        "overall_conviction": row.get("overall_conviction"),
        "places_order": False,
        "row_type": "call",
        "entry_type": "call",
        "resolved": resolved,
        "resolved_20d": resolved,
        "stop_hit": outcome_20.get("stop_hit") if resolved else None,
        "r_multiple": outcome_20.get("r_multiple") if resolved else None,
        "ret_20d": outcome_20.get("ret") if resolved else None,
        "excess_20d_vs_spy": outcome_20.get("excess_vs_spy") if resolved else None,
        "excess_20d_vs_iwm": outcome_20.get("excess_vs_iwm") if resolved else None,
        "excess_20d_vs_rsp": outcome_20.get("excess_vs_rsp") if resolved else None,
        "excess_20d_vs_spy_pct": None
        if not resolved or outcome_20.get("excess_vs_spy") is None
        else float(outcome_20["excess_vs_spy"]) * 100.0,
    }
    outcome_60 = (outcomes or {}).get(60) or {}
    if outcome_60.get("resolved_60d"):
        payload["ret_60d"] = outcome_60.get("ret")
        payload["resolved_60d"] = True
    else:
        payload["ret_60d"] = None
        payload["resolved_60d"] = False
    return payload


def append_call(payload: dict[str, Any], path: Path | None = None) -> dict[str, Any]:
    target = resolve_safe_calls_path(path)
    validated = validate_call_payload(payload, require_scores=True)
    with ledger_lock(target):
        ledger = CallLedger(target)
        rows = ledger.load_verified()
        duplicate = _existing_token(rows, validated.get("client_token"))
        if duplicate is not None:
            return public_call(duplicate, _outcome_map(rows).get(str(duplicate.get("entry_id"))))
        logged_at = utc_now_iso()
        call_date = date.fromisoformat(validated["call_date"])
        logged_day = chicago_date_of(logged_at) or chicago_today()
        entry = {
            "record_type": "call",
            "entry_id": str(uuid.uuid4()),
            "logged_at": logged_at,
            "call_date": validated["call_date"],
            "ticker": validated["ticker"],
            "entry_price": validated["entry_price"],
            "entry_rule": validated["entry_rule"],
            "stop_tier": validated["stop_tier"],
            "stop_pct": validated["stop_pct"],
            "catalyst_type": validated["catalyst_type"],
            "catalyst_tier": validated["catalyst_tier"],
            "questions": validated["questions"],
            "note": validated["note"],
            "client_token": validated["client_token"],
            "seeded": False,
            "prospective": call_date == logged_day,
            "overall_conviction": None,
            "places_order": False,
            "source": "discretionary_call",
        }
        saved = ledger.append(entry, rows)
        LOG.info("Appended discretionary call %s for %s", saved["entry_id"], saved["ticker"])
        return public_call(saved)


def list_calls(limit: int = 50, path: Path | None = None) -> list[dict[str, Any]]:
    target = resolve_safe_calls_path(path)
    if not target.is_file():
        return []
    check = verify_file(target)
    if not check.get("ok"):
        raise DiscretionaryCallError(f"calls_chain_invalid:{check.get('error')}")
    from core.discretionary_call_ledger import read_rows

    rows = read_rows(target)
    outcomes = _outcome_map(rows)
    calls = [public_call(row, outcomes.get(str(row.get("entry_id")))) for row in _call_rows(rows)]
    calls.reverse()
    cap = 50 if limit is None else int(limit)
    cap = 1 if cap < 1 else min(cap, 500)
    return calls[:cap]


def load_ledger_rows(path: Path | None = None, csv_path: Path | str | None = None) -> list[dict[str, Any]]:
    target = resolve_safe_calls_path(path, csv_path=csv_path)
    if not target.is_file():
        return []
    check = verify_file(target)
    if not check.get("ok"):
        raise DiscretionaryCallError(f"calls_chain_invalid:{check.get('error')}")
    from core.discretionary_call_ledger import read_rows

    return read_rows(target)


def sidecar_head(path: Path | None = None) -> dict[str, Any]:
    target = resolve_safe_calls_path(path)
    check = verify_file(target) if target.is_file() else {"ok": True, "rows": 0, "head_hash": GENESIS}
    if not check.get("ok"):
        raise DiscretionaryCallError(f"calls_chain_invalid:{check.get('error')}")
    return {
        "path": str(target),
        "rows": int(check.get("rows") or 0),
        "head_hash": check.get("head_hash") or GENESIS,
        "ok": True,
    }


def _csv_rows(csv_path: Path) -> list[dict[str, str]]:
    if not csv_path.is_file():
        return []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [{str(k): ("" if v is None else str(v)) for k, v in row.items() if k} for row in csv.DictReader(handle)]


def _theme_watch(row: dict[str, str]) -> bool:
    return str(row.get("entry_type") or "").strip().lower() == "theme_watch"


def _overall_conviction(row: dict[str, str]) -> str | None:
    notes = str(row.get("notes") or "")
    marker = "Sam conviction "
    if marker in notes:
        tail = notes.split(marker, 1)[1].strip()
        token = tail.split()[0].rstrip(",;") if tail else ""
        return token or None
    conf = str(row.get("sam_confidence") or "").strip()
    return conf or None


def seed_from_journal(
    csv_path: Path | str | None = None,
    calls_path: Path | str | None = None,
) -> dict[str, Any]:
    """Idempotently copy existing ticker calls into the sidecar.

    Does not invent per-question scores, confidences, entry prices, or stop
    tiers. Theme watches without a ticker are skipped.
    """
    journal = resolve_safe_journal_path(csv_path) if csv_path is not None else configured_journal_path()
    target = resolve_safe_calls_path(calls_path)
    source_rows = _csv_rows(Path(journal))
    added = 0
    skipped_theme = 0
    skipped_existing = 0
    skipped_no_ticker = 0
    with ledger_lock(target):
        ledger = CallLedger(target)
        rows = ledger.load_verified()
        for raw in source_rows:
            if _theme_watch(raw):
                skipped_theme += 1
                continue
            ticker = str(raw.get("ticker") or "").strip().upper()
            if not ticker:
                skipped_no_ticker += 1
                continue
            source_id = str(raw.get("entry_id") or "").strip()
            if not source_id:
                continue
            if _existing_seed(rows, source_id) is not None:
                skipped_existing += 1
                continue
            call_date = str(raw.get("date_logged") or raw.get("entry_date") or "")[:10]
            try:
                parsed_date = date.fromisoformat(call_date) if call_date else None
            except ValueError:
                parsed_date = None
            questions = []
            csv_scores = {
                "capital_flows": _optional_score(raw.get("pillar_capital_flows") or raw.get("pillar1_score")),
                "price_action": _optional_score(raw.get("pillar_price_action") or raw.get("pillar2_score")),
                "catalyst_significance": _optional_score(
                    raw.get("pillar_catalyst_significance") or raw.get("pillar3_score")
                ),
                "business_inflection": _optional_score(
                    raw.get("pillar_business_inflection")
                    or raw.get("pillar_quality_growth")
                    or raw.get("pillar4_score")
                ),
            }
            # Preserve scores only when the CSV already recorded them. Never invent.
            for qid in QUESTION_IDS:
                questions.append(
                    {
                        "id": qid,
                        "score": csv_scores[qid],
                        "confidence": None,
                    }
                )
            entry_price = _finite(raw.get("entry_price"))
            payload = {
                "record_type": "call",
                "entry_id": source_id,
                "source_entry_id": source_id,
                "logged_at": utc_now_iso(),
                "call_date": parsed_date.isoformat() if parsed_date else None,
                "ticker": ticker,
                "entry_price": None if entry_price is None or entry_price <= 0 else round(entry_price, 4),
                "entry_rule": "explicit_price" if entry_price and entry_price > 0 else None,
                "stop_tier": None,
                "stop_pct": None,
                "catalyst_type": str(raw.get("catalyst_type") or "").strip() or None,
                "catalyst_tier": None,
                "questions": questions,
                "note": str(raw.get("notes") or ""),
                "client_token": f"seed:{source_id}",
                "seeded": True,
                "prospective": bool(parsed_date and parsed_date >= EVAL_CLOCK_DATE),
                "overall_conviction": _overall_conviction(raw),
                "places_order": False,
                "source": "catalyst_journal_seed",
                "catalyst_detail": str(raw.get("catalyst_detail") or ""),
            }
            ledger.append(payload, rows)
            added += 1
    return {
        "ok": True,
        "added": added,
        "skipped_existing": skipped_existing,
        "skipped_theme_watch": skipped_theme,
        "skipped_no_ticker": skipped_no_ticker,
        "csv": str(journal),
        "calls": str(target),
        "places_order": False,
    }


def merged_journal_rows(csv_path: Path | None = None, calls_path: Path | None = None) -> list[dict[str, Any]]:
    """CSV journal rows plus sidecar calls, without duplicating seeded ids."""
    journal = Path(csv_path) if csv_path is not None else configured_journal_path()
    csv_rows = _csv_rows(journal) if journal.is_file() else []
    try:
        sidecar = load_ledger_rows(calls_path, csv_path=journal)
    except (DiscretionaryCallError, CallLedgerError):
        sidecar = []
    outcomes = _outcome_map(sidecar)
    by_id = {str(row.get("entry_id") or ""): row for row in csv_rows if row.get("entry_id")}
    merged: list[dict[str, Any]] = [dict(row) for row in csv_rows]
    seen = set(by_id)
    for row in _call_rows(sidecar):
        entry_id = str(row.get("entry_id") or "")
        public = public_call(row, outcomes.get(entry_id))
        overlay = {
            "entry_id": entry_id,
            "entry_type": "call",
            "date_logged": public.get("date_logged") or "",
            "ticker": public.get("ticker") or "",
            "catalyst_type": public.get("catalyst_type") or "",
            "catalyst_detail": row.get("catalyst_detail") or public.get("catalyst_type") or "",
            "entry_price": "" if public.get("entry_price") is None else str(public.get("entry_price")),
            "notes": public.get("note") or "",
            "pillar_capital_flows": ""
            if public.get("pillar_capital_flows") is None
            else str(public.get("pillar_capital_flows")),
            "pillar_price_action": ""
            if public.get("pillar_price_action") is None
            else str(public.get("pillar_price_action")),
            "pillar_catalyst_significance": ""
            if public.get("pillar_catalyst_significance") is None
            else str(public.get("pillar_catalyst_significance")),
            "pillar_business_inflection": ""
            if public.get("pillar_business_inflection") is None
            else str(public.get("pillar_business_inflection")),
            "catalyst_tier": "" if public.get("stop_tier") is None else str(public.get("stop_tier")),
            "seeded": public.get("seeded"),
            "prospective": public.get("prospective"),
            "overall_conviction": public.get("overall_conviction"),
            "sidecar_only": entry_id not in by_id,
        }
        if public.get("resolved"):
            overlay["ret_20d_pct"] = "" if public.get("ret_20d") is None else str(float(public["ret_20d"]) * 100.0)
            overlay["excess_20d_vs_spy_pct"] = (
                "" if public.get("excess_20d_vs_spy_pct") is None else str(public.get("excess_20d_vs_spy_pct"))
            )
            overlay["outcome"] = "stop" if public.get("stop_hit") is True else "held"
            overlay["resolved"] = True
        if public.get("resolved_60d") and public.get("ret_60d") is not None:
            overlay["ret_60d_pct"] = str(float(public["ret_60d"]) * 100.0)
        if entry_id in seen:
            for index, existing in enumerate(merged):
                if str(existing.get("entry_id") or "") == entry_id:
                    combined = dict(existing)
                    for key, value in overlay.items():
                        if value not in (None, "") or key in {"seeded", "prospective", "resolved"}:
                            if combined.get(key) in (None, "") or key in {
                                "ret_20d_pct",
                                "excess_20d_vs_spy_pct",
                                "ret_60d_pct",
                                "outcome",
                                "resolved",
                                "seeded",
                                "prospective",
                                "overall_conviction",
                            }:
                                combined[key] = value
                    merged[index] = combined
                    break
            continue
        merged.append(overlay)
        seen.add(entry_id)
    return merged
