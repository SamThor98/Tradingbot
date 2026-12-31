from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sha(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


def main() -> None:
    rh, rb = sha(ROOT / "RELEASE_REPORT.md")
    mh, mb = sha(ROOT / "SOURCE_MANIFEST.json")
    (ROOT / "RELEASE_REPORT.md.sha256").write_text(
        f"{rh}  RELEASE_REPORT.md\n", encoding="utf-8"
    )
    (ROOT / "SOURCE_MANIFEST.json.sha256").write_text(
        f"{mh}  SOURCE_MANIFEST.json\n", encoding="utf-8"
    )
    print("report", rh, rb)
    print("manifest", mh, mb)


if __name__ == "__main__":
    main()
