"""Shared four-pillar labels. Pillar 4 is read from config, never hardcoded in UI.

Display and research only. Missing config falls back to the current Pillar 4
definition so merges can pick up a later shared-config update.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

FOUR_PILLARS_CONFIG_ENV = "FOUR_PILLARS_CONFIG_PATH"
PILLAR4_LABEL_FALLBACK = "Business about to inflect"
PILLAR4_ID = "business_about_to_inflect"
PILLAR4_LEGACY_ID = "quality_growth_business"
PILLAR4_IDS: tuple[str, ...] = (PILLAR4_ID, PILLAR4_LEGACY_ID, "pillar_4")
STATIC_PILLAR_LABELS: dict[str, str] = {
    "capital_flows": "Capital flows in",
    "price_action_confirms": "Price action confirms",
    "catalyst_significance": "Catalyst significance",
    "pillar_1": "Capital flows in",
    "pillar_2": "Price action confirms",
    "pillar_3": "Catalyst significance",
}
_CACHE: dict[str, tuple[int, str | None]] = {}


def _skill_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def default_four_pillars_path() -> Path:
    return _skill_dir() / "config" / "four_pillars.json"


def default_catalyst_tiers_path() -> Path:
    return _skill_dir() / "config" / "catalyst_tiers.json"


def is_pillar4_id(pillar_id: Any) -> bool:
    return str(pillar_id or "") in PILLAR4_IDS


def clear_four_pillars_config_cache() -> None:
    _CACHE.clear()


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        LOG.warning("Four-pillar config unreadable at %s: %s", path, exc)
        return None


def _as_label(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, dict):
        return _as_label(value.get("label") or value.get("name") or value.get("title"))
    return None


def _entry_is_pillar4(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    entry_id = str(entry.get("id") or "").strip()
    if entry_id in PILLAR4_IDS or entry_id == "4":
        return True
    number = entry.get("number", entry.get("pillar", entry.get("n")))
    return number in (4, "4")


def pillar4_label_from_payload(payload: Any) -> str | None:
    """Extract a Pillar 4 label from a shared-config payload."""
    if isinstance(payload, list):
        for entry in payload:
            if _entry_is_pillar4(entry):
                label = _as_label(entry)
                if label:
                    return label
        return None
    if not isinstance(payload, dict):
        return None
    pillars = payload.get("pillars")
    if isinstance(pillars, dict):
        label = _as_label(pillars.get("pillar_4") or pillars.get(PILLAR4_ID) or pillars.get(PILLAR4_LEGACY_ID))
        if label:
            return label
        nested = pillars.get("labels")
        if isinstance(nested, dict):
            label = _as_label(nested.get("pillar_4") or nested.get(PILLAR4_ID))
            if label:
                return label
    if isinstance(pillars, list):
        label = pillar4_label_from_payload(pillars)
        if label:
            return label
    label = _as_label(payload.get("pillar_4"))
    if label:
        return label
    labels = payload.get("pillar_labels")
    if isinstance(labels, dict):
        label = _as_label(labels.get("pillar_4") or labels.get(PILLAR4_ID) or labels.get(PILLAR4_LEGACY_ID))
        if label:
            return label
    if isinstance(labels, list):
        label = pillar4_label_from_payload(labels)
        if label:
            return label
    return None


def four_pillars_config_paths(override: str | Path | None = None) -> list[Path]:
    ordered: list[Path] = []
    seen: set[str] = set()

    def _add(raw: str | Path | None) -> None:
        if raw in (None, ""):
            return
        path = Path(str(raw))
        key = str(path)
        if key not in seen:
            seen.add(key)
            ordered.append(path)

    if override not in (None, ""):
        _add(override)
    _add(os.environ.get(FOUR_PILLARS_CONFIG_ENV))
    _add(default_four_pillars_path())
    _add(default_catalyst_tiers_path())
    return ordered


def _label_from_path(path: Path) -> str | None:
    cache_key = str(path)
    mtime = 0
    try:
        mtime = int(path.stat().st_mtime_ns)
    except OSError:
        mtime = 0
    cached = _CACHE.get(cache_key)
    if cached and cached[0] == mtime:
        return cached[1]
    label = None
    if path.is_file():
        label = pillar4_label_from_payload(_read_json(path))
    _CACHE[cache_key] = (mtime, label)
    return label


def pillar_4_label(*, config_path: str | Path | None = None) -> str:
    """Return the config-driven Pillar 4 label, or the inflection fallback."""
    for path in four_pillars_config_paths(config_path):
        label = _label_from_path(path)
        if label:
            return label
    return PILLAR4_LABEL_FALLBACK


def pillar_label(pillar_id: str, *, config_path: str | Path | None = None) -> str:
    if is_pillar4_id(pillar_id):
        return pillar_4_label(config_path=config_path)
    return STATIC_PILLAR_LABELS.get(pillar_id, pillar_id)


def pillar_labels_map(*, config_path: str | Path | None = None) -> dict[str, str]:
    p4 = pillar_4_label(config_path=config_path)
    return {
        "pillar_1": STATIC_PILLAR_LABELS["pillar_1"],
        "pillar_2": STATIC_PILLAR_LABELS["pillar_2"],
        "pillar_3": STATIC_PILLAR_LABELS["pillar_3"],
        "pillar_4": p4,
        "capital_flows": STATIC_PILLAR_LABELS["capital_flows"],
        "price_action_confirms": STATIC_PILLAR_LABELS["price_action_confirms"],
        "catalyst_significance": STATIC_PILLAR_LABELS["catalyst_significance"],
        PILLAR4_ID: p4,
        PILLAR4_LEGACY_ID: p4,
    }


def pillar_label_payload(*, config_path: str | Path | None = None) -> dict[str, Any]:
    labels = pillar_labels_map(config_path=config_path)
    return {
        "pillar_4_label": labels["pillar_4"],
        "pillar_labels": labels,
    }
