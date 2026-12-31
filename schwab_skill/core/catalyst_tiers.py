"""Sam-editable catalyst tiers for Pillar 3 (Degrees 1-4) and Pillar 4 inflection.

Display and research only. This module does not place orders or change a scan.
Pillar 3 can only pass on Tier 1-2. Tier 4 never counts as a catalyst, and dip
buy on Tier 4 or soft news stays banned. Tier 1 planning uses a wider hard stop
and a smaller size so dollar risk stays on the 2% rule.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

PILLAR3_ELIGIBLE_TIERS = (1, 2)
PILLAR4_ID = "business_about_to_inflect"
PILLAR4_LABEL = "Business about to inflect"
PILLAR4_SHORT_LABEL = "P4 Inflection"
PILLAR4_LEGACY_IDS = ("quality_growth_business",)
PILLAR4_CSV_KEY = "pillar_business_inflection"
PILLAR4_LEGACY_CSV_KEYS = ("pillar_quality_growth",)
RISK_RULE_PCT = 2.0
DEFAULT_HARD_STOP_PCT = -12.0
TIER1_HARD_STOP_PCT = -25.0
TIER1_SIZE_SCALE = round(12.0 / 25.0, 2)
NORMAL_STARTER_FRACTION = 0.5
NORMAL_ADD_FRACTION = 0.25
DISPLAY_PLANNING_NOTE = "Display & planning only — no order execution"
SHORT_LABELS = {
    1: "T1 Binary",
    2: "T2 Major",
    3: "T3 Minor",
    4: "T4 Noise — dip buy banned",
}
TIER_NAMES = {
    1: "Binary / Transformational",
    2: "Major Scheduled",
    3: "Minor Scheduled",
    4: "Noise",
}
_MATCH_RANK = {"explicit_tier": 0, "catalyst_type": 1, "form_type": 2, "text": 3}
_CACHE: dict[str, tuple[str, dict[str, Any]]] = {}

# Built-in fallback if the repo JSON is missing or unreadable. Keep in sync with
# schwab_skill/config/catalyst_tiers.json.
_DEFAULT_CONFIG: dict[str, Any] = {
    "version": 2,
    "updated": "2026-12-31",
    "hard_rules": {
        "pillar3_eligible_tiers": [1, 2],
        "tier4_counts_as_catalyst": False,
        "tier4_dip_buy_banned": True,
        "soft_news_dip_buy_banned": True,
    },
    "risk_rule_pct": RISK_RULE_PCT,
    "default_hard_stop_pct": DEFAULT_HARD_STOP_PCT,
    "pillar4_inflection": {
        "name": PILLAR4_LABEL,
        "key": PILLAR4_ID,
        "short_label": PILLAR4_SHORT_LABEL,
        "legacy_ids": list(PILLAR4_LEGACY_IDS),
        "legacy_csv_keys": list(PILLAR4_LEGACY_CSV_KEYS),
        "csv_key": PILLAR4_CSV_KEY,
        "criteria": [
            {
                "id": "revenue_growth_accelerating_qoq",
                "label": "Revenue growth accelerating quarter over quarter",
                "weight": 0.30,
            },
            {
                "id": "margin_inflecting_up",
                "label": "Gross or operating margin inflecting upward",
                "weight": 0.25,
            },
            {
                "id": "losses_narrowing_to_profitability",
                "label": "Losses narrowing toward profitability",
                "weight": 0.25,
            },
            {
                "id": "hard_catalyst_trajectory_change",
                "label": "Hard catalyst (Tier 1-2) that could change the revenue trajectory",
                "weight": 0.20,
            },
        ],
    },
    "tiers": [
        {
            "tier": 1,
            "name": "Binary / Transformational",
            "short_label": "T1 Binary",
            "pillar3_eligible": True,
            "counts_as_catalyst": True,
            "dip_buy_banned": False,
            "hard_stop_pct": TIER1_HARD_STOP_PCT,
            "size_scale_vs_normal": TIER1_SIZE_SCALE,
            "catalyst_types": [
                "phase_3",
                "phase3",
                "phase_iii",
                "fda",
                "pdufa",
                "fda_decision",
                "pdufa_decision",
                "acquisition",
                "buyout",
                "merger",
                "merger_or_termination",
                "tender_offer",
                "large_contract",
            ],
            "form_types": [],
            "keywords": [
                "phase 3",
                "phase iii",
                "phase-3",
                "phase 3a",
                "phase 3b",
                "phase 2/3",
                "phase 2-3",
                "phase ii/iii",
                "pivotal trial",
                "fda",
                "fda decision",
                "fda approval",
                "fda reject",
                "pdufa",
                "acquisition",
                "acquisition of the company",
                "acquired by",
                "to be acquired",
                "buyout",
                "tender offer",
                "merger agreement",
                "definitive agreement to acquire",
                "large share of revenue",
                "material share of revenue",
            ],
        },
        {
            "tier": 2,
            "name": "Major Scheduled",
            "short_label": "T2 Major",
            "pillar3_eligible": True,
            "counts_as_catalyst": True,
            "dip_buy_banned": False,
            "hard_stop_pct": DEFAULT_HARD_STOP_PCT,
            "size_scale_vs_normal": 1.0,
            "catalyst_types": [
                "earnings",
                "earnings_release",
                "guidance",
                "guidance_raise",
                "guidance_cut",
                "phase_2",
                "phase2",
                "phase_ii",
                "major_contract",
                "customer_win",
                "material_agreement",
            ],
            "form_types": ["10-Q", "10-K", "10-Q/A", "10-K/A", "8-K Item 2.02", "8-K 2.02"],
            "keywords": [
                "earnings",
                "item 2.02",
                "results of operations",
                "guidance raise",
                "guidance cut",
                "raises guidance",
                "cuts guidance",
                "raised guidance",
                "cut guidance",
                "guidance",
                "phase 2",
                "phase ii",
                "phase-2",
                "phase 2a",
                "phase 2b",
                "phase iia",
                "phase iib",
                "major contract",
                "customer win",
                "contract win",
            ],
        },
        {
            "tier": 3,
            "name": "Minor Scheduled",
            "short_label": "T3 Minor",
            "pillar3_eligible": False,
            "counts_as_catalyst": True,
            "dip_buy_banned": False,
            "hard_stop_pct": DEFAULT_HARD_STOP_PCT,
            "size_scale_vs_normal": 1.0,
            "catalyst_types": ["investor_day", "conference", "product_launch"],
            "form_types": [],
            "keywords": [
                "investor day",
                "investor-day",
                "analyst day",
                "conference",
                "product launch",
                "product-launch",
                "launches product",
            ],
        },
        {
            "tier": 4,
            "name": "Noise",
            "short_label": "T4 Noise — dip buy banned",
            "pillar3_eligible": False,
            "counts_as_catalyst": False,
            "dip_buy_banned": True,
            "hard_stop_pct": DEFAULT_HARD_STOP_PCT,
            "size_scale_vs_normal": 1.0,
            "catalyst_types": [
                "price_target",
                "price_target_change",
                "rating_change",
                "upgrade",
                "downgrade",
                "soft_news",
                "press_fluff",
            ],
            "form_types": [],
            "keywords": [
                "price target",
                "price-target",
                "pt change",
                "raises pt",
                "cuts pt",
                "rating change",
                "analyst rating",
                "upgrade",
                "downgrade",
                "initiates coverage",
                "soft news",
                "press fluff",
            ],
        },
    ],
}


def _skill_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def default_catalyst_tiers_path() -> Path:
    return _skill_dir() / "config" / "catalyst_tiers.json"


def resolve_catalyst_tiers_path(path: str | Path | None = None) -> Path:
    if path is not None and str(path).strip():
        return Path(path)
    configured = ""
    try:
        from config import get_catalyst_tiers_config_path

        configured = str(get_catalyst_tiers_config_path() or "").strip()
    except Exception:
        configured = os.environ.get("CATALYST_TIERS_CONFIG_PATH", "").strip()
    if configured:
        return Path(configured)
    env_path = os.environ.get("CATALYST_TIERS_CONFIG_PATH", "").strip()
    if env_path:
        return Path(env_path)
    return default_catalyst_tiers_path()


def clear_catalyst_tiers_cache() -> None:
    _CACHE.clear()


def _read_json(path: Path) -> tuple[dict[str, Any] | None, str]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        LOG.warning("catalyst tiers config unreadable at %s: %s", path, exc)
        return None, ""
    digest = hashlib.sha256(raw).hexdigest()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        LOG.warning("catalyst tiers config unreadable at %s: %s", path, exc)
        return None, digest
    if not isinstance(payload, dict) or not isinstance(payload.get("tiers"), list):
        LOG.warning("catalyst tiers config missing tiers list: %s", path)
        return None, digest
    return payload, digest


def load_catalyst_tiers_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load Sam-editable catalyst tiers from ``path``, env, or the repo JSON."""
    resolved = resolve_catalyst_tiers_path(path)
    cache_key = str(resolved)
    payload: dict[str, Any] | None = None
    digest = ""
    if resolved.is_file():
        payload, digest = _read_json(resolved)
        cached = _CACHE.get(cache_key)
        if payload is not None and cached and cached[0] == digest:
            return cached[1]
    if payload is None and resolved != default_catalyst_tiers_path():
        payload, fallback_digest = _read_json(default_catalyst_tiers_path())
        digest = digest or fallback_digest
    if payload is None:
        payload = json.loads(json.dumps(_DEFAULT_CONFIG))
        digest = digest or "default"
    _CACHE[cache_key] = (digest, payload)
    return payload


