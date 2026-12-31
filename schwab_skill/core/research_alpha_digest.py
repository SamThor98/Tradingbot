"""Alpha qualification digest: the reviewed statement, rechecked against its sources.

Research-only. The reviewed digest is a hash-pinned JSON file in the repo.
Every row names the source it was read from. A row shows its figure only when
that source is present and either matches its reviewed hash or still yields the
same figure. A missing or changed source withholds the figure and says why.

The edge ledger is required: without it, or if its plugin or floor settings
moved since the review, the whole digest is unavailable. This module never
writes, never fetches, and never changes a gate, a ledger, or a promotion.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.cio_evidence_paths import CIO_EVIDENCE_DIR, SKILL_DIR, evidence_dir
from core.point_in_time import market_today

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_alpha_digest_v1"
AUDIENCE_OPERATOR = "operator"
AUDIENCE_TENANT = "tenant"
STATUS_OK = "ok"
STATUS_PARTIAL = "partial"
STATUS_UNAVAILABLE = "unavailable"

DIGEST_PIN_ENV = "TRADINGBOT_CIO_ALPHA_DIGEST_PATH"
DIGEST_PIN_DEFAULT = SKILL_DIR / "core" / "pins" / "alpha_qualification_digest_v1.json"
DIGEST_SHA256 = "ac36fc46d3e1e38886f900f0db1e94ab46fe14606f0cbac79a9a3f16fd7e50a0"
DIGEST_BYTES = 6492
DIGEST_SCHEMA_ID = "cio_alpha_qualification_digest_v1"
EVIDENCE_DIR_ENV = "TRADINGBOT_CIO_ALPHA_DIGEST_EVIDENCE_DIR"
MAX_SOURCE_BYTES = 5_000_000

SECTIONS = ("measured", "exploratory", "diagnostic", "unmeasured")

# Row states.
VERIFIED = "verified"  # source bytes match the reviewed hash
CONFIRMED = "confirmed_live"  # source changed, but it still yields the reviewed figure
CHANGED = "changed_since_review"  # source now yields a different figure
SOURCE_CHANGED = "source_changed"  # source changed and the figure cannot be reread
SOURCE_MISSING = "source_missing"
SOURCE_UNREADABLE = "source_unreadable"  # present, but too large or not readable
CURRENT_STATES = frozenset({VERIFIED, CONFIRMED})

# source id -> (root, path under that root)
SOURCE_PATHS: dict[str, tuple[str, str]] = {
    "signal_edge_ledger": ("skill", "signal_edge_ledger.json"),
    "phase1_gate": ("skill", "phase1_progress_signal_gate.json"),
    "omega2_analysis": ("skill", "validation_artifacts/omega2/experiments_v2/analysis.json"),
    "stage2b_forensics": ("skill", "docs/apex/omega2/01_stage2b.md"),
    "cycle2_verdict": ("skill", "research/out/edge_discovery_cio_verdict.md"),
    "prospective_ledger": ("skill", "research/out/prospective/evidence_ledger.json"),
    "fip_report": ("alpha_evidence", "price_momentum_continuity/REPORT.md"),
    "accrual_result": ("alpha_evidence", "sec_cash_accrual_quality/result.json"),
    "accrual_diagnostics": ("alpha_evidence", "sec_cash_accrual_quality/audit_diagnostics.json"),
    "spy_gap": ("benchmark_qual", "missing_independent_market_coverage.json"),
    "mu_audit": ("digest", "mu_audit/RELEASE_REPORT.md"),
    "missing17_audit": ("digest", "missing17_audit/RELEASE_REPORT.md"),
    "e2_report": ("digest", "e2_prospective/RELEASE_REPORT.md"),
    "e2_manifest": ("digest", "e2_prospective/SOURCE_MANIFEST.json"),
    "e2_real_status": ("digest", "e2_prospective/REAL_STATUS.json"),
    "e2_fixture_results": ("digest", "e2_prospective/FIXTURE_RESULTS.json"),
    "alpha_disposition": ("digest", "alpha_disposition/alpha_disposition.json"),
}

# Rows whose figure was read from more than the one source they name.
EXTRA_ROW_SOURCES: dict[str, tuple[str, ...]] = {"e2": ("e2_fixture_results",)}

CAVEATS: tuple[str, ...] = (
    "A reviewed statement, not a forecast, and not a promotion.",
    "A figure is withheld when its source is missing or changed since the review.",
    "Empty books are not a profit factor.",
)


@dataclass(frozen=True)
class SourceCheck:
    """What is on disk for one source, compared with its reviewed receipt."""

    state: str
    data: bytes | None = None


def _floors_text(ledger: Any) -> str:
    floors = ledger["promotion_floors"]
    return f"PF mean >= {float(floors['pf_mean']):.2f} and worst-era PF >= {float(floors['worst_era_pf']):.2f}"


def _control_legacy_text(gate: Any) -> str:
    row = next(item for item in gate["ranking"] if item["config_id"] == "control_legacy")
    return f"PF mean {row['pf_mean_treatment']} / worst era {row['worst_era_pf_treatment']}"


def _omega2_text(analysis: Any) -> str:
    book = analysis["cells"]["op_pit_next_open"]["aggregate"]
    return f"PF mean {book['pf_mean']} / worst era {book['worst_era_pf']} / {book['pooled']['trades']} trades"


def _prospective_text(ledger: Any) -> str:
    return f"{len(ledger['consensus_snapshots'])} consensus snapshots / {ledger['real_events_stored']} real events"


# Rows that can be reread from their JSON source after it changes.
LIVE_READERS: dict[str, Callable[[Any], str]] = {
    "plugin_live": lambda ledger: str(ledger["plugin_live"]),
    "floors": _floors_text,
    "control_legacy": _control_legacy_text,
    "omega2_pit_next_open": _omega2_text,
    "e1_m1": _prospective_text,
}


def digest_pin_path() -> Path:
    raw = (os.environ.get(DIGEST_PIN_ENV) or "").strip()
    return Path(raw) if raw else DIGEST_PIN_DEFAULT


def digest_evidence_dir() -> Path:
    """Receipts with no other repo home. Same rule as core.cio_evidence_paths."""
    raw = (os.environ.get(EVIDENCE_DIR_ENV) or "").strip()
    return Path(raw) if raw else CIO_EVIDENCE_DIR / "alpha_digest"


def source_roots(skill_dir: Path = SKILL_DIR) -> dict[str, Path]:
    return {
        "skill": skill_dir,
        "alpha_evidence": evidence_dir("alpha_evidence"),
        "benchmark_qual": evidence_dir("benchmark_qual"),
        "digest": digest_evidence_dir(),
    }


def _read_bounded(path: Path) -> tuple[bytes | None, str]:
    """Return ``(bytes, "")``, or ``(None, missing|unreadable)``.

    A file that is present but too large or unreadable is not reported as missing.
    """
    try:
        if path.exists() and not path.is_file():
            LOG.warning("Digest source is not a regular file: %s", path.name)
            return None, SOURCE_UNREADABLE
        if not path.is_file():
            return None, SOURCE_MISSING
        if path.stat().st_size > MAX_SOURCE_BYTES:
            LOG.warning("Digest source exceeds %s bytes: %s", MAX_SOURCE_BYTES, path.name)
            return None, SOURCE_UNREADABLE
        return path.read_bytes(), ""
    except OSError as exc:
        LOG.warning("Digest source unreadable: %s (%s)", path.name, type(exc).__name__)
        return None, SOURCE_UNREADABLE


def _matches(data: bytes, expected_sha256: str) -> bool:
    """Compare hashes, allowing for Git line-ending conversion of text sources."""
    unix = data.replace(b"\r\n", b"\n")
    candidates = (data, unix, unix.replace(b"\n", b"\r\n"))
    return any(hashlib.sha256(item).hexdigest() == expected_sha256 for item in candidates)


def _load_pin(path: Path) -> tuple[dict[str, Any] | None, str]:
    data, problem = _read_bounded(path)
    if data is None:
        return None, "digest_pin_unreadable" if problem == SOURCE_UNREADABLE else "digest_pin_missing"
    if len(data) != DIGEST_BYTES or hashlib.sha256(data).hexdigest() != DIGEST_SHA256:
        return None, "digest_pin_mismatch"
    payload = json.loads(data)
    if payload.get("schema_id") != DIGEST_SCHEMA_ID:
        return None, "digest_pin_mismatch"
    return payload, ""


def _check_sources(receipts: Mapping[str, Any], roots: Mapping[str, Path]) -> dict[str, SourceCheck]:
    checks: dict[str, SourceCheck] = {}
    for source_id, receipt in receipts.items():
        location = SOURCE_PATHS.get(source_id)
        data, problem = _read_bounded(roots[location[0]] / location[1]) if location else (None, SOURCE_MISSING)
        if data is None:
            checks[source_id] = SourceCheck(problem or SOURCE_MISSING)
        elif _matches(data, receipt["sha256"]):
            checks[source_id] = SourceCheck(VERIFIED, data)
        else:
            checks[source_id] = SourceCheck(SOURCE_CHANGED, data)
    return checks


def _live_text(row_id: str, data: bytes | None) -> str | None:
    reader = LIVE_READERS.get(row_id)
    if reader is None or data is None:
        return None
    try:
        return reader(json.loads(data))
    except (KeyError, TypeError, ValueError, StopIteration) as exc:
        LOG.warning("Digest row %s could not be reread: %s", row_id, type(exc).__name__)
        return None


def _digest_row(sealed: Mapping[str, Any], checks: Mapping[str, SourceCheck]) -> dict[str, Any]:
    row_id = str(sealed["id"])
    source_id = str(sealed["source_id"])
    needed = [checks.get(key, SourceCheck(SOURCE_MISSING)) for key in (source_id, *EXTRA_ROW_SOURCES.get(row_id, ()))]
    reviewed = str(sealed["value"])
    value: str | None = None
    if any(check.state == SOURCE_UNREADABLE for check in needed):
        state = SOURCE_UNREADABLE
    elif any(check.state == SOURCE_MISSING for check in needed):
        state = SOURCE_MISSING
    elif all(check.state == VERIFIED for check in needed):
        state, value = VERIFIED, reviewed
    else:
        value = _live_text(row_id, needed[0].data)
        if value is None:
            state = SOURCE_CHANGED
        else:
            state = CONFIRMED if value == reviewed else CHANGED
    return {
        "id": row_id,
        "label": sealed["label"],
        "class": sealed["status"],
        "value": value,
        "state": state,
        "reviewed_value": reviewed if state == CHANGED else None,
        "source_id": source_id,
    }


def _ledger_books(ledger: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Books quoted straight from the edge ledger. Nothing is recomputed."""
    keys = ("role", "run_id", "n_trades", "pf_mean", "worst_era_pf", "clears_floors", "verdict", "generated_at")
    books = ledger.get("books")
    if not isinstance(books, list):
        LOG.warning("Edge ledger has no books list")
        return []
    return [{key: book.get(key) for key in keys} for book in books if isinstance(book, dict)]


