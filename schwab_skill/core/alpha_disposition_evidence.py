"""Read-only alpha disposition evidence: what happened to each candidate, and why.

The reviewed envelope quotes stored study results. Nothing here scores, ranks,
promotes, or recomputes a study. Bytes that do not match the reviewed pin are
never served.

The envelope is a frozen review. Its cited source files can move on afterwards,
so each one is hashed again. A candidate citing a changed file, or a file that
could not be rechecked, is flagged instead of being shown as current.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import os
import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path, PureWindowsPath
from typing import Any
from zoneinfo import ZoneInfo

LOG = logging.getLogger(__name__)

SCHEMA_ID = "alpha_disposition_evidence_v1"
ENVELOPE_SCHEMA_ID = "alpha_disposition_v1"
ENVELOPE_FILENAME = "alpha_disposition.json"
PIN_FILENAME = "alpha_disposition.pin.json"
PIN_SCHEMA_ID = "alpha_disposition_pin_v1"

# Same resolution pattern as core.cio_evidence_paths: a non-empty environment
# variable wins, otherwise data/cio_evidence/<name> under the repo root.
ENVELOPE_DIR_ENV = "TRADINGBOT_CIO_ALPHA_DISPOSITION_DIR"
ALPHA_EVIDENCE_DIR_ENV = "TRADINGBOT_CIO_EVIDENCE_ROOT"

SKILL_DIR = Path(__file__).resolve().parents[1]
CIO_EVIDENCE_DIR = SKILL_DIR.parent / "data" / "cio_evidence"

DISPOSITIONS = (
    "rejected",
    "data_blocked",
    "future_unmeasured",
    "diagnostic_not_actionable",
    "unknown",
)

SOURCE_UNCHANGED = "unchanged"
SOURCE_CHANGED = "changed_since_review"
SOURCE_NOT_PRESENT = "not_present"
SOURCE_UNREADABLE = "unreadable"

_MAX_FILE_BYTES = 5_000_000
_MARKET_TZ = ZoneInfo("America/New_York")
_ISO_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_SHA256_RE = re.compile(r"[0-9a-f]{64}")
_CLOCK_KEYS = ("source_clock", "filesystem_mtime_utc")
_ENVELOPE_FLAGS: dict[str, Any] = {
    "schema_id": ENVELOPE_SCHEMA_ID,
    "ok": True,
    "status": "ok",
    "research_only": True,
    "read_only": True,
    "promotion": False,
    "alpha_claim": False,
    "profitability_claim": False,
    "cross_strategy_ranking": None,
}


def _resolve_dir(env_name: str, default_name: str) -> Path:
    raw = (os.environ.get(env_name) or "").strip()
    return Path(raw) if raw else CIO_EVIDENCE_DIR / default_name


def envelope_path() -> Path:
    return _resolve_dir(ENVELOPE_DIR_ENV, "alpha_disposition") / ENVELOPE_FILENAME


def pin_path() -> Path:
    return envelope_path().with_name(PIN_FILENAME)


def source_roots() -> tuple[Path, ...]:
    """Folders that hold the files the envelope cites."""
    return (SKILL_DIR, _resolve_dir(ALPHA_EVIDENCE_DIR_ENV, "alpha_evidence"))


def parse_as_of(value: str) -> date | None:
    if not _ISO_DATE_RE.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def closed_payload(reason: str, *, status: str = "unavailable", requested_as_of: str | None = None) -> dict[str, Any]:
    """Explicit empty result. Counts are null because nothing was measured."""
    return {
        "schema_id": SCHEMA_ID,
        "ok": False,
        "status": status,
        "reason": reason,
        "as_of": None,
        "requested_as_of": requested_as_of,
        "evidence_clock": None,
        "envelope_sha256": None,
        "counts": None,
        "items": [],
        "sources": [],
        "changed_source_ids": [],
        "unverified_source_ids": [],
        "gate": None,
        "ledger_quote": None,
        **_research_flags(),
    }


def _research_flags() -> dict[str, Any]:
    return {
        "research_only": True,
        "read_only": True,
        "promotion": False,
        "alpha_claim": False,
        "profitability_claim": False,
        "cross_strategy_ranking": None,
    }


def _read_bounded(path: Path) -> bytes | None:
    try:
        if not path.is_file() or path.stat().st_size > _MAX_FILE_BYTES:
            return None
        return path.read_bytes()
    except OSError as exc:
        LOG.warning("Alpha disposition evidence could not read %s: %s", path.name, type(exc).__name__)
        return None


def _parse_clock(value: Any) -> tuple[date, str] | None:
    """Return the New York market date of a stored clock, and the clock itself."""
    if not isinstance(value, str):
        return None
    day = parse_as_of(value)
    if day is not None:
        return day, value
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if stamp.tzinfo is None:
        return None
    return stamp.astimezone(_MARKET_TZ).date(), value


def _relpath_ok(value: Any) -> bool:
    if not isinstance(value, str) or not value:
        return False
    path = PureWindowsPath(value)
    return not path.drive and not path.root and ".." not in path.parts


def _contract_ok(envelope: Any) -> bool:
    """Structural checks that every served envelope has to pass."""
    if not isinstance(envelope, dict):
        return False
    for key, expected in _ENVELOPE_FLAGS.items():
        if key not in envelope or envelope[key] != expected:
            return False
    items, sources = envelope.get("items"), envelope.get("sources")
    if not isinstance(items, list) or not items or not isinstance(sources, list) or not sources:
        return False

    source_ids: set[str] = set()
    for source in sources:
        if not isinstance(source, dict) or not isinstance(source.get("id"), str):
            return False
        if source["id"] in source_ids or not _relpath_ok(source.get("relpath")):
            return False
        if not _SHA256_RE.fullmatch(str(source.get("sha256"))):
            return False
        # Both clocks feed the as_of cutoff, so one that cannot be read must not be skipped.
        if any(_parse_clock(source.get(key)) is None for key in _CLOCK_KEYS):
            return False
        source_ids.add(source["id"])

    item_ids: set[str] = set()
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or item["id"] in item_ids:
            return False
        if item.get("disposition") not in DISPOSITIONS or item.get("promotion") is not False:
            return False
        if not isinstance(item.get("why"), str) or not item["why"]:
            return False
        cited = item.get("source_ids")
        if not isinstance(cited, list) or not cited or not source_ids.issuperset(cited):
            return False
        item_ids.add(item["id"])

    tally = Counter(item["disposition"] for item in items)
    return envelope.get("counts") == {name: tally[name] for name in DISPOSITIONS}


def _evidence_clock(sources: list[dict[str, Any]]) -> tuple[date, str]:
    """Latest clock behind the review.

    A file can be written after the clock it declares, so both count.
    """
    clocks = [
        parsed for source in sources for key in _CLOCK_KEYS if (parsed := _parse_clock(source.get(key))) is not None
    ]
    return max(clocks)


def _source_candidates(source: dict[str, Any], roots: tuple[Path, ...]) -> list[Path]:
    relpath = str(source["relpath"])
    paths = [root / relpath for root in roots]
    prefix = "validation_artifacts/"
    if relpath.startswith(prefix):
        from core.cio_evidence_paths import validation_artifacts_dir

        paths.append(validation_artifacts_dir() / relpath[len(prefix) :])
    return paths


def _source_state(source: dict[str, Any], roots: tuple[Path, ...]) -> str:
    seen_unreadable = False
    for path in _source_candidates(source, roots):
        raw = _read_bounded(path)
        if raw is not None:
            return SOURCE_UNCHANGED if hashlib.sha256(raw).hexdigest() == source["sha256"] else SOURCE_CHANGED
        if os.path.lexists(path):
            seen_unreadable = True
    return SOURCE_UNREADABLE if seen_unreadable else SOURCE_NOT_PRESENT


def _pin_ok(pin: Any, envelope: dict[str, Any], digest: str, nbytes: int) -> bool:
    if not isinstance(pin, dict) or pin.get("schema_id") != PIN_SCHEMA_ID:
        return False
    if pin.get("envelope_sha256") != digest:
        return False
    expected_bytes = pin.get("envelope_bytes")
    if not isinstance(expected_bytes, int) or isinstance(expected_bytes, bool) or expected_bytes != nbytes:
        return False
    rows = pin.get("sources")
    if not isinstance(rows, list):
        return False
    pinned: set[tuple[Any, Any, Any]] = set()
    for row in rows:
        if not isinstance(row, dict):
            return False
        pinned.add((row.get("id"), row.get("relpath"), row.get("sha256")))
    cited = {(source["id"], source["relpath"], source["sha256"]) for source in envelope["sources"]}
    return pinned == cited


def build_payload(
    envelope: dict[str, Any],
    *,
    envelope_sha256: str,
    source_states: dict[str, str],
    requested_as_of: date | None = None,
) -> dict[str, Any]:
    """Pure projection of a contract-checked envelope into the served payload."""
    requested = requested_as_of.isoformat() if requested_as_of else None
    evidence_date, clock = _evidence_clock(envelope["sources"])
    if requested_as_of is not None and requested_as_of < evidence_date:
        return closed_payload("evidence_after_as_of", requested_as_of=requested)

    sources = [{**source, "current_state": source_states[source["id"]]} for source in envelope["sources"]]
    changed = [source["id"] for source in sources if source["current_state"] == SOURCE_CHANGED]
    unverified = [
        source["id"] for source in sources if source["current_state"] not in (SOURCE_UNCHANGED, SOURCE_CHANGED)
    ]
    items = [
        {
            **item,
            "changed_source_ids": [source_id for source_id in item["source_ids"] if source_id in changed],
            "unverified_source_ids": [source_id for source_id in item["source_ids"] if source_id in unverified],
        }
        for item in envelope["items"]
    ]
    reason = None
    if changed:
        reason = "sources_changed_since_review"
    elif unverified:
        reason = "sources_not_rechecked"
    return copy.deepcopy(
        {
            "schema_id": SCHEMA_ID,
            "ok": True,
            "status": "partial" if reason else "ok",
            "reason": reason,
            "as_of": evidence_date.isoformat(),
            "requested_as_of": requested,
            "evidence_clock": clock,
            "envelope_sha256": envelope_sha256,
            "counts": envelope["counts"],
            "items": items,
            "sources": sources,
            "changed_source_ids": changed,
            "unverified_source_ids": unverified,
            "gate": envelope.get("gate"),
            "ledger_quote": envelope.get("ledger_quote"),
            **_research_flags(),
        }
    )


def load_alpha_disposition_evidence(requested_as_of: date | None = None) -> dict[str, Any]:
    """Load the pinned envelope, or say explicitly why it is unavailable."""
    requested = requested_as_of.isoformat() if requested_as_of else None
    path = envelope_path()
    if not path.is_file():
        return closed_payload("evidence_file_missing", requested_as_of=requested)
    raw = _read_bounded(path)
    if raw is None:
        return closed_payload("evidence_file_unreadable", requested_as_of=requested)
    digest = hashlib.sha256(raw).hexdigest()
    pin_file = pin_path()
    if not pin_file.is_file():
        return closed_payload("evidence_pin_missing", requested_as_of=requested)
    pin_raw = _read_bounded(pin_file)
    if pin_raw is None:
        return closed_payload("evidence_pin_unreadable", requested_as_of=requested)
    try:
        pin = json.loads(pin_raw)
    except ValueError:
        return closed_payload("evidence_pin_invalid", requested_as_of=requested)
    if not isinstance(pin, dict) or pin.get("schema_id") != PIN_SCHEMA_ID:
        return closed_payload("evidence_pin_invalid", requested_as_of=requested)
    if pin.get("envelope_sha256") != digest:
        return closed_payload("evidence_hash_mismatch", requested_as_of=requested)
    expected_bytes = pin.get("envelope_bytes")
    if not isinstance(expected_bytes, int) or isinstance(expected_bytes, bool):
        return closed_payload("evidence_pin_invalid", requested_as_of=requested)
    if expected_bytes != len(raw):
        return closed_payload("evidence_hash_mismatch", requested_as_of=requested)
    try:
        envelope = json.loads(raw)
    except ValueError:
        return closed_payload("evidence_malformed", requested_as_of=requested)
    if not _contract_ok(envelope):
        return closed_payload("evidence_contract_mismatch", requested_as_of=requested)
    if not _pin_ok(pin, envelope, digest, len(raw)):
        return closed_payload("evidence_pin_mismatch", requested_as_of=requested)
    roots = source_roots()
    return build_payload(
        envelope,
        envelope_sha256=digest,
        source_states={source["id"]: _source_state(source, roots) for source in envelope["sources"]},
        requested_as_of=requested_as_of,
    )
