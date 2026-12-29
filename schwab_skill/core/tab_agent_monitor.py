"""Read-only monitor for tab agents, the overnight lab, and Grok.

Answers four operator questions from stored evidence: assigned task, shared
objective, last work, and whether a prompt is waiting, drifted, or stale.
This module does not score books, promote prompts, or place orders.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from core.tab_agent import (
    STATUS_PENDING,
    STATUS_SHADOW,
    PromptRegistry,
    get_tab_agent,
    load_attributions,
    parse_dt,
    utc_now_iso,
)
from core.tab_agent_contract import missing_anchors
from core.tab_agent_objective import load_objective
from core.tab_agent_override import TABS
from core.tab_agent_replay import is_decision_prompt, load_samples
from core.tab_agent_review import read_verdict

LOG = logging.getLogger(__name__)

STALE_AFTER_DAYS = 3
LAST_DECISIONS = 5
LAST_PACKETS = 8
LAST_SCAN_VOTES = 6
EXCERPT_CHARS = 220
LAB_REPORT_DIR = ".tab_agent_lab/reports"
LAB_PID_FILE = ".tab_agent_lab/lab.pid"
PACKET_FILE = "decision_packets.json"

_META_PREFIX = re.compile(r"^\s*Failure mode:", re.IGNORECASE)
_SHORT_CALL = re.compile(
    r"\b(?:go short|short the|buy puts?|buy calls?|inverse etf)\b",
    re.IGNORECASE,
)
_MAX_POSITIONS = re.compile(r"\bmax(?:imum)?\s+8\s+positions\b", re.IGNORECASE)
_TOKEN_LINE = re.compile(
    r"Tokens:\s*(?P<tokens>\d+)\s+spend_usd=(?P<spend>[0-9.]+)",
    re.IGNORECASE,
)
_DECISION_LINE = re.compile(
    r"Decisions:\s*parsed=(?P<parsed>\d+)\s+parse_failure=(?P<parse_failure>\d+)"
    r"\s+api_error=(?P<api_error>\d+)\s+budget_skip=(?P<budget_skip>\d+)",
    re.IGNORECASE,
)
_STOPPED_LINE = re.compile(r"Stopped early:\s*(?P<reason>\S+)", re.IGNORECASE)
_SHADOW_LINE = re.compile(r"Shadow:\s*installed=(?P<installed>True|False)", re.IGNORECASE)
_NIGHT_HEADING = re.compile(r"Overnight prompt lab\s+(?P<night>\d{4}-\d{2}-\d{2})")

_TAB_ENABLED = {
    "today": "get_tab_agent_today_enabled",
    "debate": "get_tab_agent_debate_enabled",
    "research": "get_tab_agent_research_enabled",
    "backtest": "get_tab_agent_backtest_enabled",
    "system": "get_tab_agent_system_enabled",
}
_SCAN_TABS = frozenset({"today", "debate", "research"})


def _excerpt(text: str, limit: int = EXCERPT_CHARS) -> str:
    body = " ".join(str(text or "").split())
    if len(body) <= limit:
        return body
    return body[: limit - 1].rstrip() + "…"


def _task_from_prompt(text: str) -> str:
    body = " ".join(str(text or "").split())
    if not body:
        return "No live prompt text."
    for sep in (". ", "? ", "! "):
        if sep in body:
            return body.split(sep, 1)[0].strip() + sep.strip()
    return _excerpt(body, 140)


def _tab_enabled(tab_id: str, skill_dir: Path) -> bool:
    getter_name = _TAB_ENABLED.get(tab_id)
    if not getter_name:
        return False
    try:
        import config

        getter = getattr(config, getter_name)
        return bool(getter(skill_dir))
    except Exception as exc:
        LOG.warning("Tab enable flag unreadable for %s: %s", tab_id, exc)
        return False


def _objective_flags(text: str) -> list[str]:
    flags: list[str] = []
    body = str(text or "")
    if _META_PREFIX.search(body):
        flags.append("meta_prefix")
    if _SHORT_CALL.search(body) and "never" not in body.lower() and "not a short" not in body.lower():
        flags.append("short_language")
    if _MAX_POSITIONS.search(body):
        flags.append("max_positions")
    lowered = body.lower()
    if "penalize market cap" in lowered and "do not penalize market cap" not in lowered:
        flags.append("market_cap_penalty")
    return flags


def _latest_lab_report(skill_dir: Path) -> Path | None:
    root = skill_dir / LAB_REPORT_DIR
    if not root.exists():
        return None
    reports = sorted(path for path in root.glob("????-??-??.md") if path.is_file())
    return reports[-1] if reports else None


def _parse_lab_report(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        LOG.warning("Lab report unreadable %s: %s", path, exc)
        return {"path": path.name, "readable": False}
    night_match = _NIGHT_HEADING.search(text)
    token_match = _TOKEN_LINE.search(text)
    decision_match = _DECISION_LINE.search(text)
    stopped_match = _STOPPED_LINE.search(text)
    shadows = [match.group("installed") == "True" for match in _SHADOW_LINE.finditer(text)]
    return {
        "path": path.name,
        "readable": True,
        "night_id": night_match.group("night") if night_match else path.stem,
        "tokens": int(token_match.group("tokens")) if token_match else None,
        "spend_usd": float(token_match.group("spend")) if token_match else None,
        "parsed": int(decision_match.group("parsed")) if decision_match else None,
        "parse_failure": int(decision_match.group("parse_failure")) if decision_match else None,
        "api_error": int(decision_match.group("api_error")) if decision_match else None,
        "budget_skip": int(decision_match.group("budget_skip")) if decision_match else None,
        "stopped_early": stopped_match.group("reason") if stopped_match else None,
        "shadows_installed": any(shadows) if shadows else False,
        "tabs_reported": len(shadows),
    }


def _lab_status(skill_dir: Path) -> dict[str, Any]:
    from config import get_tab_agent_lab_enabled
    from core.tab_agent_lab import pid_alive

    enabled = False
    try:
        enabled = bool(get_tab_agent_lab_enabled(skill_dir))
    except Exception as exc:
        LOG.warning("Lab enable flag unreadable: %s", exc)
    pid = None
    running = False
    pid_path = skill_dir / LAB_PID_FILE
    if pid_path.exists():
        try:
            pid = int(pid_path.read_text(encoding="utf-8").strip() or "0")
        except (OSError, ValueError):
            pid = None
        if pid:
            running = bool(pid_alive(pid))
    report_path = _latest_lab_report(skill_dir)
    report = _parse_lab_report(report_path) if report_path else None
    flags: list[str] = []
    if running:
        status = "running"
    elif report:
        status = "idle"
        if report.get("parse_failure"):
            flags.append("parse_failures")
        if report.get("api_error"):
            flags.append("api_error")
    elif enabled:
        status = "stale"
        flags.append("no_report")
    else:
        status = "off"
    return {
        "id": "lab",
        "kind": "lab",
        "task": "Mutate rival prompts overnight against the shared risk-adjusted objective. Live text stays until the governor or you promote it.",
        "enabled": enabled,
        "running": running,
        "pid": pid if running else None,
        "status": status,
        "flags": flags,
        "report": report,
        "orders_touched": False,
    }


def _grok_status(skill_dir: Path) -> dict[str, Any]:
    from config import get_grok_agent_mode, get_grok_agent_model

    mode = "off"
    model = ""
    try:
        mode = str(get_grok_agent_mode(skill_dir) or "off")
        model = str(get_grok_agent_model(skill_dir) or "")
    except Exception as exc:
        LOG.warning("Grok mode unreadable: %s", exc)
    status = "off" if mode == "off" else "on_task"
    return {
        "id": "grok",
        "kind": "grok",
        "task": "Advisory specialist review. Does not score scans or place orders.",
        "mode": mode,
        "model": model,
        "enabled": mode != "off",
        "status": status,
        "flags": [] if mode != "off" else ["mode_off"],
        "orders_touched": False,
    }


def _index_attributions(rows: list[dict[str, Any]]) -> dict[tuple[str, str], list[dict[str, Any]]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        key = (str(row.get("tab_id") or ""), str(row.get("prompt_key") or ""))
        grouped.setdefault(key, []).append(row)
    return grouped


def _index_replay(rows: list[dict[str, Any]]) -> dict[tuple[str, str], list[dict[str, Any]]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        tab_id = str(row.get("tab_id") or "")
        prompt_key = str(row.get("prompt_key") or "")
        grouped.setdefault((tab_id, prompt_key), []).append(row)
        versions = row.get("prompt_versions")
        if isinstance(versions, dict):
            for member in versions:
                grouped.setdefault((tab_id, str(member)), []).append(row)
    return grouped


def _last_activity(rows: list[dict[str, Any]], replay_rows: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
    if rows:
        latest = max(rows, key=lambda row: str(row.get("created_at") or row.get("day") or ""))
        return {
            "day": latest.get("day"),
            "ticker": latest.get("ticker"),
            "created_at": latest.get("created_at"),
            "role": latest.get("role"),
            "n": len(rows),
            "source": "attribution",
        }
    replay_rows = replay_rows or []
    if not replay_rows:
        return None
    latest = max(replay_rows, key=lambda row: str(row.get("created_at") or row.get("as_of") or ""))
    return {
        "day": latest.get("as_of"),
        "ticker": latest.get("ticker"),
        "created_at": latest.get("created_at") or latest.get("as_of"),
        "role": latest.get("role"),
        "n": len(replay_rows),
        "source": "replay",
    }


def _decision_rows(rows: list[dict[str, Any]], version_id: str | None) -> list[dict[str, Any]]:
    chosen = rows
    if version_id:
        matched = [row for row in rows if str(row.get("version_id") or "") == version_id]
        if matched:
            chosen = matched
        else:
            combo = [
                row
                for row in rows
                if version_id in str(row.get("version_id") or "")
                or version_id in json.dumps(row.get("prompt_versions") or {})
            ]
            if combo:
                chosen = combo
    ordered = sorted(chosen, key=lambda row: str(row.get("as_of") or row.get("created_at") or ""), reverse=True)
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for row in ordered:
        key = (str(row.get("ticker") or ""), str(row.get("as_of") or ""), str(row.get("decision") or ""))
        if key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "ticker": row.get("ticker"),
                "as_of": row.get("as_of"),
                "decision": row.get("decision"),
                "realized_return_pct": row.get("realized_return_pct"),
                "source": row.get("source") or "replay",
                "scored": row.get("scored", True),
            }
        )
        if len(out) >= LAST_DECISIONS:
            break
    return out


def _load_packets(skill_dir: Path) -> list[dict[str, Any]]:
    path = skill_dir / PACKET_FILE
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Decision packet store unreadable: %s", exc)
        return []
    packets = payload.get("packets") if isinstance(payload, dict) else None
    if not isinstance(packets, list):
        return []
    return [row for row in packets if isinstance(row, dict)]


def _recent_packets(packets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ordered = sorted(packets, key=lambda row: str(row.get("created_at") or ""), reverse=True)
    out: list[dict[str, Any]] = []
    for row in ordered:
        refs = row.get("refs") if isinstance(row.get("refs"), dict) else {}
        out.append(
            {
                "ticker": row.get("ticker"),
                "kind": row.get("kind"),
                "created_at": row.get("created_at"),
                "verdict": refs.get("verdict"),
                "prompt_key": refs.get("prompt_key"),
                "rationale": _excerpt(str(refs.get("rationale") or ""), 160),
            }
        )
        if len(out) >= LAST_PACKETS:
            break
    return out


def _scan_votes(last_scan: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not isinstance(last_scan, dict):
        return []
    signals = last_scan.get("signals")
    if not isinstance(signals, list):
        return []
    out: list[dict[str, Any]] = []
    for signal in signals:
        if not isinstance(signal, dict):
            continue
        ticker = str(signal.get("ticker") or signal.get("symbol") or "").upper()
        miro = signal.get("mirofish_result") if isinstance(signal.get("mirofish_result"), dict) else {}
        votes = signal.get("agent_votes") or miro.get("agent_votes") or []
        if not ticker or not isinstance(votes, list):
            continue
        compact = []
        for vote in votes:
            if not isinstance(vote, dict):
                continue
            compact.append(
                {
                    "name": vote.get("name"),
                    "score": vote.get("score", vote.get("conviction_score")),
                    "reason": _excerpt(str(vote.get("reason") or ""), 120),
                    "key_drivers": vote.get("key_drivers") if isinstance(vote.get("key_drivers"), list) else [],
                }
            )
        if compact:
            out.append({"ticker": ticker, "votes": compact})
        if len(out) >= LAST_SCAN_VOTES:
            break
    return out


def _candidate_row(
    skill_dir: Path,
    tab_id: str,
    version: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if not version:
        return None
    text = str(version.get("text") or "")
    version_id = str(version.get("id") or "")
    prompt_key = str(version.get("prompt_key") or "")
    verdict = read_verdict(skill_dir, tab_id, version_id)
    missing = missing_anchors(tab_id, prompt_key, text)
    flags = _objective_flags(text)
    if missing:
        flags.append("contract_broken")
    if verdict and verdict.get("verdict") == "reject" and version.get("status") in {STATUS_PENDING, STATUS_SHADOW}:
        flags.append("reject_still_open")
    return {
        "id": version_id,
        "status": version.get("status"),
        "prompt_key": prompt_key,
        "excerpt": _excerpt(text),
        "rationale": version.get("rationale"),
        "created_at": version.get("created_at"),
        "missing_anchors": missing,
        "flags": flags,
        "review": None
        if verdict is None
        else {
            "verdict": verdict.get("verdict"),
            "reviewer": verdict.get("reviewer"),
            "notes": _excerpt(str(verdict.get("notes") or ""), 240),
        },
    }


def _agent_status(
    *,
    enabled: bool,
    flags: list[str],
    last_activity: dict[str, Any] | None,
    tab_id: str,
    now: datetime,
) -> str:
    drifted = any(flag in flags for flag in ("contract_broken", "meta_prefix", "short_language", "reject_still_open"))
    waiting = "waiting_for_you" in flags
    if drifted:
        return "drifted"
    if waiting:
        return "waiting_for_you"
    if not enabled:
        return "off"
    if tab_id in _SCAN_TABS:
        stamp = None
        if last_activity:
            stamp = parse_dt(last_activity.get("created_at")) or parse_dt(last_activity.get("day"))
        if stamp is None or now - stamp > timedelta(days=STALE_AFTER_DAYS):
            return "stale"
    return "on_task"


def _debate_live_text(skill_dir: Path, live: dict[str, Any] | None) -> tuple[str, list[str]]:
    registry = PromptRegistry(skill_dir)
    versions = live.get("prompt_versions") if isinstance(live, dict) else None
    members = versions if isinstance(versions, dict) else {}
    chunks: list[str] = []
    missing: list[str] = []
    from core.debate_tab_agent import DEBATE_PROMPT_KEYS

    for key in (*DEBATE_PROMPT_KEYS, "quality"):
        version_id = str(members.get(key) or "")
        row = registry.get("debate", version_id) if version_id else registry.live_version("debate", key)
        text = str((row or {}).get("text") or "")
        if text:
            chunks.append(f"{key}: {text}")
        missing.extend(missing_anchors("debate", key, text))
    return " ".join(chunks), missing


def _prompt_workers(
    skill_dir: Path,
    *,
    attributions: dict[tuple[str, str], list[dict[str, Any]]],
    replay: dict[tuple[str, str], list[dict[str, Any]]],
    now: datetime,
) -> list[dict[str, Any]]:
    workers: list[dict[str, Any]] = []
    for tab_id in TABS:
        enabled = _tab_enabled(tab_id, skill_dir)
        try:
            status = get_tab_agent(tab_id).status(skill_dir)
        except Exception as exc:
            LOG.warning("Tab agent status failed for %s: %s", tab_id, exc)
            workers.append(
                {
                    "id": tab_id,
                    "kind": "tab",
                    "tab_id": tab_id,
                    "prompt_key": None,
                    "task": "Tab agent status could not be loaded.",
                    "enabled": enabled,
                    "status": "drifted",
                    "flags": ["status_error"],
                    "error": str(exc),
                }
            )
            continue
        for group in status.get("prompts") or []:
            if not isinstance(group, dict):
                continue
            prompt_key = str(group.get("prompt_key") or "")
            live = group.get("live") if isinstance(group.get("live"), dict) else None
            live_text = str((live or {}).get("text") or "")
            live_id = str((live or {}).get("id") or "")
            missing = missing_anchors(tab_id, prompt_key, live_text) if live else ["missing_live"]
            if tab_id == "debate" and prompt_key == "combination":
                live_text, missing = _debate_live_text(skill_dir, live)
            flags = _objective_flags(live_text)
            if missing:
                flags.append("contract_broken")
            shadow = _candidate_row(skill_dir, tab_id, group.get("shadow") if isinstance(group.get("shadow"), dict) else None)
            pending = [
                row
                for row in (
                    _candidate_row(skill_dir, tab_id, item)
                    for item in (group.get("pending") or [])
                    if isinstance(item, dict)
                )
                if row
            ]
            candidates = [row for row in [shadow, *pending] if row]
            for candidate in candidates:
                flags.extend(candidate.get("flags") or [])
                review = candidate.get("review")
                if review is None or review.get("reviewer") != "sam":
                    flags.append("waiting_for_you")
            replay_rows = replay.get((tab_id, prompt_key), [])
            activity = _last_activity(attributions.get((tab_id, prompt_key), []), replay_rows)
            decisions = _decision_rows(replay_rows, live_id or None)
            uniq_flags = list(dict.fromkeys(flags))
            decision_prompt = is_decision_prompt(tab_id, prompt_key)
            status = _agent_status(
                enabled=enabled,
                flags=uniq_flags,
                last_activity=activity,
                tab_id=tab_id,
                now=now,
            )
            if status == "stale" and not decision_prompt:
                status = "on_task" if enabled else "off"
            task = _task_from_prompt(live_text)
            if tab_id == "debate" and prompt_key == "combination":
                task = "Score the debate committee and choose long or cash from the seat scores."
            workers.append(
                {
                    "id": f"{tab_id}/{prompt_key}",
                    "kind": "prompt",
                    "tab_id": tab_id,
                    "prompt_key": prompt_key,
                    "task": task,
                    "decision_prompt": decision_prompt,
                    "enabled": enabled,
                    "status": status,
                    "flags": uniq_flags,
                    "live": None
                    if live is None
                    else {
                        "id": live_id,
                        "excerpt": _excerpt(live_text),
                        "missing_anchors": missing,
                        "contract_ok": not missing,
                    },
                    "candidates": candidates,
                    "last_activity": activity,
                    "last_decisions": decisions,
                    "orders_touched": False,
                }
            )
    return workers


def _summary(workers: list[dict[str, Any]], lab: dict[str, Any], grok: dict[str, Any]) -> dict[str, Any]:
    counts = {
        "agents": len(workers),
        "on_task": 0,
        "waiting_for_you": 0,
        "drifted": 0,
        "stale": 0,
        "off": 0,
    }
    attention: list[str] = []
    for worker in workers:
        status = str(worker.get("status") or "")
        flags = worker.get("flags") or []
        if status in counts:
            counts[status] += 1
        if "waiting_for_you" in flags and status != "waiting_for_you":
            counts["waiting_for_you"] += 1
        if status in {"waiting_for_you", "drifted", "stale"}:
            attention.append(f"{worker.get('id')}: {status}")
    if lab.get("running"):
        attention.append("lab: running")
    elif "parse_failures" in (lab.get("flags") or []):
        report = lab.get("report") or {}
        attention.append(f"lab: {report.get('parse_failure')} parse failures on {report.get('night_id')}")
    if grok.get("mode") not in {None, "off"}:
        attention.append(f"grok: {grok.get('mode')}")
    counts["attention"] = attention
    return counts


def build_agent_monitor(
    skill_dir: Path | str,
    *,
    last_scan: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build the operator monitor payload. Read-only. Does not place orders."""
    root = Path(skill_dir)
    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None:
        clock = clock.replace(tzinfo=timezone.utc)
    objective = load_objective(root).as_dict()
    workers = _prompt_workers(
        root,
        attributions=_index_attributions(load_attributions(root)),
        replay=_index_replay(load_samples(root)),
        now=clock,
    )
    lab = _lab_status(root)
    grok = _grok_status(root)
    packets = _recent_packets(_load_packets(root))
    as_of = utc_now_iso()
    return {
        "orders_touched": False,
        "as_of": as_of,
        "objective": {
            "id": objective.get("id"),
            "statement": objective.get("statement"),
            "metric": objective.get("metric"),
            "long_only": objective.get("long_only"),
            "cash_is_scored": objective.get("cash_is_scored"),
            "market_cap_penalty": objective.get("market_cap_penalty"),
            "horizon_days": objective.get("horizon_days"),
            "drawdown_guardrail": objective.get("drawdown_guardrail"),
        },
        "summary": _summary(workers, lab, grok),
        "lab": lab,
        "grok": grok,
        "workers": workers,
        "recent_packets": packets,
        "last_scan_votes": _scan_votes(last_scan),
        "notes": [
            "Live persona JSON is not stored on the attribution log. Last scored decisions come from replay.",
            "Approve, reject, and rollback stay on the Tab agents panel. This monitor does not place orders.",
        ],
        "provenance": {
            "source": "tab_agent_registry+attributions+replay+lab_report+decision_packets",
            "as_of": as_of,
            "confidence": "high",
            "is_stale": False,
        },
    }
