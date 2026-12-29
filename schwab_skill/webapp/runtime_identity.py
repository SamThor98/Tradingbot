"""Content-based identity for the backend source tree and stored snapshots."""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
UI_CONTRACT_VERSION = "2026-04-webapp-stabilization"
IDENTITY_SCHEMA = 1
METHODOLOGY_KEY = "methodology"

_BACKEND_DIRS = ("alembic", "core", "research", "webapp")
_SKIP_DIRS = frozenset({"__pycache__", "node_modules", "static", "out"})
_POLICY_FILES = (
    "backtest_guardrail_policy.json",
    "core/paper_book_rules_v1.json",
    "os_bar.json",
)
_DEPLOY_ENV = ("APP_VERSION", "RENDER_GIT_COMMIT", "GIT_COMMIT", "SOURCE_VERSION")
_BACKTEST_FILES = (
    "backtest.py",
    "backtest_intelligence.py",
    "webapp/backtest_spec.py",
    "research/price_source.py",
    "research/runtime.py",
    "research/feature_engine.py",
    "research/infer.py",
    "research/paths.py",
    "research/train.py",
)
_SCAN_FILES = (
    "webapp/scan_payload.py",
    "research/runtime.py",
    "research/feature_engine.py",
    "research/shadow_evidence.py",
    "research/infer.py",
    "research/paths.py",
    "research/train.py",
)
_HUB_FILES = (
    "webapp/backtest_hub.py",
    "webapp/backtest_labels.py",
    "webapp/backtest_leaderboard.py",
    "webapp/main.py",
)
_MODE_KEYS = (
    "CONFLUENCE_GATE_MODE",
    "CORRELATION_GUARD_MODE",
    "EARLY_STOP_GATE_MODE",
    "ENTRY_TIMING_SHADOW_MODE",
    "EVENT_RISK_MODE",
    "EXEC_QUALITY_MODE",
    "EXIT_MANAGER_MODE",
    "FORENSIC_FILTER_MODE",
    "META_POLICY_MODE",
    "PTS_52W_CAP_MODE",
    "QUALITY_GATES_MODE",
    "RANK_FILTER_V2_MODE",
    "RANK_SCORE_V2_MODE",
    "REGIME_V2_MODE",
    "SCAN_SECTOR_GATE_MODE",
    "SCAN_VCP_GATE_MODE",
    "BACKTEST_ENTRY_FILL",
)


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def combine_digests(entries: Iterable[tuple[str, str]], length: int = 12) -> str:
    digest = hashlib.sha256()
    for name, value in sorted(entries):
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(value.encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()[:length]


def backend_source_files(root: Path) -> list[str]:
    found: set[str] = {p.name for p in root.glob("*.py") if p.is_file()}
    for top in _BACKEND_DIRS:
        base = root / top
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS and not d.startswith(".")]
            for filename in filenames:
                if filename.endswith(".py"):
                    found.add(Path(dirpath, filename).relative_to(root).as_posix())
    found.update(rel for rel in _POLICY_FILES if (root / rel).is_file())
    return sorted(found)


def backend_digests(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for rel in backend_source_files(root):
        try:
            out[rel] = file_digest(root / rel)
        except OSError:
            out[rel] = "unreadable"
    return out


def _git(root: Path, *args: str, timeout: float = 5.0) -> str | None:
    env = dict(os.environ)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(root),
            capture_output=True,
            timeout=timeout,
            check=False,
            env=env,
        )
    except Exception:
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", errors="replace")


def deploy_revision(root: Path) -> str:
    for name in _DEPLOY_ENV:
        value = (os.getenv(name) or "").strip()
        if value:
            return re.sub(r"[^A-Za-z0-9._-]", "", value)[:12] or "unknown"
    sha = (_git(root, "rev-parse", "--short=12", "HEAD", timeout=3.0) or "").strip()
    return sha or "unknown"


def _changed_paths(root: Path) -> list[str] | None:
    """Paths relative to ``root`` that differ from HEAD; None when git is unavailable."""
    prefix_raw = _git(root, "rev-parse", "--show-prefix", timeout=3.0)
    status = _git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", ".", timeout=10.0)
    if prefix_raw is None or status is None:
        return None
    prefix = prefix_raw.strip()
    parts = status.split("\0")
    paths: list[str] = []
    index = 0
    while index < len(parts):
        entry = parts[index]
        index += 1
        if len(entry) < 4:
            continue
        code, path = entry[:2], entry[3:]
        if "R" in code or "C" in code:
            index += 1
        if path.startswith(prefix):
            paths.append(path[len(prefix) :])
    return paths