def _tier_rows(config: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    rows = (config or load_catalyst_tiers_config()).get("tiers") or []
    out: list[dict[str, Any]] = []
    for row in rows:
        if isinstance(row, dict) and row.get("tier") in (1, 2, 3, 4, "1", "2", "3", "4"):
            out.append(row)
    return out


def _tier_map(config: dict[str, Any] | None = None) -> dict[int, dict[str, Any]]:
    mapped: dict[int, dict[str, Any]] = {}
    for row in _tier_rows(config):
        mapped[int(row["tier"])] = row
    return mapped


def _normalize_token(value: str | None) -> str:
    text = str(value or "").strip().lower()
    text = text.replace("-", "_").replace(" ", "_").replace("/", "_")
    return re.sub(r"_+", "_", text).strip("_")


def _normalize_form(value: str | None) -> str:
    text = str(value or "").strip().upper().replace("_", "-")
    return re.sub(r"\s+", " ", text)


def parse_explicit_tier(explicit_tier: int | str | None) -> int | None:
    if explicit_tier is None or explicit_tier == "":
        return None
    if isinstance(explicit_tier, bool):
        return None
    if isinstance(explicit_tier, int):
        return explicit_tier if explicit_tier in (1, 2, 3, 4) else None
    raw = str(explicit_tier).strip().upper()
    if raw in {"1", "2", "3", "4"}:
        return int(raw)
    aliases = {
        "T1": 1,
        "TIER1": 1,
        "TIER 1": 1,
        "T2": 2,
        "TIER2": 2,
        "TIER 2": 2,
        "T3": 3,
        "TIER3": 3,
        "TIER 3": 3,
        "T4": 4,
        "TIER4": 4,
        "TIER 4": 4,
    }
    return aliases.get(raw)


def _keyword_in_text(keyword: str, blob: str) -> bool:
    needle = str(keyword or "").strip().lower()
    if not needle or not blob:
        return False
    # Multi-word phrases used to match as raw substrings, so "phase 3" hit
    # "phase 30" and "phase ii" hit "phase iii". Keep token boundaries for every
    # keyword, including phrases.
    pattern = rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])"
    for match in re.finditer(pattern, blob):
        end = match.end()
        rest = blob[end : end + 8]
        if needle in {"phase 2", "phase-2", "phase ii"} and (
            rest.startswith("/") or rest.startswith("-3") or rest.startswith("/3")
        ):
            continue
        if needle == "conference" and rest.startswith(" call"):
            continue
        if needle == "upgrade" and rest.startswith(" cycle"):
            continue
        return True
    return False


