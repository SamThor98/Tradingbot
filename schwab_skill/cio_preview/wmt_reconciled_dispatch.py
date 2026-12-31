"""Fixed-root dispatch for the approved report115 WMT reconciled adapter.

Read-only. Verifies adapter bytes, then compile/execs those already-verified
raw bytes. Does not reopen the adapter through a module loader or bytecode
cache. Callers cannot supply paths, profiles, or adapter modules. No network,
no .env, no broker, no mount.
"""

from __future__ import annotations

import hashlib
import json
import logging
import stat
from pathlib import Path
from types import ModuleType
from typing import Any

LOG = logging.getLogger(__name__)

from core.cio_evidence_paths import compact_dir as _compact_dir, companyfacts_zip as _companyfacts_zip, evidence_dir as _evidence_dir, frozen_company_history_core as _frozen_core
ADAPTER_ROOT = _evidence_dir("wmt_reconciled_adapter")
ADAPTER_OUT = ADAPTER_ROOT / "out"
ADAPTER_FILE = ADAPTER_ROOT / "research_wmt_reconciled_operating_history.py"
RESULT_FILE = ADAPTER_OUT / "wmt_reconciled_result.json"
REPORT115_FILE = ADAPTER_ROOT / "report115_wmt_reconciled_adapter.md"

SHARD_ROOT = _evidence_dir("company_shards")
REPORT111_ROOT = _evidence_dir("company_shard_adapter")
REPORT112_ROOT = _evidence_dir("statement_reconcile")
REPORT112_OUT = REPORT112_ROOT / "out"
FILINGS_DIR = REPORT112_OUT / "original_filings"
EXPANSION_ROOT = _evidence_dir("company_expansion")
COMPACT_DIR = _compact_dir()
COMPANYFACTS_ZIP = _companyfacts_zip()
FROZEN_CORE = _frozen_core()

ADAPTER_SHA256 = "16531eacce5f616ef652f313988443b163d7a10765bc04dde05f4273a2e31289"
ADAPTER_BYTES = 85055
RESULT_SHA256 = "2d57d132a7600831c520d0d265e226a5d839eeb14a426dd1a19fe6039dc8130b"
RESULT_BYTES = 161657
REPORT115_SHA256 = "4a7a4394493b4ae7ec9b6eaebed99f64db42011b83c199d46668210c79d17942"
REPORT115_BYTES = 8599

MAX_ADAPTER_BYTES = 1_000_000
MAX_RESULT_BYTES = 1_000_000
MAX_REPORT_BYTES = 1_000_000

REVIEWED_TICKER = "WMT"
REVIEWED_AS_OF = "2026-12-29"
SOURCE_PROFILE = "wmt_reconciled_quarantine"
SCHEMA_ID = "research_company_operating_history_v1"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
VERIFIED_MODULE_NAME = "research_wmt_reconciled_operating_history_verified"

FIXED_ROOTS: tuple[Path, ...] = (
    ADAPTER_ROOT,
    ADAPTER_OUT,
    ADAPTER_FILE,
    RESULT_FILE,
    REPORT115_FILE,
    SHARD_ROOT,
    REPORT111_ROOT,
    REPORT112_ROOT,
    REPORT112_OUT,
    FILINGS_DIR,
    EXPANSION_ROOT,
    COMPACT_DIR,
    COMPANYFACTS_ZIP,
    FROZEN_CORE,
)

_ADAPTER_MODULE: ModuleType | None = None
_ADAPTER_EXECUTED_SHA256: str | None = None


def _sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _is_reparse_or_symlink(path: Path) -> bool:
    try:
        if path.is_symlink():
            return True
        info = path.lstat()
    except OSError:
        return True
    attributes = int(getattr(info, "st_file_attributes", 0) or 0)
    return bool(attributes & FILE_ATTRIBUTE_REPARSE_POINT)


def _has_reparse_ancestor(path: Path) -> bool:
    current = path
    for _ in range(64):
        try:
            present = current.exists() or current.is_symlink()
        except OSError:
            return True
        if present and _is_reparse_or_symlink(current):
            return True
        parent = current.parent
        if parent == current:
            return False
        current = parent
    return True


def _plain_file(path: Path, root: Path) -> bool:
    if not path.is_absolute() or not root.is_absolute():
        return False
    if ".." in path.parts or ".." in root.parts:
        return False
    if _has_reparse_ancestor(path) or _has_reparse_ancestor(root):
        return False
    try:
        path.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return False
    try:
        info = path.lstat()
    except OSError:
        return False
    if not stat.S_ISREG(info.st_mode):
        return False
    return not path.is_symlink()