def _is_backend_path(rel: str) -> bool:
    if rel in _POLICY_FILES:
        return True
    if not rel.endswith(".py"):
        return False
    parts = rel.split("/")
    if len(parts) == 1:
        return True
    if parts[0] not in _BACKEND_DIRS:
        return False
    return not any(p in _SKIP_DIRS or p.startswith(".") for p in parts[1:-1])


def _methodology_files(kind: str, files: Iterable[str]) -> list[str]:
    available = set(files)
    if kind == "backtest_hub":
        return [rel for rel in _HUB_FILES if rel in available]
    signal = [
        rel
        for rel in available
        if rel not in _BACKTEST_FILES
        and ("/" not in rel or (rel.startswith("core/") and not rel.startswith("core/trading_os/")))
    ]
    if kind == "backtest":
        extra = [rel for rel in _BACKTEST_FILES if rel in available]
        return signal + extra
    if kind == "scan":
        extra = [rel for rel in _SCAN_FILES if rel in available]
        return signal + extra
    return list(available)


@dataclass(frozen=True)
class RuntimeIdentity:
    root: Path
    revision: str
    backend_tree: str
    source_state: str
    changed_backend: int
    changed_static: int
    repo_uncommitted: bool
    digests: Mapping[str, str] = field(repr=False)
    methodology: Mapping[str, str] = field(default_factory=dict)

    @property
    def source_identity(self) -> str:
        if self.source_state == "committed":
            return f"{self.revision}@{self.backend_tree}"
        marker = "dirty" if self.source_state == "working_tree" else "unverified"
        return f"{self.revision}+{marker}.{self.backend_tree}"

    def public(self) -> dict[str, Any]:
        return {
            "schema": IDENTITY_SCHEMA,
            "revision": self.revision,
            "backend_tree": self.backend_tree,
            "source_state": self.source_state,
            "source_identity": self.source_identity,
            "changed_backend_files": self.changed_backend,
            "changed_static_files": self.changed_static,
            "backend_files": len(self.digests),
            "ui_contract_version": UI_CONTRACT_VERSION,
        }


def build_runtime_identity(root: Path = SKILL_DIR) -> RuntimeIdentity:
    root = Path(root).resolve()
    digests = backend_digests(root)
    tree = combine_digests(digests.items())
    revision = deploy_revision(root)
    changed = _changed_paths(root)
    if changed is None:
        state, backend_n, static_n, repo_dirty = "unknown", 0, 0, False
    else:
        backend_n = sum(1 for rel in changed if _is_backend_path(rel))
        static_n = sum(1 for rel in changed if rel.startswith("webapp/static/"))
        repo_dirty = bool(changed)
        state = "working_tree" if backend_n or static_n else "committed"
    methodology = {
        kind: combine_digests((rel, digests[rel]) for rel in _methodology_files(kind, digests))
        for kind in ("scan", "backtest", "backtest_hub")
    }
    return RuntimeIdentity(
        root=root,
        revision=revision,
        backend_tree=tree,
        source_state=state,
        changed_backend=backend_n,
        changed_static=static_n,
        repo_uncommitted=repo_dirty,
        digests=digests,
        methodology=methodology,
    )


_identity_lock = threading.Lock()
_identity: RuntimeIdentity | None = None


def runtime_identity() -> RuntimeIdentity:
    """Identity of the backend source captured once per process."""
    global _identity
    if _identity is None:
        with _identity_lock:
            if _identity is None:
                _identity = build_runtime_identity()
    return _identity


def backend_drift(identity: RuntimeIdentity | None = None) -> dict[str, Any]:
    """Compare the captured backend tree with the files now on disk."""
    current = identity or runtime_identity()
    disk = backend_digests(current.root)
    disk_tree = combine_digests(disk.items())
    names = set(disk) | set(current.digests)
    changed = sorted(rel for rel in names if disk.get(rel) != current.digests.get(rel))
    return {
        "loaded_tree": current.backend_tree,
        "disk_tree": disk_tree,
        "restart_required": bool(changed),
        "changed_files": changed[:50],
        "changed_count": len(changed),
    }


