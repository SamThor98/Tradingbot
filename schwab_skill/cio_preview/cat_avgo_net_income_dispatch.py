"""Fixed-root dispatch for the approved report124 CAT/AVGO net-income adapter.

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
ADAPTER_ROOT = _evidence_dir("net_income_adapter")
ADAPTER_OUT = ADAPTER_ROOT / "out"
ADAPTER_FILE = ADAPTER_ROOT / "research_cat_avgo_net_income_operating_history.py"
CAT_RESULT_FILE = ADAPTER_OUT / "cat_net_income_result.json"
AVGO_RESULT_FILE = ADAPTER_OUT / "avgo_net_income_result.json"
REPORT124_FILE = ADAPTER_ROOT / "report124_cat_avgo_net_income_adapter.md"

EXPANSION_ROOT = _evidence_dir("company_expansion")
EXPANSION_OUT = EXPANSION_ROOT / "out"
REPORT121_ROOT = _evidence_dir("net_income_reconcile")
REPORT121_OUT = REPORT121_ROOT / "out"
FILINGS_DIR = REPORT121_OUT / "original_filings"
COMPACT_DIR = _compact_dir()
COMPANYFACTS_ZIP = _companyfacts_zip()
FROZEN_CORE = _frozen_core()
REPORT108_ADAPTER = EXPANSION_ROOT / "research_candidate_company_operating_history.py"
CAT_HISTORY = EXPANSION_OUT / "cat_validated_history.json"
AVGO_HISTORY = EXPANSION_OUT / "avgo_validated_history.json"

ADAPTER_SHA256 = "3dff717c1080fd0ba82ee51170f451765fd4341e1aae2d95679b3497212fa849"
ADAPTER_BYTES = 88389
CAT_RESULT_SHA256 = "9b1ee0edeff459a93fd9fd6f74780bf083f6d88c3759bfac05af18470d947c38"
CAT_RESULT_BYTES = 169437
AVGO_RESULT_SHA256 = "c69695b55c46bac27693be182490cf3cf592b9761c4d0f9fb80a6d9b831885ca"
AVGO_RESULT_BYTES = 167581
REPORT124_SHA256 = "18b8c51aafd4eb5bad848d4201031de6c1d7395403d9a8c47485ffd8fd4b06fc"
REPORT124_BYTES = 10699

MAX_ADAPTER_BYTES = 1_000_000
MAX_RESULT_BYTES = 1_000_000
MAX_REPORT_BYTES = 1_000_000

REVIEWED_TICKERS = frozenset({"CAT", "AVGO"})
REVIEWED_AS_OF = "2026-12-29"
SOURCE_PROFILE = "cat_avgo_net_income_reconciled_quarantine"
SCHEMA_ID = "research_company_operating_history_v1"
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
VERIFIED_MODULE_NAME = "research_cat_avgo_net_income_operating_history_verified"

RESULT_PINS: dict[str, tuple[Path, str, int]] = {
    "CAT": (CAT_RESULT_FILE, CAT_RESULT_SHA256, CAT_RESULT_BYTES),
    "AVGO": (AVGO_RESULT_FILE, AVGO_RESULT_SHA256, AVGO_RESULT_BYTES),
}

FIXED_ROOTS: tuple[Path, ...] = (
    ADAPTER_ROOT,
    ADAPTER_OUT,
    ADAPTER_FILE,
    CAT_RESULT_FILE,
    AVGO_RESULT_FILE,
    REPORT124_FILE,
    EXPANSION_ROOT,
    EXPANSION_OUT,
    REPORT108_ADAPTER,
    CAT_HISTORY,
    AVGO_HISTORY,
    REPORT121_ROOT,
    REPORT121_OUT,
    FILINGS_DIR,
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
            LOG.warning("Reconciled net-income dispatch rejected a reparse ancestor")
            return "reviewed_adapter_root_unverified"
    if (
        not ADAPTER_ROOT.is_dir()
        or not ADAPTER_OUT.is_dir()
        or not REPORT121_OUT.is_dir()
        or not EXPANSION_OUT.is_dir()
    ):
        return "reviewed_adapter_root_unverified"
    return None


def _bounded_read(
    path: Path,
    expected_hash: str,
    expected_bytes: int,
    max_bytes: int,
    root: Path,
) -> tuple[bytes | None, str | None]:
    if expected_bytes <= 0 or expected_bytes > max_bytes:
        return None, "reviewed_adapter_module_unverified"
    if not _plain_file(path, root):
        return None, "reviewed_adapter_module_unverified"
    try:
        size = path.lstat().st_size
    except OSError:
        LOG.warning("Reconciled net-income dispatch could not stat a pinned module")
        return None, "reviewed_adapter_module_unverified"
    if size != expected_bytes or size > max_bytes:
        return None, "reviewed_adapter_hash_mismatch"
    try:
        raw = path.read_bytes()
    except OSError:
        LOG.warning("Reconciled net-income dispatch could not read a pinned module")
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
        ADAPTER_ROOT,
    )
    if adapter_error or adapter_raw is None:
        return None, adapter_error or "reviewed_adapter_module_unverified"
    for ticker, (path, digest, size) in RESULT_PINS.items():
        _result_raw, result_error = _bounded_read(
            path, digest, size, MAX_RESULT_BYTES, ADAPTER_ROOT
        )
        if result_error:
            LOG.warning(
                "Reconciled net-income dispatch rejected signed %s result", ticker
            )
            return None, result_error
    _report_raw, report_error = _bounded_read(
        REPORT124_FILE,
        REPORT124_SHA256,
        REPORT124_BYTES,
        MAX_REPORT_BYTES,
        ADAPTER_ROOT,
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
        ("EXPANSION_ROOT", EXPANSION_ROOT),
        ("REPORT121_ROOT", REPORT121_ROOT),
        ("FILINGS_DIR", FILINGS_DIR),
        ("COMPACT_DIR", COMPACT_DIR),
        ("COMPANYFACTS_ZIP", COMPANYFACTS_ZIP),
        ("FROZEN_CORE", FROZEN_CORE),
        ("REPORT108_ADAPTER", REPORT108_ADAPTER),
    )
    for attr, root in expected:
        if not _same_fixed_root(getattr(module, attr, None), root):
            return False
    if getattr(module, "REVIEWED_AS_OF", None) != REVIEWED_AS_OF:
        return False
    if tuple(getattr(module, "REVIEWED_TICKERS", ())) != ("CAT", "AVGO"):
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
        LOG.warning(
            "Reconciled net-income dispatch could not compile verified adapter bytes"
        )
        return None, "reviewed_adapter_import_unverified"
    module = ModuleType(VERIFIED_MODULE_NAME)
    module.__file__ = str(ADAPTER_FILE)
    module.__name__ = VERIFIED_MODULE_NAME
    module.__package__ = None
    try:
        exec(code, module.__dict__)
    except Exception:
        LOG.warning(
            "Reconciled net-income dispatch could not exec verified adapter bytes"
        )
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


def load_signed_result(ticker: str) -> tuple[dict[str, Any] | None, str | None]:
    if ticker not in RESULT_PINS:
        return None, "reviewed_result_unverified"
    root_error = verify_fixed_roots()
    if root_error:
        return None, root_error
    path, digest, size = RESULT_PINS[ticker]
    raw, error = _bounded_read(path, digest, size, MAX_RESULT_BYTES, ADAPTER_ROOT)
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


def assemble_reconciled_net_income_history(ticker: str, as_of: str) -> dict[str, Any]:
    """Dispatch exact CAT/AVGO and 2026-12-29 through verified adapter bytes."""
    if ticker not in REVIEWED_TICKERS or as_of != REVIEWED_AS_OF:
        return _closed_dispatch(
            "ticker_not_reviewed"
            if ticker not in REVIEWED_TICKERS
            else "as_of_not_reviewed_cutoff",
            ticker=None,
            as_of=None,
            status="rejected" if ticker not in REVIEWED_TICKERS else "invalid",
        )

    module, load_error = load_verified_adapter()
    if load_error or module is None:
        return _closed_dispatch(
            load_error or "reviewed_adapter_module_unverified",
            ticker=ticker,
            as_of=REVIEWED_AS_OF,
            status="unavailable",
        )

    from company_recompute_memo import MEMO, GenerationChanged

    try:
        payload = MEMO.run(
            module,
            (ADAPTER_SHA256, ticker, REVIEWED_AS_OF),
            "assemble_cat_avgo_net_income_operating_history",
            "_recompute_issuer",
        )
    except GenerationChanged:
        return _closed_dispatch(
            "verified_source_generation_changed",
            ticker=ticker,
            as_of=REVIEWED_AS_OF,
            status="unavailable",
        )
    if isinstance(payload, dict):
        return payload
    return _closed_dispatch(
        "reviewed_adapter_payload_invalid",
        ticker=ticker,
        as_of=REVIEWED_AS_OF,
        status="unavailable",
    )
