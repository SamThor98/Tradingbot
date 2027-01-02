"""Nightly research pass: log signals, resolve matured outcomes, anchor. Never trades."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from anchor import anchor
from ledger import Ledger, read_rows, utc_now_iso, verify_file
from nightly_logger import LEDGER_PATH, log_once
from resolve_outcomes import resolve_once

CALLS_PATH = Path(r"C:\TB_data\forward_ledger\discretionary_calls.jsonl")
SKILL_DIR = Path(r"C:\TradingBot\schwab_skill")
RESOLVE_SCRIPT = SKILL_DIR / "scripts" / "resolve_discretionary_calls.py"


def _read_sidecar_rows(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            row = json.loads(line)
            if isinstance(row, dict):
                rows.append(row)
    return rows


def sidecar_extends_previous(path: Path, previous: dict | None) -> dict:
    """Fail closed if the sidecar was rewritten or truncated."""
    rows = _read_sidecar_rows(path)
    if previous is None:
        return {"ok": True, "rows": len(rows)}
    prev_rows = int(previous.get("sidecar_rows") or 0)
    prev_hash = str(previous.get("head_hash") or "")
    if prev_rows < 0 or not prev_hash:
        return {"ok": False, "error": "previous_sidecar_head_invalid"}
    if len(rows) < prev_rows:
        return {"ok": False, "error": "sidecar_truncated", "rows": len(rows), "previous_rows": prev_rows}
    if prev_rows == 0:
        return {"ok": True, "rows": len(rows)}
    anchored = rows[prev_rows - 1] if prev_rows <= len(rows) else {}
    if str(anchored.get("row_hash") or "") != prev_hash:
        return {"ok": False, "error": "sidecar_rewritten", "rows": len(rows), "previous_rows": prev_rows}
    return {"ok": True, "rows": len(rows)}


def resolve_discretionary() -> dict:
    """Resolve sidecar outcomes in a subprocess. Never edits call rows."""
    if not RESOLVE_SCRIPT.is_file():
        return {"ok": False, "error": "discretionary_resolver_missing", "places_order": False}
    proc = subprocess.run(
        [sys.executable, str(RESOLVE_SCRIPT), "--calls", str(CALLS_PATH)],
        cwd=str(SKILL_DIR),
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    if proc.returncode != 0:
        return {
            "ok": False,
            "error": "discretionary_resolver_failed",
            "returncode": proc.returncode,
            "stderr": (proc.stderr or "")[-2000:],
            "places_order": False,
        }
    try:
        payload = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return {"ok": False, "error": "discretionary_resolver_bad_json", "places_order": False}
    if not isinstance(payload, dict):
        return {"ok": False, "error": "discretionary_resolver_bad_json", "places_order": False}
    payload.setdefault("places_order", False)
    return payload


def _previous_sidecar_head(path: Path) -> dict | None:
    existing = read_rows(path)
    for row in reversed(existing):
        if row.get("record_type") == "discretionary_calls_head":
            return row
    return None


def anchor_sidecar_head(path: Path, sidecar: dict) -> dict:
    """Append only the sidecar head hash and row count. Private notes stay out."""
    head = sidecar.get("head") if isinstance(sidecar.get("head"), dict) else {}
    head_hash = str(head.get("head_hash") or "")
    rows = int(head.get("rows") or 0)
    if not head_hash:
        return {"ok": False, "appended": False, "error": "sidecar_head_missing"}
    check = verify_file(path)
    if not check.get("ok"):
        return {"ok": False, "appended": False, "error": check.get("error")}
    previous = _previous_sidecar_head(path)
    intact = sidecar_extends_previous(CALLS_PATH, previous)
    if not intact.get("ok"):
        return {"ok": False, "appended": False, "error": intact.get("error")}
    if previous and previous.get("head_hash") == head_hash and int(previous.get("sidecar_rows") or 0) == rows:
        return {"ok": True, "appended": False, "head_hash": head_hash, "sidecar_rows": rows}
    saved = Ledger(path).append(
        {
            "record_type": "discretionary_calls_head",
            "source": "discretionary_calls",
            "generated_at": utc_now_iso(),
            "head_hash": head_hash,
            "sidecar_rows": rows,
            "places_order": False,
        }
    )
    return {
        "ok": True,
        "appended": True,
        "seq": saved.get("seq"),
        "head_hash": head_hash,
        "sidecar_rows": rows,
    }


def main() -> int:
    logged = log_once(LEDGER_PATH)
    resolved = resolve_once(LEDGER_PATH)
    discretionary = {"ok": False, "error": "discretionary_step_skipped", "places_order": False}
    sidecar_anchor = {"ok": False, "appended": False, "error": "discretionary_step_skipped"}
    try:
        discretionary = resolve_discretionary()
        sidecar_anchor = anchor_sidecar_head(LEDGER_PATH, discretionary if discretionary.get("ok") else {})
    except Exception as exc:
        discretionary = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "places_order": False}
        sidecar_anchor = {"ok": False, "appended": False, "error": "discretionary_step_failed"}
    try:
        from hc18_shadow import run_shadow
        hc18 = run_shadow()
    except Exception as exc:
        hc18 = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "places_order": False}
    try:
        from shadow_leads import run_shadow_leads
        shadow_leads = run_shadow_leads(LEDGER_PATH, dry_run=False)
    except Exception as exc:  # noqa: BLE001
        shadow_leads = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "places_order": False}
    try:
        from shadow_holdqual_pit import check_sec_snapshot_age
        sec_snapshot = check_sec_snapshot_age(dry_run=False)
    except Exception as exc:  # noqa: BLE001
        sec_snapshot = {"ok": False, "error": f"{type(exc).__name__}: {exc}", "places_order": False}
    anchored = anchor(LEDGER_PATH, push=True)
    print(
        json.dumps(
            {
                "logger": logged,
                "resolver": resolved,
                "discretionary": discretionary,
                "sidecar_anchor": sidecar_anchor,
                "hc18_shadow": hc18,
                "shadow_leads": shadow_leads,
                "sec_snapshot": sec_snapshot,
                "anchor": anchored,
            },
            indent=2,
            default=str,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
