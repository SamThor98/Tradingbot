"""Build the sibling leadership snapshot from pinned compact closes."""

from __future__ import annotations

import json
from pathlib import Path

from screener_leadership import build_leadership_snapshot

OUT = Path(__file__).resolve().parent / "out" / "screener_leadership"


def main() -> None:
    result = build_leadership_snapshot()
    print(json.dumps({key: result[key] for key in result if key != "samples"}, indent=2, default=str))
    if not result.get("ok"):
        raise SystemExit(result.get("reason") or "build_failed")
    (OUT / "build_result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
