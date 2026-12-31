"""Fixed-root dispatch for reviewed candidate and shard operating history.

Read-only. Imports only the hash-pinned repo copies of the independently
reviewed adapters. Callers cannot supply paths, profiles, or adapter modules.
No network, no .env, no broker, no production mount.
"""

from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
from typing import Any

from core.cio_evidence_paths import compact_dir, companyfacts_zip, frozen_company_history_core

LOG = logging.getLogger(__name__)

CORE_DIR = Path(__file__).resolve().parent

CANDIDATE_ADAPTER_FILE = CORE_DIR / "research_candidate_company_operating_history.py"
SHARD_ADAPTER_FILE = CORE_DIR / "research_shard_company_operating_history.py"
FROZEN_CORE_FILE = CORE_DIR / "research_company_operating_history.py"

CANDIDATE_ADAPTER_SHA256 = "737f35d8670e36b371458249400bd71b8845fd39091f67a0979202bcfe743521"
CANDIDATE_ADAPTER_BYTES = 39165
SHARD_ADAPTER_SHA256 = "488141c7c26c5f3f684cb8cb99693a649c1f915ad8600721f74a26e33fbc3048"
SHARD_ADAPTER_BYTES = 41886
FROZEN_CORE_SHA256 = "a8c35fc54d75b0927051ffb8f4764d58f2e8388d9c11ae1b4d4d235c32bbf153"
FROZEN_CORE_BYTES = 102663

FIRST5_TICKERS: tuple[str, ...] = ("MSFT", "CAT", "AMZN", "AVGO", "AMD")
SHARD3_TICKERS: tuple[str, ...] = ("META", "GOOGL", "WMT")
REVIEWED_TICKERS: tuple[str, ...] = FIRST5_TICKERS + SHARD3_TICKERS
REVIEWED_AS_OF = "2026-12-29"

CANDIDATE_QUARANTINE_ROOT = Path(os.environ.get("TRADINGBOT_CIO_COMPANY_EXPANSION_DIR") or (Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "company_expansion"))
SHARD_SOURCE_ROOT = Path(os.environ.get("TRADINGBOT_CIO_COMPANY_SHARDS_DIR") or (Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "company_shards"))
SHARD_ADAPTER_ROOT = Path(os.environ.get("TRADINGBOT_CIO_COMPANY_SHARD_ADAPTER_DIR") or (Path(__file__).resolve().parents[2] / "data" / "cio_evidence" / "company_shard_adapter"))
COMPACT_DIR = compact_dir()
COMPANYFACTS_ZIP = companyfacts_zip()
FROZEN_CORE_PINNED = frozen_company_history_core()

CANDIDATE_SOURCE_PROFILE = "candidate_reviewed_quarantine"
SHARD_SOURCE_PROFILE = "shard_reviewed_quarantine"
SCHEMA_ID = "research_company_operating_history_v1"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400


