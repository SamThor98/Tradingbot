#!/usr/bin/env python3
"""Copy webapp.db and encrypted token files into artifacts/ops_automation/backups."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR))

from core.ops_automation import backup_local_state  # noqa: E402


def main() -> int:
    result = backup_local_state(SKILL_DIR)
    print(json.dumps(result, indent=2))
    return 0 if result.get("copied") else 1


if __name__ == "__main__":
    raise SystemExit(main())
