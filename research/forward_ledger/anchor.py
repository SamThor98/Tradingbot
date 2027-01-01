"""Commit the forward ledger and its head hash to the anchor branch and push. Never force-pushes."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from ledger import GENESIS, read_rows, utc_now_iso, verify_file

LEDGER_PATH = Path(r"C:\TB_data\forward_ledger\ledger.jsonl")
ANCHOR_WT = Path(r"C:\TB_data\branches\forward_ledger_anchor")
ANCHOR_BRANCH = "research/forward-ledger-anchor"
REPO = Path(r"D:\TradingBot\schwab_skill")


def git(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        text=True,
        capture_output=True,
        check=False,
    )


def ensure_anchor_worktree() -> None:
    if ANCHOR_WT.exists() and (ANCHOR_WT / ".git").exists():
        return
    ANCHOR_WT.parent.mkdir(parents=True, exist_ok=True)
    existing = git(["branch", "--list", ANCHOR_BRANCH], REPO)
    if ANCHOR_BRANCH in existing.stdout:
        proc = git(["worktree", "add", str(ANCHOR_WT), ANCHOR_BRANCH], REPO)
    else:
        proc = git(["worktree", "add", "--orphan", "-b", ANCHOR_BRANCH, str(ANCHOR_WT)], REPO)
        if proc.returncode != 0:
            # Older git may not support --orphan worktree. Create orphan branch separately.
            proc = git(["worktree", "add", "--detach", str(ANCHOR_WT), "HEAD"], REPO)
            if proc.returncode == 0:
                orphan = git(["checkout", "--orphan", ANCHOR_BRANCH], ANCHOR_WT)
                if orphan.returncode != 0:
                    raise RuntimeError(orphan.stderr or orphan.stdout)
                git(["rm", "-rf", "."], ANCHOR_WT)
    if proc.returncode != 0 and not ANCHOR_WT.exists():
        raise RuntimeError(proc.stderr or proc.stdout)


def anchor(ledger_path: Path = LEDGER_PATH, push: bool = True) -> dict:
    check = verify_file(ledger_path)
    if not check.get("ok"):
        raise RuntimeError(f"ledger failed verification: {check}")
    rows = read_rows(ledger_path)
    head = rows[-1]["row_hash"] if rows else GENESIS
    ensure_anchor_worktree()
    branch = git(["branch", "--show-current"], ANCHOR_WT).stdout.strip()
    if branch != ANCHOR_BRANCH:
        raise RuntimeError(f"anchor worktree is on {branch}, expected {ANCHOR_BRANCH}")

    dest_dir = ANCHOR_WT / "forward_ledger"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_ledger = dest_dir / "ledger.jsonl"
    if ledger_path.exists():
        shutil.copyfile(ledger_path, dest_ledger)
    else:
        dest_ledger.write_text("", encoding="utf-8")
    head_doc = {
        "schema": "forward_ledger_anchor_v1",
        "head_hash": head,
        "rows": len(rows),
        "anchored_at_utc": utc_now_iso(),
        "ledger_sha256_note": "head_hash is the row_hash of the last ledger row",
        "places_order": False,
    }
    (dest_dir / "HEAD.json").write_text(json.dumps(head_doc, indent=2) + "\n", encoding="utf-8")

    git(["add", "--", "forward_ledger/ledger.jsonl", "forward_ledger/HEAD.json"], ANCHOR_WT)
    status = git(["status", "--porcelain", "--", "forward_ledger"], ANCHOR_WT)
    committed = False
    commit = None
    if status.stdout.strip():
        msg = f"anchor forward ledger rows={len(rows)} head={head}"
        proc = git(["commit", "-m", msg, "--", "forward_ledger/ledger.jsonl", "forward_ledger/HEAD.json"], ANCHOR_WT)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr or proc.stdout)
        committed = True
    commit = git(["rev-parse", "HEAD"], ANCHOR_WT).stdout.strip()

    pushed = False
    push_out = ""
    if push:
        proc = git(["push", "-u", "origin", f"HEAD:refs/heads/{ANCHOR_BRANCH}"], ANCHOR_WT)
        push_out = (proc.stdout + proc.stderr).strip()
        if proc.returncode != 0:
            raise RuntimeError(f"push failed (no force): {push_out}")
        pushed = True
    return {
        "ok": True,
        "rows": len(rows),
        "head_hash": head,
        "committed": committed,
        "commit": commit,
        "pushed": pushed,
        "branch": ANCHOR_BRANCH,
        "push_out": push_out[-1000:],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Anchor the forward ledger on its git branch.")
    parser.add_argument("--ledger", default=str(LEDGER_PATH))
    parser.add_argument("--no-push", action="store_true")
    args = parser.parse_args()
    result = anchor(Path(args.ledger), push=not args.no_push)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
