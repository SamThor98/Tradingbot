"""Record the code version and data window for every OS run."""

from __future__ import annotations

import logging
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.trading_os.paths import SKILL_DIR

LOG = logging.getLogger(__name__)


def code_version(skill_dir: Path | None = None) -> str:
    root = skill_dir or SKILL_DIR
    for cwd in (root, root.parent):
        try:
            out = subprocess.check_output(
                ["git", "rev-parse", "--short=12", "HEAD"],
                cwd=str(cwd),
                stderr=subprocess.DEVNULL,
                timeout=3,
            )
            sha = out.decode("ascii").strip()
            if sha:
                return sha
        except Exception:
            continue
    return "unknown"


def code_identity(skill_dir: Path | None = None) -> dict[str, str | None]:
    """Content hash of the backend source that produced a run.

    A ``skill_dir`` that only stores run output has no source of its own, so
    the identity of the loaded backend is recorded.
    """
    try:
        from webapp import runtime_identity as identity_mod

        root = Path(skill_dir).resolve() if skill_dir is not None else identity_mod.SKILL_DIR
        if root != identity_mod.SKILL_DIR and (root / "core").is_dir():
            identity = identity_mod.build_runtime_identity(root)
        else:
            identity = identity_mod.runtime_identity()
    except Exception as exc:
        LOG.warning("Code content identity unavailable: %s", exc)
        return {"code_content_hash": None, "source_state": "unknown", "source_identity": None}
    return {
        "code_content_hash": identity.backend_tree,
        "source_state": identity.source_state,
        "source_identity": identity.source_identity,
    }


def build_provenance(
    *,
    data_start: str | None,
    data_end: str | None,
    source: str,
    skill_dir: Path | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload = {
        "code_version": code_version(skill_dir),
        **code_identity(skill_dir),
        "data_start": data_start,
        "data_end": data_end,
        "source": source,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    if extra:
        payload.update(extra)
    return payload
