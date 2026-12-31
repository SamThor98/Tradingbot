"""Verify the staged JS still contains the exact final-parent stale-focus delta."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_registry23_nav_combined_20261230")
SNAPSHOT = (
    "1f143ce72fbeb03116cb9dcb73c227b0c6b2cbd07ce4a4334aede57c4ee9aadc",
    215225,
)
PARENT_JS = (
    "ad4e3f8b4afd8593e4702fbe2995d3f5d832b33d85e96bb6c3ec59ab806dab7a",
    215351,
)
PARENT_APP = (
    "c144ea5c9bd6bd5b273e5b31a80100a6372166cde1450a48c58e4c426b71d8cf",
    57831,
)
PARENT_REPORT = (
    "2300e80216120c2a75c68e051f6dab21d1d9138c84403965f47af8e8b2474ccf",
    5502,
)
PARENT_MANIFEST = (
    "f1bee17abc72f110699797d63886e53d3fbdc4518e1cab3383037b1399a3dbd6",
    13245,
)
OLD = """    const focused = document.activeElement;
    const loadFocused = Boolean(focused?.hasAttribute?.("data-operator-company-load"));
    const allowedFocus =
      !focused ||
      focused === document.body ||
      focused === target ||
      focused === panel ||
      loadFocused ||
      Boolean(focused.getAttribute?.("data-research-tab-btn")) ||
      focused.id === "cioRegistryReturn";
"""
NEW = """    const focused = document.activeElement;
    const loadFocused = Boolean(focused?.hasAttribute?.("data-operator-company-load"));
    const focusedTab = focused?.getAttribute?.("data-research-tab-btn") || "";
    if (focusedTab && focusedTab !== tab) {
      finish();
      return;
    }
    const allowedFocus =
      !focused ||
      focused === document.body ||
      focused === target ||
      focused === panel ||
      loadFocused ||
      focusedTab === tab ||
      focused.id === "cioRegistryReturn";
"""


def sha(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


def main() -> None:
    if sha(ROOT / "pins" / "snapshot_preview.js") != SNAPSHOT:
        raise SystemExit("preserved snapshot missing")
    if sha(PARENT / "preview.js") != PARENT_JS:
        raise SystemExit("final parent JS pin")
    if sha(PARENT / "preview_app.py") != PARENT_APP:
        raise SystemExit("final parent backend pin")
    if sha(PARENT / "REGISTRY23_NAV_COMBINED.md") != PARENT_REPORT:
        raise SystemExit("final parent report pin")
    if sha(PARENT / "REGISTRY23_NAV_COMBINED_MANIFEST.json") != PARENT_MANIFEST:
        raise SystemExit("final parent manifest pin")
    snapshot = (ROOT / "pins" / "snapshot_preview.js").read_text(encoding="utf-8")
    parent = (PARENT / "preview.js").read_text(encoding="utf-8")
    candidate = (ROOT / "preview.js").read_text(encoding="utf-8")
    if snapshot.replace(OLD, NEW, 1) != parent:
        raise SystemExit("parent JS delta is not the exact stale-focus hunk")
    if NEW not in candidate or OLD in candidate:
        raise SystemExit("candidate JS missing exact stale-focus hunk")
    if candidate.count(NEW) != 1:
        raise SystemExit("candidate stale-focus hunk count")
    print(json.dumps({"ok": True, "three_way_stale_focus": True, "parent_js": PARENT_JS}))


if __name__ == "__main__":
    main()
