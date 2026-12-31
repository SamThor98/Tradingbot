"""Four-pillar labels from the canonical catalyst_tiers.json Pillar 4 block.

Display and research only. Pillar 4's name is read from
``config/catalyst_tiers.json`` -> ``pillar4_inflection``. This module does not
keep a second four-pillar config file.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from core.catalyst_tiers import (
    PILLAR4_ID,
    PILLAR4_LABEL,
    PILLAR4_LEGACY_IDS,
    clear_catalyst_tiers_cache,
    load_catalyst_tiers_config,
    pillar4_inflection_config,
)

PILLAR4_LABEL_FALLBACK = PILLAR4_LABEL
PILLAR4_LEGACY_ID = PILLAR4_LEGACY_IDS[0]
PILLAR4_STABLE_ID = PILLAR4_ID
PILLAR4_IDS: tuple[str, ...] = (PILLAR4_ID, PILLAR4_LEGACY_ID, "pillar_4")
PILLAR4_ALIAS_IDS = frozenset({PILLAR4_ID, "pillar_4", "4", *PILLAR4_LEGACY_IDS})
STATIC_PILLAR_LABELS: dict[str, str] = {
    "capital_flows": "Capital flows in",
    "price_action_confirms": "Price action confirms",
    "catalyst_significance": "Catalyst significance",
    "pillar_1": "Capital flows in",
    "pillar_2": "Price action confirms",
    "pillar_3": "Catalyst significance",
}


def is_pillar4_id(pillar_id: Any) -> bool:
    raw = str(pillar_id or "").strip()
    if raw in PILLAR4_IDS:
        return True
    return raw.lower() in PILLAR4_ALIAS_IDS


def canonical_pillar_id(pillar_id: Any) -> str:
    raw = str(pillar_id or "").strip()
    if is_pillar4_id(raw):
        return PILLAR4_ID
    return raw


def clear_four_pillars_config_cache() -> None:
    clear_catalyst_tiers_cache()


def clear_four_pillars_cache() -> None:
    clear_four_pillars_config_cache()


def pillar_4_label(*, config_path: str | Path | None = None) -> str:
    """Return the canonical Pillar 4 label from catalyst_tiers.json."""
    if config_path not in (None, ""):
        cfg = pillar4_inflection_config(load_catalyst_tiers_config(config_path))
    else:
        cfg = pillar4_inflection_config()
    return str(cfg.get("name") or PILLAR4_LABEL_FALLBACK)


def pillar_label(pillar_id: str, *, config_path: str | Path | None = None) -> str:
    if is_pillar4_id(pillar_id):
        return pillar_4_label(config_path=config_path)
    return STATIC_PILLAR_LABELS.get(pillar_id, pillar_id)


def pillar_labels_map(*, config_path: str | Path | None = None) -> dict[str, str]:
    p4 = pillar_4_label(config_path=config_path)
    labels = {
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
    for legacy in PILLAR4_LEGACY_IDS:
        labels[legacy] = p4
    return labels


def pillar_labels(*, config_path: str | Path | None = None) -> dict[str, str]:
    return pillar_labels_map(config_path=config_path)


def pillar_label_payload(*, config_path: str | Path | None = None) -> dict[str, Any]:
    labels = pillar_labels_map(config_path=config_path)
    return {
        "pillar_4_label": labels["pillar_4"],
        "pillar_labels": labels,
    }