def _item_tokens(value: str | None) -> set[str]:
    return {token for token in re.split(r"[^0-9.]+", str(value or "")) if token}


def _form_matches(form_type: str | None, patterns: list[Any]) -> bool:
    form = _normalize_form(form_type)
    if not form:
        return False
    compact = form.replace(" ", "")
    items = _item_tokens(form)
    for raw in patterns:
        pattern = _normalize_form(str(raw))
        if not pattern:
            continue
        if form == pattern or compact == pattern.replace(" ", ""):
            return True
        if pattern in {"10-Q", "10-K"} and (form.startswith(pattern) or form.startswith(pattern.replace("-", ""))):
            return True
        if "2.02" in _item_tokens(pattern) and "2.02" in items:
            return True
    return False


def _soft_news_hit(text: str | None, config: dict[str, Any] | None = None) -> bool:
    blob = str(text or "").strip().lower()
    if not blob:
        return False
    noise = _tier_map(config).get(4) or {}
    keywords = list(noise.get("keywords") or [])
    return any(_keyword_in_text(str(keyword), blob) for keyword in keywords)


def _result_for_tier(
    tier: int | None,
    *,
    matched_by: str,
    config: dict[str, Any] | None = None,
    text: str | None = None,
) -> dict[str, Any]:
    row = _tier_map(config).get(tier) if tier is not None else None
    name = str((row or {}).get("name") or TIER_NAMES.get(tier or 0) or "Unclassified")
    short = str((row or {}).get("short_label") or SHORT_LABELS.get(tier or 0) or "Unclassified")
    pillar3_eligible = tier in PILLAR3_ELIGIBLE_TIERS
    counts_as_catalyst = bool((row or {}).get("counts_as_catalyst")) if tier is not None else False
    dip_buy_banned = bool((row or {}).get("dip_buy_banned")) if tier is not None else False
    if tier == 4:
        counts_as_catalyst = False
        dip_buy_banned = True
        pillar3_eligible = False
    if _soft_news_hit(text, config) and (tier is None or tier == 4):
        dip_buy_banned = True
        if tier is None:
            tier = 4
            row = _tier_map(config).get(4)
            name = str((row or {}).get("name") or TIER_NAMES[4])
            short = str((row or {}).get("short_label") or SHORT_LABELS[4])
            counts_as_catalyst = False
            pillar3_eligible = False
            matched_by = "text"
    if tier not in PILLAR3_ELIGIBLE_TIERS:
        pillar3_eligible = False
    if tier == 1:
        rule_note = "Tier 1 Binary / Transformational. Pillar 3 eligible."
    elif tier == 2:
        rule_note = "Tier 2 Major Scheduled. Pillar 3 eligible."
    elif tier == 3:
        rule_note = "Tier 3 Minor Scheduled. Counts as a catalyst; Pillar 3 cannot pass."
    elif tier == 4:
        rule_note = "Tier 4 Noise. Never counts as a catalyst; dip buy stays banned."
    else:
        rule_note = "Unclassified event. Pillar 3 cannot pass until a Tier 1-2 catalyst is identified."
    return {
        "tier": tier,
        "tier_label": name if tier is not None else "Unclassified",
        "short_label": short if tier is not None else "Unclassified",
        "pillar3_eligible": pillar3_eligible,
        "counts_as_catalyst": counts_as_catalyst,
        "dip_buy_banned": dip_buy_banned,
        "rule_note": rule_note,
        "matched_by": matched_by,
    }


