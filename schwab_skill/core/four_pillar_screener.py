"""Daily four-pillar candidate screener for the Ready Bench desk.

Combines the capital-flow snapshot, research-brief pillars, and catalyst
tiers into one ranked list. Display and research only. Reads local caches,
spends $0, never places orders, and never sends Discord unless the silence
rule is explicitly lifted.
"""

from __future__ import annotations

import json
import logging
import math
import os
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.capital_flow_scanner import chicago_now, in_close_blackout, load_latest_snapshot
from core.catalyst_tiers import (
    SHORT_LABELS,
    TIER_NAMES,
    classify_catalyst_tier,
    enforce_pillar3_tier_gate,
)
from core.four_pillars_config import (
    PILLAR4_ID,
    is_pillar4_id,
    pillar_label_payload,
)
from core.research_brief_pillars import PILLAR_ORDER, all_four_pillars_pass, pillar_row_by_id
from core.research_briefs import BENCH_TICKERS, build_research_brief, load_filing_intel, normalize_ticker

LOG = logging.getLogger(__name__)

SCHEMA_ID = "four_pillar_screener_v1"
SKILL_DIR = Path(__file__).resolve().parents[1]
FLOW_TOP_DEFAULT = 40
DISCORD_MAX_ITEMS_DEFAULT = 10
OUTPUT_ENV = "FOUR_PILLAR_SCREENER_OUTPUT"
TICKERS_ENV = "FOUR_PILLAR_TICKERS"
BENCH_PATH_ENV = "READY_BENCH_CONFIG_PATH"
DISCORD_ENABLED_ENV = "FOUR_PILLAR_DISCORD_ENABLED"
WEBHOOK_ENV = "DISCORD_WEBHOOK_URL"
DEFAULT_OUTPUT_RELATIVE = Path("state") / "four_pillar_candidates.json"
DEFAULT_BENCH_RELATIVE = Path("config") / "ready_bench.json"
TRUE_TOKENS = frozenset({"1", "true", "yes", "on"})
PILLAR_STATE_KEYS: tuple[str, ...] = ("p1_flow", "p2_price", "p3_catalyst", "p4_quality")
PILLAR_ID_TO_STATE: dict[str, str] = {
    "capital_flows": "p1_flow",
    "price_action_confirms": "p2_price",
    "catalyst_significance": "p3_catalyst",
    "quality_growth_business": "p4_quality",
    "business_about_to_inflect": "p4_quality",
    "pillar_4": "p4_quality",
    PILLAR4_ID: "p4_quality",
}
CAVEATS: tuple[str, ...] = (
    "Research and display only. Not a trade recommendation.",
    "Reads local caches. Missing inputs stay unmeasured. Paid data is never fetched.",
    "Discord hook stays disabled unless FOUR_PILLAR_DISCORD_ENABLED is explicitly on.",
)

BriefBuilder = Callable[[str], dict[str, Any]]
FilingLoader = Callable[[str], dict[str, Any]]
DiscordPoster = Callable[[str, dict[str, Any]], Any]


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _truthy(value: str | None) -> bool:
    return str(value or "").strip().lower() in TRUE_TOKENS


def output_path_from_env(override: str | Path | None = None) -> Path:
    raw = override if override not in (None, "") else os.environ.get(OUTPUT_ENV)
    if raw not in (None, ""):
        return Path(str(raw))
    return SKILL_DIR / DEFAULT_OUTPUT_RELATIVE


def bench_config_path_from_env(override: str | Path | None = None) -> Path:
    raw = override if override not in (None, "") else os.environ.get(BENCH_PATH_ENV)
    if raw not in (None, ""):
        return Path(str(raw))
    return SKILL_DIR / DEFAULT_BENCH_RELATIVE


def discord_hook_enabled(*, enabled: bool | None = None) -> bool:
    """Silence rule: env must be explicitly on. Default is off even if a webhook exists."""
    env_raw = os.environ.get(DISCORD_ENABLED_ENV)
    env_on = _truthy(env_raw) if env_raw not in (None, "") else False
    if not env_on:
        return False
    if enabled is False:
        return False
    return True


def _normalize_symbol(value: Any) -> str | None:
    if not isinstance(value, str):
        value = str(value or "")
    return normalize_ticker(value.strip().upper()) if value else None


