"""Shared four-pillar labels and Pillar 4 config lookup.

Display and research only. Pillar 4's operator-facing label is never hardcoded
in UI modules: callers read it from Sam-editable JSON, then fall back to the
current default when no config file defines it yet.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

FOUR_PILLARS_CONFIG_ENV = "FOUR_PILLARS_CONFIG_PATH"
DEFAULT_PILLAR_4_LABEL = "Business about to inflect"
PILLAR4_STABLE_ID = "quality_growth_business"
PILLAR4_ALIAS_IDS = frozenset(
    {
        "quality_growth_business",
        "pillar_4",
        "business_about_to_inflect",
        "4",
    }
)
STATIC_PILLAR_LABELS: dict[str, str] = {
    "capital_flows": "Capital flows in",
    "price_action_confirms": "Price action confirms",
    "catalyst_significance": "Catalyst significance",
}
_CACHE: dict[str, tuple[tuple[int, ...], str]] = {}


def _skill_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def default_four_pillars_path() -> Path:
    return _skill_dir() / "config" / "four_pillars.json"


def default_catalyst_tiers_path() -> Path:
    return _skill_dir() / "config" / "catalyst_tiers.json"


def configured_four_pillars_path() -> Path | None:
    raw = (os.getenv(FOUR_PILLARS_CONFIG_ENV) or "").strip()
    if raw:
        return Path(raw)
    try:
        from config import get_four_pillars_config_path

        configured = str(get_four_pillars_config_path() or "").strip()
    except Exception:
        configured = ""
    if configured:
        path = Path(configured)
        if path != default_four_pillars_path():
            return path
    return None


def candidate_config_paths() -> list[Path]:
    ordered: list[Path] = []
    seen: set[str] = set()
    for path in (
        configured_four_pillars_path(),
        default_four_pillars_path(),
        default_catalyst_tiers_path(),
    ):
        if path is None:
            continue
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        ordered.append(path)
    return ordered


def clear_four_pillars_cache() -> None:
    _CACHE.clear()


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("four pillars config unreadable at %s: %s", path, exc)
        return None
    return payload if isinstance(payload, dict) else None


def _clean_label(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None


def _label_from_mapping(raw: Any) -> str | None:
    if isinstance(raw, str):
        return _clean_label(raw)
    if isinstance(raw, dict):
        return _clean_label(raw.get("label") or raw.get("name") or raw.get("title"))
    return None


def _is_pillar4_entry(row: dict[str, Any]) -> bool:
    ident = str(row.get("id") or row.get("pillar_id") or "").strip().lower()
    if ident in PILLAR4_ALIAS_IDS:
        return True
    number = row.get("number", row.get("pillar", row.get("index")))
    if isinstance(number, bool) or number is None:
        return False
    try:
        return int(number) == 4
    except (TypeError, ValueError):
        return False


def extract_pillar_4_label(payload: dict[str, Any] | None) -> str | None:
    """Read a Pillar 4 label from any of the supported shared-config shapes."""
    if not isinstance(payload, dict):
        return None
    pillars = payload.get("pillars")
    if isinstance(pillars, dict):
        for key in ("pillar_4", "quality_growth_business", "business_about_to_inflect", "4"):
            label = _label_from_mapping(pillars.get(key))
            if label:
                return label
    if isinstance(pillars, list):
        for row in pillars:
            if isinstance(row, dict) and _is_pillar4_entry(row):
                label = _label_from_mapping(row)
                if label:
                    return label
    for key in ("pillar_4", "quality_growth_business", "business_about_to_inflect"):
        label = _label_from_mapping(payload.get(key))
        if label:
            return label
    labels = payload.get("pillar_labels")
    if isinstance(labels, dict):
        for key in ("pillar_4", "quality_growth_business", "business_about_to_inflect", "4"):
            label = _clean_label(labels.get(key))
            if label:
                return label
    if isinstance(payload.get("pillars"), list):
        return None
    top_list = payload.get("pillar_list")
    if isinstance(top_list, list):
        for row in top_list:
            if isinstance(row, dict) and _is_pillar4_entry(row):
                label = _label_from_mapping(row)
                if label:
                    return label
    return None


def _mtime_tuple(paths: list[Path]) -> tuple[int, ...]:
    stamps: list[int] = []
    for path in paths:
        try:
            stamps.append(int(path.stat().st_mtime_ns) if path.is_file() else 0)
        except OSError:
            stamps.append(0)
    return tuple(stamps)


def pillar_4_label() -> str:
    """Return the config-driven Pillar 4 label, or the current default."""
    paths = candidate_config_paths()
    cache_key = "|".join(str(path) for path in paths)
    stamps = _mtime_tuple(paths)
    cached = _CACHE.get(cache_key)
    if cached and cached[0] == stamps:
        return cached[1]
    label = DEFAULT_PILLAR_4_LABEL
    for path in paths:
        if not path.is_file():
            continue
        found = extract_pillar_4_label(_read_json(path))
        if found:
            label = found
            break
    _CACHE[cache_key] = (stamps, label)
    return label


def pillar_labels() -> dict[str, str]:
    p4 = pillar_4_label()
    labels = dict(STATIC_PILLAR_LABELS)
    labels[PILLAR4_STABLE_ID] = p4
    labels["pillar_4"] = p4
    labels["business_about_to_inflect"] = p4
    return labels


def is_pillar4_id(pillar_id: Any) -> bool:
    return str(pillar_id or "").strip().lower() in PILLAR4_ALIAS_IDS


def canonical_pillar_id(pillar_id: Any) -> str:
    raw = str(pillar_id or "").strip()
    if is_pillar4_id(raw):
        return PILLAR4_STABLE_ID
    return raw