def verify_fixed_roots() -> str | None:
    """Fail closed when any fixed root or out/ ancestor is a reparse point."""
    for path in FIXED_ROOTS:
        if not path.is_absolute() or ".." in path.parts:
            return "reviewed_adapter_root_unverified"
        if _has_reparse_ancestor(path):
            LOG.warning("Reconciled WMT dispatch rejected a reparse ancestor")
            return "reviewed_adapter_root_unverified"
    if not ADAPTER_ROOT.is_dir() or not ADAPTER_OUT.is_dir():
        return "reviewed_adapter_root_unverified"
    return None


def _bounded_read(
    path: Path,
    expected_hash: str,
    expected_bytes: int,
    max_bytes: int,
) -> tuple[bytes | None, str | None]:
    if expected_bytes <= 0 or expected_bytes > max_bytes:
        return None, "reviewed_adapter_module_unverified"
    if not _plain_file(path, ADAPTER_ROOT):
        return None, "reviewed_adapter_module_unverified"
    try:
        size = path.lstat().st_size
    except OSError:
        LOG.warning("Reconciled WMT dispatch could not stat a pinned module")
        return None, "reviewed_adapter_module_unverified"
    if size != expected_bytes or size > max_bytes:
        return None, "reviewed_adapter_hash_mismatch"
    try:
        raw = path.read_bytes()
    except OSError:
        LOG.warning("Reconciled WMT dispatch could not read a pinned module")
        return None, "reviewed_adapter_module_unverified"
    if len(raw) != expected_bytes or len(raw) > max_bytes:
        return None, "reviewed_adapter_hash_mismatch"
    if _sha256_bytes(raw) != expected_hash:
        return None, "reviewed_adapter_hash_mismatch"
    return raw, None


def verify_signed_adapter_bytes() -> tuple[bytes | None, str | None]:
    """Return verified adapter bytes, or a fail-closed reason."""
    root_error = verify_fixed_roots()
    if root_error:
        return None, root_error
    adapter_raw, adapter_error = _bounded_read(
        ADAPTER_FILE,
        ADAPTER_SHA256,
        ADAPTER_BYTES,
        MAX_ADAPTER_BYTES,
    )
    if adapter_error or adapter_raw is None:
        return None, adapter_error or "reviewed_adapter_module_unverified"
    _result_raw, result_error = _bounded_read(
        RESULT_FILE,
        RESULT_SHA256,
        RESULT_BYTES,
        MAX_RESULT_BYTES,
    )
    if result_error:
        return None, result_error
    _report_raw, report_error = _bounded_read(
        REPORT115_FILE,
        REPORT115_SHA256,
        REPORT115_BYTES,
        MAX_REPORT_BYTES,
    )
    if report_error:
        return None, report_error
    return adapter_raw, None


def _same_fixed_root(actual: Any, expected: Path) -> bool:
    try:
        actual_path = Path(actual)
    except (TypeError, ValueError):
        return False
    if _has_reparse_ancestor(actual_path) or _has_reparse_ancestor(expected):
        return False
    try:
        return actual_path.resolve() == expected.resolve()
    except (OSError, TypeError, ValueError):
        return False


def _module_roots_ok(module: ModuleType) -> bool:
    expected = (
        ("ADAPTER_ROOT", ADAPTER_ROOT),
        ("SHARD_ROOT", SHARD_ROOT),
        ("REPORT111_ROOT", REPORT111_ROOT),
        ("REPORT112_ROOT", REPORT112_ROOT),
        ("FILINGS_DIR", FILINGS_DIR),
        ("EXPANSION_ROOT", EXPANSION_ROOT),
        ("COMPACT_DIR", COMPACT_DIR),
        ("COMPANYFACTS_ZIP", COMPANYFACTS_ZIP),
        ("FROZEN_CORE", FROZEN_CORE),
    )
    for attr, root in expected:
        if not _same_fixed_root(getattr(module, attr, None), root):
            return False
    if getattr(module, "REVIEWED_AS_OF", None) != REVIEWED_AS_OF:
        return False
    if getattr(module, "WMT_TICKER", None) != REVIEWED_TICKER:
        return False
    if getattr(module, "SOURCE_PROFILE", None) != SOURCE_PROFILE:
        return False
    if getattr(module, "SCHEMA_ID", None) != SCHEMA_ID:
        return False
    return True