def _tickers_from_ready_bench_payload(payload: Any) -> list[str]:
    found: list[str] = []

    def _add(item: Any) -> None:
        if isinstance(item, str):
            symbol = _normalize_symbol(item)
        elif isinstance(item, dict):
            symbol = _normalize_symbol(item.get("ticker") or item.get("symbol"))
        else:
            symbol = None
        if symbol and symbol not in found:
            found.append(symbol)

    if isinstance(payload, list):
        for item in payload:
            _add(item)
        return found
    if not isinstance(payload, dict):
        return found
    for key in ("tickers", "bench", "members", "ready_bench", "symbols"):
        raw = payload.get(key)
        if isinstance(raw, list):
            for item in raw:
                _add(item)
    return found


def load_ready_bench_tickers(path: str | Path | None = None) -> list[str]:
    target = bench_config_path_from_env(path)
    if target.is_file():
        try:
            payload = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            LOG.warning("Ready Bench config unreadable: %s", exc)
            payload = None
        tickers = _tickers_from_ready_bench_payload(payload)
        if tickers:
            return tickers
    return list(BENCH_TICKERS)


def env_extra_tickers(raw: str | None = None) -> list[str]:
    text = raw if raw is not None else (os.environ.get(TICKERS_ENV) or "")
    found: list[str] = []
    for part in str(text).split(","):
        symbol = _normalize_symbol(part)
        if symbol and symbol not in found:
            found.append(symbol)
    return found


def flow_composite_score(row: dict[str, Any] | None) -> float | None:
    if not isinstance(row, dict):
        return None
    for key in ("composite_score", "flow_score"):
        number = _finite(row.get(key))
        if number is not None:
            return number
    return None


def flow_metrics_from_row(row: dict[str, Any] | None) -> dict[str, Any]:
    payload = row if isinstance(row, dict) else {}
    up_down = _finite(payload.get("up_down_volume_ratio"))
    if up_down is None:
        up_down = _finite(payload.get("up_down_vol_ratio_20d"))
    accum = payload.get("accumulation_days")
    if accum is None:
        accum = payload.get("accum_days_20d")
    absorbed = payload.get("level_absorbed")
    if absorbed is None:
        absorbed = payload.get("absorbed_levels_count")
    if absorbed is None:
        absorbed = payload.get("top_absorbed_level")
    return {
        "composite_score": flow_composite_score(payload),
        "up_down_volume_ratio": up_down,
        "accumulation_days": accum if accum is not None else None,
        "level_absorbed": absorbed if absorbed is not None else None,
        "as_of": payload.get("as_of"),
    }


def top_flow_candidates(snapshot: dict[str, Any] | None, *, top: int = FLOW_TOP_DEFAULT) -> list[dict[str, Any]]:
    rows = [row for row in ((snapshot or {}).get("rows") or []) if isinstance(row, dict)]
    def _flow_sort_key(row: dict[str, Any]) -> tuple[float, str]:
        score = flow_composite_score(row)
        return (-(score if score is not None else -1.0), str(row.get("ticker") or ""))

    ranked = sorted(rows, key=_flow_sort_key)
    cap = max(0, int(top))
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in ranked:
        symbol = _normalize_symbol(row.get("ticker"))
        if not symbol or symbol in seen:
            continue
        seen.add(symbol)
        out.append(row)
        if len(out) >= cap:
            break
    return out


def merge_candidate_universe(
    *,
    flow_snapshot: dict[str, Any] | None = None,
    bench_tickers: list[str] | None = None,
    extra_tickers: list[str] | None = None,
    flow_top: int = FLOW_TOP_DEFAULT,
) -> list[str]:
    ordered: list[str] = []
    seen: set[str] = set()

    def _add(symbol: str | None) -> None:
        if symbol and symbol not in seen:
            seen.add(symbol)
            ordered.append(symbol)

    for row in top_flow_candidates(flow_snapshot, top=flow_top):
        _add(_normalize_symbol(row.get("ticker")))
    for ticker in bench_tickers if bench_tickers is not None else load_ready_bench_tickers():
        _add(_normalize_symbol(ticker))
    extras = extra_tickers if extra_tickers is not None else env_extra_tickers()
    for ticker in extras:
        _add(_normalize_symbol(ticker))
    return ordered


def classify_catalyst(
    catalyst_type: str | None = None,
    text: str | None = None,
    explicit_tier: int | str | None = None,
    form_type: str | None = None,
) -> dict[str, Any]:
    """Prompt-facing alias for the catalyst-tier classifier."""
    return classify_catalyst_tier(
        catalyst_type=catalyst_type,
        text=text,
        explicit_tier=explicit_tier,
        form_type=form_type,
    )


