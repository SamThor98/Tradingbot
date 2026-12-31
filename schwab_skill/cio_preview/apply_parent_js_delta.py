"""Apply the exact current23 stale-focus JS delta onto the merged joint candidate."""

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
LATEST = (
    "ad4e3f8b4afd8593e4702fbe2995d3f5d832b33d85e96bb6c3ec59ab806dab7a",
    215351,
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
    parent_js = sha(PARENT / "preview.js")
    if parent_js != LATEST:
        raise SystemExit(f"current23 preview.js is not the accepted latest snapshot {parent_js}")
    if sha(PARENT / "preview_app.py") != (
        "c144ea5c9bd6bd5b273e5b31a80100a6372166cde1450a48c58e4c426b71d8cf",
        57831,
    ):
        raise SystemExit("current23 backend changed")
    parent_text = (PARENT / "preview.js").read_text(encoding="utf-8")
    snapshot_text = (ROOT / "pins" / "snapshot_preview.js").read_text(encoding="utf-8")
    if OLD not in snapshot_text or NEW not in parent_text:
        raise SystemExit("expected stale-focus hunk missing")
    if snapshot_text.replace(OLD, NEW, 1) != parent_text:
        raise SystemExit("parent JS delta is not the exact stale-focus hunk")
    merged = (ROOT / "preview.js").read_text(encoding="utf-8")
    if NEW in merged and OLD not in merged:
        print(json.dumps({"ok": True, "already_applied": True}))
        return
    if merged.count(OLD) != 1:
        raise SystemExit(f"merged JS hunk count {merged.count(OLD)}")
    (ROOT / "preview.js").write_text(merged.replace(OLD, NEW, 1), encoding="utf-8")
    after = (ROOT / "preview.js").read_text(encoding="utf-8")
    if NEW not in after or OLD in after:
        raise SystemExit("delta apply failed")
    print(
        json.dumps(
            {
                "ok": True,
                "already_applied": False,
                "preview_js": sha(ROOT / "preview.js"),
                "parent_js": parent_js,
            }
        )
    )


if __name__ == "__main__":
    main()