def classify_catalyst_tier(
    catalyst_type: str | None = None,
    text: str | None = None,
    explicit_tier: int | str | None = None,
    form_type: str | None = None,
) -> dict[str, Any]:
    """Classify a catalyst into Sam's Pillar 3 tiers 1-4."""
    config = load_catalyst_tiers_config()
    parsed_explicit = parse_explicit_tier(explicit_tier)
    if parsed_explicit is not None:
        return _result_for_tier(parsed_explicit, matched_by="explicit_tier", config=config, text=text)

    candidates: list[tuple[int, str]] = []
    type_token = _normalize_token(catalyst_type)
    blob = str(text or "").strip().lower()
    for row in _tier_rows(config):
        tier = int(row["tier"])
        type_aliases = {_normalize_token(str(item)) for item in (row.get("catalyst_types") or [])}
        if type_token and type_token in type_aliases:
            candidates.append((tier, "catalyst_type"))
        if _form_matches(form_type, list(row.get("form_types") or [])):
            candidates.append((tier, "form_type"))
        if blob and any(_keyword_in_text(str(keyword), blob) for keyword in (row.get("keywords") or [])):
            candidates.append((tier, "text"))

    if not candidates:
        return _result_for_tier(None, matched_by="unmatched", config=config, text=text)

    winning_tier = min(tier for tier, _matched in candidates)
    winning_sources = [matched for tier, matched in candidates if tier == winning_tier]
    matched_by = min(winning_sources, key=lambda item: _MATCH_RANK.get(item, 9))
    return _result_for_tier(winning_tier, matched_by=matched_by, config=config, text=text)