def _sha256_file(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        LOG.warning("Candidate history dispatch could not hash a pinned module")
        return None


def _is_reparse_or_symlink(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
        info = path.lstat()
    except OSError:
        return True
    attributes = int(getattr(info, "st_file_attributes", 0) or 0)
    return bool(attributes & FILE_ATTRIBUTE_REPARSE_POINT)


def _plain_core_file(path: Path) -> bool:
    try:
        resolved = path.resolve()
        resolved.relative_to(CORE_DIR.resolve())
    except (OSError, ValueError):
        return False
    if _is_reparse_or_symlink(path) or _is_reparse_or_symlink(CORE_DIR):
        return False
    try:
        return path.is_file() and not path.is_symlink()
    except OSError:
        return False


def _same_fixed_root(actual: Any, expected: Path) -> bool:
    try:
        return Path(actual).resolve() == expected.resolve()
    except (OSError, TypeError, ValueError):
        return False


def verify_reviewed_adapter_modules() -> str | None:
    """Return a fail-closed reason when copied adapters or frozen core drift."""
    pins = (
        (CANDIDATE_ADAPTER_FILE, CANDIDATE_ADAPTER_SHA256, CANDIDATE_ADAPTER_BYTES),
        (SHARD_ADAPTER_FILE, SHARD_ADAPTER_SHA256, SHARD_ADAPTER_BYTES),
        (FROZEN_CORE_FILE, FROZEN_CORE_SHA256, FROZEN_CORE_BYTES),
    )
    for path, expected_hash, expected_bytes in pins:
        if not _plain_core_file(path):
            return "reviewed_adapter_module_unverified"
        try:
            size = path.stat().st_size
        except OSError:
            return "reviewed_adapter_module_unverified"
        if size != expected_bytes:
            return "reviewed_adapter_hash_mismatch"
        digest = _sha256_file(path)
        if digest != expected_hash:
            return "reviewed_adapter_hash_mismatch"
    return None


def _candidate_roots_ok(module: Any) -> bool:
    return (
        _same_fixed_root(getattr(module, "QUARANTINE_ROOT", None), CANDIDATE_QUARANTINE_ROOT)
        and _same_fixed_root(getattr(module, "COMPACT_DIR", None), COMPACT_DIR)
        and _same_fixed_root(getattr(module, "COMPANYFACTS_ZIP", None), COMPANYFACTS_ZIP)
        and _same_fixed_root(getattr(module, "FROZEN_CORE", None), FROZEN_CORE_PINNED)
        and getattr(module, "SOURCE_PROFILE", None) == CANDIDATE_SOURCE_PROFILE
        and tuple(getattr(module, "REVIEWED_TICKERS", ())) == FIRST5_TICKERS
        and getattr(module, "REVIEWED_AS_OF", None) == REVIEWED_AS_OF
        and getattr(module, "SCHEMA_ID", None) == SCHEMA_ID
    )


def _shard_roots_ok(module: Any) -> bool:
    return (
        _same_fixed_root(getattr(module, "SOURCE_ROOT", None), SHARD_SOURCE_ROOT)
        and _same_fixed_root(getattr(module, "ADAPTER_ROOT", None), SHARD_ADAPTER_ROOT)
        and _same_fixed_root(getattr(module, "COMPACT_DIR", None), COMPACT_DIR)
        and _same_fixed_root(getattr(module, "COMPANYFACTS_ZIP", None), COMPANYFACTS_ZIP)
        and _same_fixed_root(getattr(module, "FROZEN_CORE", None), FROZEN_CORE_PINNED)
        and getattr(module, "SOURCE_PROFILE", None) == SHARD_SOURCE_PROFILE
        and tuple(getattr(module, "REVIEWED_TICKERS", ())) == SHARD3_TICKERS
        and getattr(module, "REVIEWED_AS_OF", None) == REVIEWED_AS_OF
        and getattr(module, "SCHEMA_ID", None) == SCHEMA_ID
    )


def _module_file_ok(module: Any, expected: Path) -> bool:
    raw = getattr(module, "__file__", None)
    if not raw:
        return False
    try:
        return Path(raw).resolve() == expected.resolve()
    except (OSError, ValueError):
        return False


def expected_source_profile(ticker: str) -> str | None:
    if ticker in FIRST5_TICKERS:
        return CANDIDATE_SOURCE_PROFILE
    if ticker in SHARD3_TICKERS:
        return SHARD_SOURCE_PROFILE
    return None


def assemble_reviewed_candidate_history(ticker: str, as_of: str) -> dict[str, Any]:
    """Dispatch one reviewed ticker to the matching hash-pinned adapter."""
    symbol = str(ticker or "").strip().upper()
    if symbol not in REVIEWED_TICKERS or as_of != REVIEWED_AS_OF:
        return {
            "schema_id": SCHEMA_ID,
            "ok": False,
            "status": "rejected",
            "reason": "ticker_not_reviewed",
            "ticker": None,
            "as_of": None,
            "quarters": [],
            "quarter_count": 0,
            "receipts": [],
            "promotion": False,
            "pit_certified": False,
            "pit_eligible": False,
            "backtest_eligible": False,
            "production_integration": False,
            "alpha": None,
            "recommendation": None,
        }

    module_error = verify_reviewed_adapter_modules()
    if module_error:
        return {
            "schema_id": SCHEMA_ID,
            "ok": False,
            "status": "unavailable",
            "reason": module_error,
            "ticker": symbol,
            "as_of": as_of,
            "quarters": [],
            "quarter_count": 0,
            "receipts": [],
            "promotion": False,
            "pit_certified": False,
            "pit_eligible": False,
            "backtest_eligible": False,
            "production_integration": False,
            "alpha": None,
            "recommendation": None,
        }

    import core.research_candidate_company_operating_history as candidate_mod
    import core.research_shard_company_operating_history as shard_mod
    from core.research_candidate_company_operating_history import (
        assemble_candidate_company_operating_history,
    )
    from core.research_shard_company_operating_history import (
        assemble_shard_company_operating_history,
    )

    if not _module_file_ok(candidate_mod, CANDIDATE_ADAPTER_FILE) or not _module_file_ok(shard_mod, SHARD_ADAPTER_FILE):
        return {
            "schema_id": SCHEMA_ID,
            "ok": False,
            "status": "unavailable",
            "reason": "reviewed_adapter_import_unverified",
            "ticker": symbol,
            "as_of": as_of,
            "quarters": [],
            "quarter_count": 0,
            "receipts": [],
            "promotion": False,
            "pit_certified": False,
            "pit_eligible": False,
            "backtest_eligible": False,
            "production_integration": False,
            "alpha": None,
            "recommendation": None,
        }
    if not _candidate_roots_ok(candidate_mod) or not _shard_roots_ok(shard_mod):
        return {
            "schema_id": SCHEMA_ID,
            "ok": False,
            "status": "unavailable",
            "reason": "reviewed_adapter_root_unverified",
            "ticker": symbol,
            "as_of": as_of,
            "quarters": [],
            "quarter_count": 0,
            "receipts": [],
            "promotion": False,
            "pit_certified": False,
            "pit_eligible": False,
            "backtest_eligible": False,
            "production_integration": False,
            "alpha": None,
            "recommendation": None,
        }
    if symbol in FIRST5_TICKERS:
        payload = assemble_candidate_company_operating_history(symbol, as_of, audience="operator")
    else:
        payload = assemble_shard_company_operating_history(symbol, as_of, audience="operator")
    return (
        payload
        if isinstance(payload, dict)
        else {
            "schema_id": SCHEMA_ID,
            "ok": False,
            "status": "unavailable",
            "reason": "reviewed_adapter_payload_invalid",
            "ticker": symbol,
            "as_of": as_of,
            "quarters": [],
            "quarter_count": 0,
            "receipts": [],
            "promotion": False,
            "pit_certified": False,
            "pit_eligible": False,
            "backtest_eligible": False,
            "production_integration": False,
            "alpha": None,
            "recommendation": None,
        }
    )