def _exec_verified_adapter_bytes(raw: bytes) -> tuple[ModuleType | None, str | None]:
    """Compile and exec already hash-verified adapter bytes. No path reopen."""
    if len(raw) != ADAPTER_BYTES or _sha256_bytes(raw) != ADAPTER_SHA256:
        return None, "reviewed_adapter_hash_mismatch"
    try:
        code = compile(raw, str(ADAPTER_FILE), "exec", dont_inherit=True)
    except (SyntaxError, ValueError, TypeError):
        LOG.warning("Reconciled WMT dispatch could not compile verified adapter bytes")
        return None, "reviewed_adapter_import_unverified"
    module = ModuleType(VERIFIED_MODULE_NAME)
    module.__file__ = str(ADAPTER_FILE)
    module.__name__ = VERIFIED_MODULE_NAME
    module.__package__ = None
    try:
        exec(code, module.__dict__)
    except Exception:
        LOG.warning("Reconciled WMT dispatch could not exec verified adapter bytes")
        return None, "reviewed_adapter_import_unverified"
    module_file = getattr(module, "__file__", None)
    if not module_file or Path(module_file) != ADAPTER_FILE:
        return None, "reviewed_adapter_import_unverified"
    if not _module_roots_ok(module):
        return None, "reviewed_adapter_root_unverified"
    return module, None


def load_verified_adapter() -> tuple[ModuleType | None, str | None]:
    """Exec the approved adapter only from already hash-verified raw bytes."""
    global _ADAPTER_MODULE, _ADAPTER_EXECUTED_SHA256
    adapter_raw, pin_error = verify_signed_adapter_bytes()
    if pin_error or adapter_raw is None:
        _ADAPTER_MODULE = None
        _ADAPTER_EXECUTED_SHA256 = None
        return None, pin_error or "reviewed_adapter_module_unverified"
    executed_sha = _sha256_bytes(adapter_raw)
    if (
        _ADAPTER_MODULE is not None
        and _ADAPTER_EXECUTED_SHA256 == executed_sha
        and getattr(_ADAPTER_MODULE, "__file__", None) == str(ADAPTER_FILE)
        and _module_roots_ok(_ADAPTER_MODULE)
    ):
        return _ADAPTER_MODULE, None
    module, exec_error = _exec_verified_adapter_bytes(adapter_raw)
    if exec_error or module is None:
        _ADAPTER_MODULE = None
        _ADAPTER_EXECUTED_SHA256 = None
        return None, exec_error or "reviewed_adapter_import_unverified"
    _ADAPTER_MODULE = module
    _ADAPTER_EXECUTED_SHA256 = executed_sha
    return module, None


def load_signed_result() -> tuple[dict[str, Any] | None, str | None]:
    root_error = verify_fixed_roots()
    if root_error:
        return None, root_error
    raw, error = _bounded_read(
        RESULT_FILE, RESULT_SHA256, RESULT_BYTES, MAX_RESULT_BYTES
    )
    if error or raw is None:
        return None, error or "reviewed_result_unverified"
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, "reviewed_result_unverified"
    if not isinstance(payload, dict):
        return None, "reviewed_result_unverified"
    return payload, None


def _closed_dispatch(
    reason: str, *, ticker: str | None, as_of: str | None, status: str
) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "ok": False,
        "status": status,
        "reason": reason,
        "ticker": ticker,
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
        "source_profile": None,
    }


def assemble_reconciled_wmt_history(ticker: str, as_of: str) -> dict[str, Any]:
    """Dispatch exact WMT / 2026-12-29 history through verified adapter bytes."""
    if ticker != REVIEWED_TICKER or as_of != REVIEWED_AS_OF:
        return _closed_dispatch(
            "ticker_not_reviewed"
            if ticker != REVIEWED_TICKER
            else "as_of_not_reviewed_cutoff",
            ticker=None,
            as_of=None,
            status="rejected" if ticker != REVIEWED_TICKER else "invalid",
        )

    module, load_error = load_verified_adapter()
    if load_error or module is None:
        return _closed_dispatch(
            load_error or "reviewed_adapter_module_unverified",
            ticker=REVIEWED_TICKER,
            as_of=REVIEWED_AS_OF,
            status="unavailable",
        )

    from company_recompute_memo import MEMO, GenerationChanged

    try:
        payload = MEMO.run(
            module,
            (ADAPTER_SHA256, REVIEWED_TICKER, REVIEWED_AS_OF),
            "assemble_wmt_reconciled_operating_history",
            "_recompute_wmt",
        )
    except GenerationChanged:
        return _closed_dispatch(
            "verified_source_generation_changed",
            ticker=REVIEWED_TICKER,
            as_of=REVIEWED_AS_OF,
            status="unavailable",
        )
    if isinstance(payload, dict):
        return payload
    return _closed_dispatch(
        "reviewed_adapter_payload_invalid",
        ticker=REVIEWED_TICKER,
        as_of=REVIEWED_AS_OF,
        status="unavailable",
    )