def enforce_pillar3_tier_gate(raw_score: int | None, tier: int | None) -> tuple[int | None, bool, str]:
    """Pillar 3 can only pass on Tier 1-2. Research Briefs and Catalyst Journal import this."""
    parsed_tier = parse_explicit_tier(tier) if not isinstance(tier, int) else (tier if tier in (1, 2, 3, 4) else None)
    if parsed_tier not in PILLAR3_ELIGIBLE_TIERS:
        gated = 0 if raw_score is not None else None
        return gated, False, "Pillar 3 can only pass on Tier 1-2 catalysts."
    if raw_score is None:
        return None, False, "Pillar 3 score is unmeasured."
    passed = int(raw_score) > 0
    note = "Pillar 3 eligible on Tier 1-2." if passed else "Pillar 3 did not pass on this Tier 1-2 catalyst."
    return int(raw_score), passed, note


def _event_text(payload: dict[str, Any]) -> str:
    tags = payload.get("tags_json") or payload.get("tags") or []
    tag_text = " ".join(str(item) for item in tags) if isinstance(tags, list) else str(tags or "")
    parts = [
        str(payload.get("summary") or ""),
        str(payload.get("evidence") or ""),
        str(payload.get("change_type") or ""),
        tag_text,
    ]
    return " ".join(part for part in parts if part).strip()


def enrich_filing_intel_event(
    payload: dict[str, Any],
    *,
    form_type: str | None = None,
    items: str | None = None,
) -> dict[str, Any]:
    """Add read-only catalyst tier fields to a Filing Intel event dict."""
    out = dict(payload)
    form = form_type or payload.get("form") or payload.get("form_type")
    item_blob = str(items or payload.get("items") or "")
    resolved_form = str(form or "").strip() or None
    item_tokens = _item_tokens(item_blob)
    if resolved_form and "2.02" in item_tokens and "2.02" not in _item_tokens(resolved_form):
        resolved_form = f"{resolved_form} Item 2.02"
    source = str(payload.get("source") or "").strip().lower()
    if not resolved_form and source in {"8k", "8-k"}:
        resolved_form = "8-K Item 2.02" if "2.02" in item_tokens else "8-K"
    classified = classify_catalyst_tier(
        catalyst_type=str(payload.get("catalyst_type") or payload.get("change_type") or "") or None,
        text=_event_text(payload),
        explicit_tier=payload.get("catalyst_tier") if payload.get("catalyst_tier") in (1, 2, 3, 4) else None,
        form_type=resolved_form,
    )
    out["catalyst_tier"] = classified["tier"]
    out["catalyst_tier_label"] = classified["short_label"]
    out["pillar3_eligible"] = classified["pillar3_eligible"]
    out["counts_as_catalyst"] = classified["counts_as_catalyst"]
    out["dip_buy_banned"] = classified["dip_buy_banned"]
    return out


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number


