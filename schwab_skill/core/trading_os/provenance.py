"""Record the code version and data window for every OS run."""

from __future__ import annotations

import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.trading_os.paths import SKILL_DIR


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
        "data_start": data_start,
        "data_end": data_end,
        "source": source,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    if extra:
        payload.update(extra)
    return payload