def pillar3_passes(raw_score: int | None, tier: int | None) -> bool:
    """Pillar 3 can pass only on Tier 1 or Tier 2."""
    _gated, passed, _note = enforce_pillar3_tier_gate(raw_score, tier)
    return bool(passed)


def catalyst_tier_rank(tier: int | None) -> int:
    if tier == 1:
        return 1
    if tier == 2:
        return 2
    return 9


def _pillar_map(brief: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    pillars = (brief or {}).get("pillars") or []
    out: dict[str, dict[str, Any]] = {}
    if not isinstance(pillars, list):
        return out
    rows = [row for row in pillars if isinstance(row, dict)]
    for row in rows:
        if row.get("id"):
            out[str(row["id"])] = row
    p4 = pillar_row_by_id(rows, PILLAR4_ID)
    if p4:
        out[PILLAR4_ID] = p4
        out["quality_growth_business"] = p4
        out["pillar_4"] = p4
    return out


def _attach_pillar_labels(payload: dict[str, Any]) -> dict[str, Any]:
    payload.update(pillar_label_payload())
    return payload


def _pillar_status(row: dict[str, Any] | None) -> str:
    if not isinstance(row, dict):
        return "unmeasured"
    score = row.get("score")
    status = str(row.get("status") or "")
    if score is None or status == "unmeasured":
        return "unmeasured"
    if bool(row.get("passed")) or (isinstance(score, int) and score >= 4):
        return "pass"
    return "fail"


def _pillar_summary(row: dict[str, Any] | None, fallback: str) -> str:
    if not isinstance(row, dict):
        return fallback
    raw_evidence = row.get("evidence")
    evidence: dict[str, Any] = raw_evidence if isinstance(raw_evidence, dict) else {}
    note = evidence.get("note") or evidence.get("reason") or row.get("label")
    score = row.get("score")
    if score is None:
        return str(note or fallback)
    return f"score {score}" + (f"; {note}" if note else "")


def latest_catalyst_inputs(
    brief: dict[str, Any] | None,
    filing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    events: list[dict[str, Any]] = []
    filings: list[dict[str, Any]] = []
    if isinstance(filing, dict):
        events.extend(row for row in (filing.get("events") or []) if isinstance(row, dict))
        filings.extend(row for row in (filing.get("filings") or []) if isinstance(row, dict))
    catalyst = _pillar_map(brief).get("catalyst_significance") or {}
    raw_evidence = catalyst.get("evidence")
    evidence: dict[str, Any] = raw_evidence if isinstance(raw_evidence, dict) else {}
    if not events:
        events.extend(row for row in (evidence.get("events") or []) if isinstance(row, dict))
    latest_event = events[0] if events else {}
    latest_filing = filings[0] if filings else {}
    text_parts = [
        str(latest_event.get("summary") or ""),
        str(latest_event.get("change_type") or ""),
        str(latest_event.get("evidence") or ""),
        " ".join(str(item) for item in (latest_event.get("tags") or []) if item),
    ]
    text = " ".join(part for part in text_parts if part).strip()
    form_type = str(latest_filing.get("form") or latest_event.get("form") or latest_event.get("form_type") or "") or None
    items = str(latest_filing.get("items") or latest_event.get("items") or "")
    if form_type and items and "2.02" in items and "2.02" not in form_type:
        form_type = f"{form_type} Item 2.02"
    catalyst_type = str(latest_event.get("catalyst_type") or latest_event.get("change_type") or "") or None
    explicit = latest_event.get("catalyst_tier")
    return {
        "text": text or None,
        "form_type": form_type,
        "catalyst_type": catalyst_type,
        "explicit_tier": explicit if explicit in (1, 2, 3, 4) else None,
        "summary": str(latest_event.get("summary") or text or "") or None,
    }


def _instant_pass_from_brief(
    brief: dict[str, Any] | None,
    *,
    catalyst_tier: int | None = None,
) -> tuple[bool, list[str]]:
    payload = brief if isinstance(brief, dict) else {}
    reasons = [str(item) for item in (payload.get("instant_pass_reasons") or []) if str(item).strip()]
    rules = payload.get("instant_pass_rules") or []
    if isinstance(rules, list):
        for rule in rules:
            if isinstance(rule, dict) and rule.get("triggered"):
                rule_id = str(rule.get("id") or "").strip()
                if rule_id and rule_id not in reasons:
                    reasons.append(rule_id)
    if catalyst_tier == 1:
        reasons = [item for item in reasons if item != "shrinking_revenue"]
    failed = bool(reasons)
    if not failed and str(payload.get("verdict") or "") == "INSTANT_PASS" and catalyst_tier != 1:
        failed = True
    return failed, reasons


def score_candidate(
    ticker: str,
    *,
    brief: dict[str, Any] | None = None,
    flow_row: dict[str, Any] | None = None,
    filing: dict[str, Any] | None = None,
    bench_members: set[str] | None = None,
    brief_builder: BriefBuilder | None = None,
    filing_loader: FilingLoader | None = None,
) -> dict[str, Any]:
    symbol = _normalize_symbol(ticker)
    if symbol is None:
        raise ValueError("invalid_ticker")
    built = brief
    if built is None:
        builder = brief_builder or (lambda item: build_research_brief(item, allow_llm=False))
        try:
            built = builder(symbol)
        except Exception as exc:
            LOG.warning("Research brief failed for %s: %s", symbol, exc)
            built = {"ticker": symbol, "pillars": [], "instant_pass_reasons": [], "verdict": None}
    filing_payload = filing
    if filing_payload is None:
        loader = filing_loader or load_filing_intel
        try:
            filing_payload = loader(symbol)
        except Exception as exc:
            LOG.warning("Filing intel unavailable for %s: %s", symbol, exc)
            filing_payload = {"events": [], "filings": []}
    by_id = _pillar_map(built)
    catalyst_inputs = latest_catalyst_inputs(built, filing_payload)
    classified = classify_catalyst(
        catalyst_type=catalyst_inputs.get("catalyst_type"),
        text=catalyst_inputs.get("text"),
        explicit_tier=catalyst_inputs.get("explicit_tier"),
        form_type=catalyst_inputs.get("form_type"),
    )
    tier = classified.get("tier")
    tier_int = int(tier) if isinstance(tier, int) else None
    pillar_states: dict[str, dict[str, Any]] = {}
    gated_pillars: list[dict[str, Any]] = []
    labels = pillar_label_payload()
    for pillar_id in PILLAR_ORDER:
        row = dict(
            by_id.get(pillar_id)
            or pillar_row_by_id(list(by_id.values()), pillar_id)
            or {"id": pillar_id, "score": None, "status": "unmeasured", "passed": False}
        )
        state_key = PILLAR_ID_TO_STATE.get(pillar_id) or ("p4_quality" if is_pillar4_id(pillar_id) else pillar_id)
        status = _pillar_status(row)
        summary = _pillar_summary(row, f"{pillar_id} unmeasured")
        if is_pillar4_id(pillar_id):
            raw_evidence = row.get("evidence")
            evidence: dict[str, Any] = raw_evidence if isinstance(raw_evidence, dict) else {}
            fail_reasons = [str(item) for item in (evidence.get("fail_reasons") or []) if item]
            if "heavy_dilution" in fail_reasons and status == "pass":
                status = "fail"
            if evidence.get("shrinking_revenue") and tier_int != 1 and status == "pass":
                status = "fail"
            if labels.get("pillar_4_label"):
                summary = f"{labels['pillar_4_label']}: {summary}"
        if pillar_id == "catalyst_significance":
            raw_score = row.get("score") if isinstance(row.get("score"), int) else None
            gated_score, gated_pass, gate_note = enforce_pillar3_tier_gate(raw_score, tier_int)
            if not classified.get("pillar3_eligible"):
                if status == "pass":
                    status = "fail"
                elif status == "unmeasured" and tier_int in (3, 4):
                    status = "fail"
                summary = gate_note
            elif status == "pass" and not gated_pass:
                status = "fail"
                summary = gate_note
            elif classified.get("rule_note"):
                summary = f"{summary}; {classified.get('rule_note')}"
            row["score"] = gated_score if gated_score is not None else row.get("score")
            row["passed"] = status == "pass"
            row["catalyst_tier"] = tier_int
        pillar_states[state_key] = {"state": status, "summary": summary}
        gated_pillars.append(row)
    pillars_passed = sum(1 for key in PILLAR_STATE_KEYS if pillar_states[key]["state"] == "pass")
    all_four = pillars_passed == 4 and all_four_pillars_pass(
        [
            {
                "id": pillar_id,
                "score": 4 if pillar_states[PILLAR_ID_TO_STATE[pillar_id]]["state"] == "pass" else 0,
            }
            for pillar_id in PILLAR_ORDER
        ]
    )
    instant_failed, instant_reasons = _instant_pass_from_brief(built, catalyst_tier=tier_int)
    raw_p4 = by_id.get(PILLAR4_ID) or by_id.get("quality_growth_business") or {}
    p4_row: dict[str, Any] = raw_p4 if isinstance(raw_p4, dict) else {}
    raw_p4_evidence = p4_row.get("evidence")
    p4_evidence: dict[str, Any] = raw_p4_evidence if isinstance(raw_p4_evidence, dict) else {}
    if p4_evidence.get("heavy_dilution") and "heavy_dilution" not in instant_reasons:
        instant_reasons.append("heavy_dilution")
        instant_failed = True
    if p4_evidence.get("shrinking_revenue") and tier_int != 1 and "shrinking_revenue" not in instant_reasons:
        instant_reasons.append("shrinking_revenue")
        instant_failed = True
    flow = flow_metrics_from_row(flow_row)
    members = bench_members if bench_members is not None else set(load_ready_bench_tickers())
    bench_member = symbol in members
    tier_label = None
    if tier_int in TIER_NAMES:
        tier_label = str(classified.get("short_label") or SHORT_LABELS.get(tier_int) or TIER_NAMES[tier_int])
    summary_bits = [
        f"{pillars_passed}/4 pillars",
        tier_label or "unclassified catalyst",
    ]
    if instant_failed:
        summary_bits.append("instant-pass")
    if bench_member:
        summary_bits.append("bench")
    return {
        "ticker": symbol,
        "pillars_passed": pillars_passed,
        "pillar_states": pillar_states,
        "all_four_pass": bool(all_four),
        "instant_pass_failed": instant_failed,
        "instant_pass_reasons": instant_reasons,
        "catalyst_tier": tier_int,
        "catalyst_tier_label": tier_label,
        "catalyst_tier_rank": catalyst_tier_rank(tier_int),
        "bench_member": bench_member,
        "flow_composite_score": flow["composite_score"],
        "flow_score": flow["composite_score"],
        "up_down_volume_ratio": flow["up_down_volume_ratio"],
        "accumulation_days": flow["accumulation_days"],
        "level_absorbed": flow["level_absorbed"],
        "brief_url": f"/api/research-briefs/{symbol}",
        "flow_url": f"?screen=research&section=flow&ticker={symbol}",
        "brief_dashboard_url": f"?screen=research&section=research-briefs&ticker={symbol}",
        "summary": "; ".join(summary_bits),
        "as_of": built.get("as_of") or flow.get("as_of"),
        "display_only": True,
        "places_order": False,
        "promotion": False,
        "pillar_4_label": labels.get("pillar_4_label"),
        "pillar_labels": labels.get("pillar_labels"),
    }


def rank_candidates(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ranked = sorted(
        rows,
        key=lambda row: (
            1 if row.get("instant_pass_failed") else 0,
            -int(row.get("pillars_passed") or 0),
            0 if row.get("all_four_pass") else 1,
            int(row.get("catalyst_tier_rank") or catalyst_tier_rank(row.get("catalyst_tier"))),
            -(
                float(row["flow_composite_score"])
                if _finite(row.get("flow_composite_score")) is not None
                else -1.0
            ),
            str(row.get("ticker") or ""),
        ),
    )
    for idx, row in enumerate(ranked, start=1):
        row["rank"] = idx
    return ranked


def build_bench_feed(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    feed: list[dict[str, Any]] = []
    for row in rows:
        if int(row.get("pillars_passed") or 0) >= 3 or bool(row.get("bench_member")):
            feed.append(
                {
                    "ticker": row.get("ticker"),
                    "rank": row.get("rank"),
                    "pillars_passed": row.get("pillars_passed"),
                    "catalyst_tier": row.get("catalyst_tier"),
                    "flow_score": row.get("flow_score"),
                    "brief_url": row.get("brief_url"),
                    "bench_member": bool(row.get("bench_member")),
                    "summary": row.get("summary"),
                }
            )
    return feed


def empty_snapshot(*, reason: str = "unrun") -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "status": "unrun" if reason == "unrun" else reason,
        "reason": reason,
        "as_of": None,
        "generated_at": None,
        "universe_count": 0,
        "scored_count": 0,
        "rows": [],
        "candidates": [],
        "bench_feed": [],
        "discord_hook_enabled": discord_hook_enabled(),
        "read_only": True,
        "display_only": True,
        "promotion": False,
        "places_order": False,
        "llm_spend_usd": 0.0,
        "caveats": list(CAVEATS),
        **pillar_label_payload(),
    }


def load_latest_four_pillar_snapshot(path: Path | None = None) -> dict[str, Any]:
    target = path or output_path_from_env()
    if not target.is_file():
        return empty_snapshot(reason="unrun")
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Four-pillar snapshot unreadable: %s", exc)
        return empty_snapshot(reason="unreadable")
    if not isinstance(payload, dict):
        return empty_snapshot(reason="invalid")
    payload.setdefault("schema_id", SCHEMA_ID)
    payload.setdefault("rows", payload.get("candidates") or [])
    payload.setdefault("candidates", payload.get("rows") or [])
    payload.setdefault("bench_feed", build_bench_feed(list(payload.get("rows") or [])))
    payload["discord_hook_enabled"] = discord_hook_enabled()
    payload.setdefault("read_only", True)
    payload.setdefault("display_only", True)
    payload.setdefault("promotion", False)
    payload.setdefault("places_order", False)
    payload.setdefault("llm_spend_usd", 0.0)
    payload.setdefault("caveats", list(CAVEATS))
    return _attach_pillar_labels(payload)


def persist_four_pillar_snapshot(snapshot: dict[str, Any], path: Path | None = None) -> Path:
    target = path or output_path_from_env()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(json.dumps(snapshot, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(target)
    return target


def filter_four_pillar_snapshot(
    snapshot: dict[str, Any],
    *,
    min_pillars: int | None = None,
    tier: int | None = None,
    bench_only: bool = False,
    hide_instant_pass: bool = False,
) -> dict[str, Any]:
    rows = [row for row in (snapshot.get("rows") or snapshot.get("candidates") or []) if isinstance(row, dict)]
    if min_pillars is not None:
        floor = max(0, min(int(min_pillars), 4))
        rows = [row for row in rows if int(row.get("pillars_passed") or 0) >= floor]
    if tier is not None:
        wanted = int(tier)
        rows = [row for row in rows if row.get("catalyst_tier") == wanted]
    if bench_only:
        rows = [row for row in rows if bool(row.get("bench_member"))]
    if hide_instant_pass:
        rows = [row for row in rows if not bool(row.get("instant_pass_failed"))]
    out = dict(snapshot)
    out["rows"] = rows
    out["candidates"] = rows
    out["filtered_count"] = len(rows)
    out["bench_feed"] = list(snapshot.get("bench_feed") or build_bench_feed(list(snapshot.get("rows") or [])))
    out["discord_hook_enabled"] = discord_hook_enabled()
    out["filters"] = {
        "min_pillars": min_pillars,
        "tier": tier,
        "bench_only": bool(bench_only),
        "hide_instant_pass": bool(hide_instant_pass),
    }
    return _attach_pillar_labels(out)


def run_four_pillar_screen(
    *,
    persist: bool = True,
    output_path: str | Path | None = None,
    flow_snapshot: dict[str, Any] | None = None,
    brief_builder: BriefBuilder | None = None,
    filing_loader: FilingLoader | None = None,
    bench_tickers: list[str] | None = None,
    extra_tickers: list[str] | None = None,
    flow_top: int = FLOW_TOP_DEFAULT,
    now: datetime | None = None,
    refuse_blackout: bool = False,
) -> dict[str, Any]:
    if refuse_blackout and in_close_blackout(now):
        skipped = empty_snapshot(reason="close_blackout")
        skipped["status"] = "skipped"
        skipped["generated_at"] = chicago_now(now).isoformat(timespec="seconds")
        return skipped
    snapshot = flow_snapshot if flow_snapshot is not None else load_latest_snapshot()
    bench = list(bench_tickers) if bench_tickers is not None else load_ready_bench_tickers()
    extras = list(extra_tickers) if extra_tickers is not None else env_extra_tickers()
    universe = merge_candidate_universe(
        flow_snapshot=snapshot,
        bench_tickers=bench,
        extra_tickers=extras,
        flow_top=flow_top,
    )
    flow_by_ticker = {
        _normalize_symbol(row.get("ticker")): row
        for row in (snapshot.get("rows") or [])
        if isinstance(row, dict) and _normalize_symbol(row.get("ticker"))
    }
    members = set(bench)
    scored: list[dict[str, Any]] = []
    for ticker in universe:
        scored.append(
            score_candidate(
                ticker,
                flow_row=flow_by_ticker.get(ticker),
                bench_members=members,
                brief_builder=brief_builder,
                filing_loader=filing_loader,
            )
        )
    ranked = rank_candidates(scored)
    as_of = snapshot.get("as_of")
    if as_of is None:
        stamps = [str(row.get("as_of") or "") for row in ranked if row.get("as_of")]
        as_of = max(stamps) if stamps else None
    payload = {
        "schema_id": SCHEMA_ID,
        "status": "ok" if ranked else "empty",
        "reason": None if ranked else "no_candidates",
        "as_of": as_of,
        "generated_at": _utc_now_iso(),
        "universe_count": len(universe),
        "scored_count": len(ranked),
        "flow_top": int(flow_top),
        "bench": list(bench),
        "rows": ranked,
        "candidates": ranked,
        "bench_feed": build_bench_feed(ranked),
        "discord_hook_enabled": discord_hook_enabled(),
        "read_only": True,
        "display_only": True,
        "promotion": False,
        "places_order": False,
        "llm_spend_usd": 0.0,
        "caveats": list(CAVEATS),
        **pillar_label_payload(),
    }
    if persist:
        persist_four_pillar_snapshot(payload, Path(output_path) if output_path else None)
    return payload


def build_discord_candidates_payload(snapshot: dict[str, Any], max_items: int = DISCORD_MAX_ITEMS_DEFAULT) -> dict[str, Any]:
    rows = [row for row in (snapshot.get("rows") or snapshot.get("candidates") or []) if isinstance(row, dict)]
    cap = max(1, min(int(max_items), 25))
    fields: list[dict[str, Any]] = []
    for row in rows[:cap]:
        ticker = str(row.get("ticker") or "—")
        pillars = row.get("pillars_passed")
        tier = row.get("catalyst_tier_label") or row.get("catalyst_tier") or "—"
        flow = _finite(row.get("flow_score"))
        flow_txt = f"{flow:.1f}" if flow is not None else "—"
        bench = " bench" if row.get("bench_member") else ""
        instant = " instant-pass" if row.get("instant_pass_failed") else ""
        fields.append(
            {
                "name": f"{row.get('rank') or len(fields) + 1}. {ticker}{bench}",
                "value": f"{pillars}/4 · {tier} · flow {flow_txt}{instant}",
                "inline": False,
            }
        )
    as_of = snapshot.get("as_of") or "—"
    description = f"{len(rows)} ranked names as of {as_of}. Research only. Nothing is traded."
    if not fields:
        description = "No four-pillar candidates on file. Research only."
    return {
        "content": "Four-pillar candidates (research only)",
        "embeds": [
            {
                "title": "Four-Pillar Candidates",
                "description": description,
                "fields": fields,
                "footer": {"text": "Display only. Discord hook stays silent unless explicitly enabled."},
            }
        ],
    }


def _default_discord_poster(webhook_url: str, payload: dict[str, Any]) -> Any:
    import requests

    response = requests.post(webhook_url, json=payload, timeout=10)
    response.raise_for_status()
    return response


def maybe_send_discord_candidates(
    snapshot: dict[str, Any],
    *,
    enabled: bool | None = None,
    webhook_url: str | None = None,
    poster: DiscordPoster | None = None,
) -> dict[str, Any]:
    """Send only when the silence rule is explicitly lifted. Never logs the webhook URL."""
    if not discord_hook_enabled(enabled=enabled):
        return {"sent": False, "enabled": False, "reason": "disabled_by_default_silence_rule"}
    if enabled is False:
        return {"sent": False, "enabled": True, "reason": "caller_disabled"}
    url = (webhook_url if webhook_url is not None else os.environ.get(WEBHOOK_ENV, "")).strip()
    if not url:
        return {"sent": False, "enabled": True, "reason": "missing_webhook"}
    payload = build_discord_candidates_payload(snapshot)
    post = poster or _default_discord_poster
    try:
        post(url, payload)
    except Exception as exc:
        LOG.warning("Four-pillar Discord send failed: %s", type(exc).__name__)
        return {"sent": False, "enabled": True, "reason": "send_failed"}
    return {"sent": True, "enabled": True, "reason": None}