def pillar4_inflection_config(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return the editable Pillar 4 inflection block, with built-in defaults."""
    config = cfg if isinstance(cfg, dict) else load_catalyst_tiers_config()
    block = config.get("pillar4_inflection")
    defaults = dict(_DEFAULT_CONFIG["pillar4_inflection"])
    if not isinstance(block, dict):
        return defaults
    merged = {**defaults, **block}
    criteria = block.get("criteria")
    if not isinstance(criteria, list) or not criteria:
        merged["criteria"] = list(defaults["criteria"])
    merged["name"] = str(merged.get("name") or PILLAR4_LABEL)
    merged["key"] = str(merged.get("key") or PILLAR4_ID)
    merged["short_label"] = str(merged.get("short_label") or PILLAR4_SHORT_LABEL)
    return merged


def stop_and_size_for_tier(tier: int | None, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Tier-matched hard stop and size scale. Display and planning only."""
    config = cfg if isinstance(cfg, dict) else load_catalyst_tiers_config()
    parsed = parse_explicit_tier(tier) if not isinstance(tier, int) else (tier if tier in (1, 2, 3, 4) else None)
    row = _tier_map(config).get(parsed) if parsed is not None else None
    default_stop = _as_float(config.get("default_hard_stop_pct"))
    if default_stop is None:
        default_stop = DEFAULT_HARD_STOP_PCT
    risk_rule = _as_float(config.get("risk_rule_pct"))
    if risk_rule is None:
        risk_rule = RISK_RULE_PCT
    if parsed == 1:
        hard_stop = _as_float((row or {}).get("hard_stop_pct"))
        if hard_stop is None:
            hard_stop = TIER1_HARD_STOP_PCT
        scale = _as_float((row or {}).get("size_scale_vs_normal"))
        if scale is None:
            scale = TIER1_SIZE_SCALE
    elif parsed in (2, 3, 4):
        hard_stop = _as_float((row or {}).get("hard_stop_pct"))
        if hard_stop is None:
            hard_stop = default_stop
        scale = _as_float((row or {}).get("size_scale_vs_normal"))
        if scale is None:
            scale = 1.0
    else:
        hard_stop = default_stop
        scale = 1.0
    starter = round(NORMAL_STARTER_FRACTION * float(scale), 4)
    add = round(NORMAL_ADD_FRACTION * float(scale), 4)
    if parsed == 1:
        explanation = (
            f"Tier 1 uses a {hard_stop:.0f}% hard stop and {scale:.2f}x size so dollar risk "
            f"matches a {default_stop:.0f}% stop at normal size ({risk_rule:.0f}% risk rule). "
            f"{DISPLAY_PLANNING_NOTE}."
        )
    elif parsed in (2, 3, 4):
        explanation = (
            f"Tier {parsed} uses a {hard_stop:.0f}% hard stop and {scale:.2f}x normal starter size "
            f"({risk_rule:.0f}% risk rule). {DISPLAY_PLANNING_NOTE}."
        )
    else:
        explanation = (
            f"Unclassified names use the default {hard_stop:.0f}% hard stop and {scale:.2f}x size "
            f"({risk_rule:.0f}% risk rule). {DISPLAY_PLANNING_NOTE}."
        )
    return {
        "tier": parsed,
        "hard_stop_pct": float(hard_stop),
        "size_scale_vs_normal": float(scale),
        "risk_rule_pct": float(risk_rule),
        "starter_fraction_adjusted": starter,
        "add_fraction_adjusted": add,
        "explanation": explanation,
        "display_only": True,
        "execution_enabled": False,
        "places_order": False,
        "label": DISPLAY_PLANNING_NOTE,
    }
