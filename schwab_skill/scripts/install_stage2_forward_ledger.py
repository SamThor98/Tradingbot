#!/usr/bin/env python
"""Install the canonical Stage 2 forward ledger mirror. Research only; refuses to rewrite existing history."""

import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

ALLOWED = re.compile(r"^(config_lock\.json|[a-z_]+\.csv)$")


def apply(zip_path: Path, dst: Path, backup_root: Path) -> dict:
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        if "manifest.json" in names:
            manifest = json.loads(z.read("manifest.json"))
        else:
            raise SystemExit("missing manifest.json")
        files = {n: z.read(n) for n in names if n != "manifest.json"}
    expected = manifest.get("sha256", {})
    if set(files) != set(expected):
        raise SystemExit("manifest file list mismatch")
    for n, data in files.items():
        if not ALLOWED.match(n):
            raise SystemExit("unexpected ledger file: " + n)
        if hashlib.sha256(data).hexdigest() != expected[n]:
            raise SystemExit("hash mismatch: " + n)
    for required in ("runs.csv", "config_lock.json"):
        if required not in files:
            raise SystemExit("missing " + required)
    for existing in dst.glob("*") if dst.is_dir() else []:
        if existing.is_file() and ALLOWED.match(existing.name) and existing.name not in files:
            raise SystemExit("incoming ledger is missing existing file: " + existing.name)
    for n, new in files.items():
        p = dst / n
        old = p.read_bytes() if p.exists() else b""
        if n == "positions.csv":
            continue  # daily snapshot may be rewritten by the tracker
        if not new.startswith(old):
            raise SystemExit("refusing to rewrite existing ledger history: " + n)
    rows = list(csv.DictReader(io.StringIO(files["runs.csv"].decode("utf-8-sig"))))
    if not rows:
        raise SystemExit("empty runs.csv")
    changed = [n for n, data in files.items() if not (dst / n).exists() or (dst / n).read_bytes() != data]
    backup = None
    if changed:
        if dst.is_dir():
            backup = backup_root / ("stage2_ledger_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
            shutil.copytree(dst, backup)
        dst.mkdir(parents=True, exist_ok=True)
        # Write runs.csv last: it is the heartbeat's success marker.
        for n in sorted(changed, key=lambda x: (x == "runs.csv", x)):
            fd, tmp = tempfile.mkstemp(prefix="." + n + ".", suffix=".tmp", dir=str(dst))
            try:
                with os.fdopen(fd, "wb") as f:
                    f.write(files[n])
                os.replace(tmp, dst / n)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
    for n, data in files.items():
        if (dst / n).read_bytes() != data:
            raise SystemExit("verification failed: " + n)
    last = rows[-1]
    return {
        "changed": sorted(changed),
        "backup": str(backup) if backup else None,
        "as_of": last.get("as_of"),
        "recorded_on": last.get("recorded_on"),
    }


def main(argv=None) -> int:
    here = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archive", type=Path)
    ap.add_argument("--dest", type=Path, default=here / "data" / "stage2_forward_paper" / "ledger")
    ap.add_argument("--backup-root", type=Path, default=here / "backups")
    args = ap.parse_args(argv)
    print(json.dumps(apply(args.archive, args.dest, args.backup_root), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