def closed_alpha_digest(reason: str, *, audience: str = AUDIENCE_OPERATOR, authorized: bool = True) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "audience": audience,
        "authorized": authorized,
        "status": STATUS_UNAVAILABLE,
        "reason": reason,
        "as_of": None,
        "headline": None,
        "why": [],
        "what_would_change": [],
        "sections": {name: [] for name in SECTIONS},
        "ledger_updated": None,
        "ledger_books": [],
        "review_gaps": [],
        "sources": [],
        "qualification": False,
        "forecast": False,
        "caveats": list(CAVEATS),
    }


def build_alpha_digest(
    *,
    audience: str = AUDIENCE_TENANT,
    pin_path: Path | None = None,
    roots: Mapping[str, Path] | None = None,
    as_of: str | None = None,
) -> dict[str, Any]:
    """The reviewed digest with every figure rechecked against local sources."""
    if audience != AUDIENCE_OPERATOR:
        return closed_alpha_digest("tenant_local_reads_forbidden", audience=AUDIENCE_TENANT, authorized=False)
    sealed, problem = _load_pin(pin_path or digest_pin_path())
    if sealed is None:
        return closed_alpha_digest(problem)
    cutoff = as_of or market_today()
    if str(sealed.get("as_of") or "") > cutoff:
        return {**closed_alpha_digest("digest_after_as_of"), "as_of": sealed.get("as_of")}

    receipts: Mapping[str, Any] = sealed["source_receipts"]
    checks = _check_sources(receipts, roots or source_roots())
    ledger_check = checks["signal_edge_ledger"]
    ledger_bytes = ledger_check.data
    if ledger_bytes is None:
        ledger_reason = (
            "signal_edge_ledger_unreadable" if ledger_check.state == SOURCE_UNREADABLE else "signal_edge_ledger_missing"
        )
        return {**closed_alpha_digest(ledger_reason), "as_of": sealed["as_of"]}
    try:
        ledger = json.loads(ledger_bytes)
    except ValueError:
        ledger = None
    if not isinstance(ledger, dict):
        return {**closed_alpha_digest("signal_edge_ledger_unreadable"), "as_of": sealed["as_of"]}

    sections = {name: [_digest_row(row, checks) for row in sealed[name]] for name in SECTIONS}
    ledger_rows = [row for row in sections["measured"] if row["id"] in {"plugin_live", "floors"}]
    if len(ledger_rows) != 2 or any(row["state"] not in CURRENT_STATES for row in ledger_rows):
        return {**closed_alpha_digest("digest_outdated_versus_ledger"), "as_of": sealed["as_of"]}

    books = _ledger_books(ledger)
    gaps = [
        f"The edge ledger lists {book['run_id']} as clearing both floors "
        f"(PF mean {book['pf_mean']}, worst era {book['worst_era_pf']}). The reviewed digest does not mention it."
        for book in books
        if book["clears_floors"] is True
    ]
    if not books:
        gaps.append("The edge ledger lists no books, so the digest could not be checked against them.")
    all_rows = [row for rows in sections.values() for row in rows]
    gaps.extend(
        f"{row['label']} changed since the review." for row in all_rows if row["state"] in {CHANGED, SOURCE_CHANGED}
    )
    withheld = sum(1 for row in all_rows if row["value"] is None)
    if withheld:
        reason: str | None = "some_sources_unavailable"
    elif gaps:
        reason = "review_out_of_date"
    else:
        reason = None
    return {
        **closed_alpha_digest(""),
        "status": STATUS_PARTIAL if reason else STATUS_OK,
        "reason": reason,
        "as_of": sealed["as_of"],
        "headline": sealed["headline"],
        "why": list(sealed["why"]),
        "what_would_change": list(sealed["what_would_change"]),
        "sections": sections,
        "ledger_updated": ledger.get("updated"),
        "ledger_books": books,
        "review_gaps": gaps,
        "sources": [
            {"id": key, "state": checks[key].state, "reviewed_sha256": receipts[key]["sha256"]} for key in receipts
        ],
    }