def methodology_id(kind: str, identity: RuntimeIdentity | None = None) -> str:
    current = identity or runtime_identity()
    return current.methodology.get(kind, current.backend_tree)


def effective_mode_config(root: Path | None = None) -> dict[str, str]:
    """Resolve plugin modes from process env, then .env, then getter defaults."""
    import config

    skill = Path(root or SKILL_DIR)
    getters = {
        "CONFLUENCE_GATE_MODE": config.get_confluence_gate_mode,
        "CORRELATION_GUARD_MODE": config.get_correlation_guard_mode,
        "EARLY_STOP_GATE_MODE": config.get_early_stop_gate_mode,
        "ENTRY_TIMING_SHADOW_MODE": config.get_entry_timing_shadow_mode,
        "EVENT_RISK_MODE": config.get_event_risk_mode,
        "EXEC_QUALITY_MODE": config.get_exec_quality_mode,
        "EXIT_MANAGER_MODE": config.get_exit_manager_mode,
        "FORENSIC_FILTER_MODE": config.get_forensic_filter_mode,
        "META_POLICY_MODE": config.get_meta_policy_mode,
        "PTS_52W_CAP_MODE": config.get_pts_52w_cap_mode,
        "QUALITY_GATES_MODE": config.get_quality_gates_mode,
        "RANK_FILTER_V2_MODE": config.get_rank_filter_v2_mode,
        "RANK_SCORE_V2_MODE": config.get_rank_score_v2_mode,
        "REGIME_V2_MODE": config.get_regime_v2_mode,
        "SCAN_SECTOR_GATE_MODE": config.get_scan_sector_gate_mode,
        "SCAN_VCP_GATE_MODE": config.get_scan_vcp_gate_mode,
        "BACKTEST_ENTRY_FILL": config.get_backtest_entry_fill,
    }
    modes: dict[str, str] = {}
    for key in _MODE_KEYS:
        getter = getters.get(key)
        modes[key] = str(getter(skill) or "").strip().lower() if getter is not None else ""
    return modes


def methodology_stamp(
    kind: str,
    *,
    overrides: Mapping[str, object] | None = None,
    labels: Mapping[str, Any] | None = None,
    identity: RuntimeIdentity | None = None,
) -> dict[str, Any]:
    """Describe the code and mode configuration that produced a new snapshot."""
    current = identity or runtime_identity()
    modes = effective_mode_config(current.root)
    applied = {str(k): str(v) for k, v in (overrides or {}).items()}
    modes.update({k: v for k, v in applied.items() if k in modes})
    stamp: dict[str, Any] = {
        "schema": IDENTITY_SCHEMA,
        "kind": kind,
        "methodology_id": methodology_id(kind, current),
        "backend_tree": current.backend_tree,
        "revision": current.revision,
        "source_state": current.source_state,
        "source_identity": current.source_identity,
        "mode_config_id": combine_digests(modes.items()),
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    if applied:
        stamp["override_id"] = combine_digests(applied.items())
        stamp["override_keys"] = sorted(applied)
    if labels:
        stamp["labels"] = {str(k): v for k, v in labels.items() if v is not None}
    return stamp


def describe_methodology(
    snapshot: Mapping[str, Any] | None,
    kind: str,
    identity: RuntimeIdentity | None = None,
) -> dict[str, Any]:
    """Read-only view of a stored snapshot's methodology. Never rewrites it."""
    current_id = methodology_id(kind, identity)
    stamp = snapshot.get(METHODOLOGY_KEY) if isinstance(snapshot, Mapping) else None
    if not isinstance(stamp, Mapping) or not stamp.get("methodology_id"):
        return {"status": "unstamped", "kind": kind, "current_methodology_id": current_id}
    status = "current" if stamp.get("methodology_id") == current_id else "superseded"
    return {**stamp, "status": status, "current_methodology_id": current_id}


def derived_cache_is_current(blob: Mapping[str, Any] | None, identity: RuntimeIdentity | None = None) -> bool:
    """Whether a derived cache blob was produced by the loaded backend tree."""
    if not isinstance(blob, Mapping):
        return False
    current = identity or runtime_identity()
    return str(blob.get("tree") or "") == current.backend_tree
