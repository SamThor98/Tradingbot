"""Compare live paper-book rules with the frozen spec. Never rewrite the spec."""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

SPEC_FILENAME = "paper_book_rules_v1.json"


def spec_path() -> Path:
    return Path(__file__).with_name(SPEC_FILENAME)


@lru_cache(maxsize=1)
def load_spec() -> dict[str, Any]:
    """Read the locked spec. Cached so a pass does not re-parse a file it must not write."""
    payload = json.loads(spec_path().read_text())
    if not isinstance(payload, dict):
        raise ValueError("paper book spec is not an object")
    return payload


def live_fingerprint(book: str) -> dict[str, Any]:
    if book == "conviction":
        from core.conviction_paper import rule_fingerprint
    elif book == "swing":
        from core.swing_paper import rule_fingerprint
    elif book == "swing_shadow":
        from core.swing_paper_shadow import rule_fingerprint
    else:
        raise KeyError(book)
    fingerprint = rule_fingerprint()
    if not isinstance(fingerprint, dict):
        raise TypeError("rule fingerprint is not an object")
    return fingerprint


def locked_fingerprint(spec: dict[str, Any], book: str) -> dict[str, Any]:
    if book == "swing_shadow":
        raw = spec["swing_shadow_12_1"]["fingerprint"]
    else:
        raw = spec[book]["fingerprint"]
    if not isinstance(raw, dict):
        raise TypeError("locked fingerprint is not an object")
    return raw


def fingerprint_diffs(live: dict[str, Any], locked: dict[str, Any]) -> list[str]:
    diffs: list[str] = []
    for key in sorted(set(live) | set(locked)):
        if live.get(key) != locked.get(key):
            diffs.append(f"{key}: live={live.get(key)!r} locked={locked.get(key)!r}")
    return diffs


def warn_book_drift(book: str) -> list[str]:
    """Log when ranking, entry, or exit constants differ from the locked spec.

    The spec file is not updated. No threshold is rewritten from this check.
    """
    try:
        spec = load_spec()
        diffs = fingerprint_diffs(live_fingerprint(book), locked_fingerprint(spec, book))
    except Exception as exc:
        LOG.warning("Paper book rule lock could not be checked for %s: %s", book, exc)
        return []
    if diffs:
        LOG.warning(
            "Locked paper rules drifted for %s (spec %s, lock date %s). %s. "
            "The locked spec was not changed and no rule was auto-tuned.",
            book,
            spec.get("spec_id"),
            spec.get("lock_date"),
            "; ".join(diffs),
        )
    return diffs
