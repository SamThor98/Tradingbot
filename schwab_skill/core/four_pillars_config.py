"""Pillar 4 labels from the canonical catalyst_tiers.json inflection block.

Display and research only. The operator-facing Pillar 4 name lives in
``config/catalyst_tiers.json`` under ``pillar4_inflection``. This module does
not keep a second scorer or a second config file.
"""

from __future__ import annotations

from typing import Any

from core.catalyst_tiers import (
    PILLAR4_ID,
    PILLAR4_LABEL,
    PILLAR4_LEGACY_IDS,
    clear_catalyst_tiers_cache,
    pillar4_inflection_config,
)

PILLAR4_STABLE_ID = PILLAR4_ID
PILLAR4_ALIAS_IDS = frozenset({PILLAR4_ID, "pillar_4", "4", *PILLAR4_LEGACY_IDS})
STATIC_PILLAR_LABELS: dict[str, str] = {
    "capital_flows": "Capital flows in",
    "price_action_confirms": "Price action confirms",
    "catalyst_significance": "Catalyst significance",
}


def clear_four_pillars_cache() -> None:
    clear_catalyst_tiers_cache()


def pillar_4_label() -> str:
    """Return the config-driven Pillar 4 label from catalyst_tiers.json."""
    cfg = pillar4_inflection_config()
    name = str(cfg.get("name") or "").strip()
    return name or PILLAR4_LABEL


def pillar_labels() -> dict[str, str]:
    p4 = pillar_4_label()
    labels = dict(STATIC_PILLAR_LABELS)
    labels[PILLAR4_ID] = p4
    labels["pillar_4"] = p4
    for legacy in PILLAR4_LEGACY_IDS:
        labels[legacy] = p4
    return labels


def is_pillar4_id(pillar_id: Any) -> bool:
    return str(pillar_id or "").strip().lower() in PILLAR4_ALIAS_IDS


def canonical_pillar_id(pillar_id: Any) -> str:
    raw = str(pillar_id or "").strip()
    if is_pillar4_id(raw):
        return PILLAR4_ID
    return raw
