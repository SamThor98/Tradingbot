"""CLI for ML4T-06 and HOLD_QUAL_60D forward shadow leads. Observation only."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from shadow_common import CONFIG_PATH, REAL_LEDGER, ConfigHashError, load_frozen_config
from shadow_holdqual import run_holdqual60
from shadow_ml4t60 import run_ml4t60


def run_shadow_leads(
    ledger_path: Path = REAL_LEDGER,
    now: datetime | None = None,
    dry_run: bool = False,
    config_path: Path = CONFIG_PATH,
    price_dirs: list[Path] | None = None,
    panel_path: Path | None = None,
    workers: int | None = None,
    live_override=None,
) -> dict[str, Any]:
    now_explicit = now is not None
    now = now or datetime.now(timezone.utc)
    try:
        cfg = load_frozen_config(config_path)
        config_hash = cfg["config_sha256"]
        panel_sha256 = str((cfg.get("ml4t60") or {}).get("panel_sha256") or "")
    except ConfigHashError as exc:
        blocked = {
            "ok": False,
            "status": "HASH_MISMATCH",
            "reason": str(exc),
            "places_order": False,
            "dry_run": dry_run,
            "picks": {},
        }
        return {
            "ok": False,
            "places_order": False,
            "dry_run": dry_run,
            "ml4t60": blocked,
            "holdqual60": {**blocked, "lead": "HOLD_QUAL_60D", "picks": []},
        }
    except Exception as exc:  # noqa: BLE001
        err = {"ok": False, "status": "CONFIG_ERROR", "reason": f"{type(exc).__name__}: {exc}", "places_order": False}
        return {"ok": False, "places_order": False, "dry_run": dry_run, "ml4t60": err, "holdqual60": err}

    ml4t: dict[str, Any]
    hold: dict[str, Any]
    try:
        kwargs: dict[str, Any] = {
            "ledger_path": ledger_path,
            "now": now,
            "dry_run": dry_run,
            "price_dirs": price_dirs,
            "workers": workers,
            "live_override": live_override,
            "config_hash": config_hash,
            "expected_panel_sha256": panel_sha256 or None,
            "now_explicit": now_explicit,
        }
        if panel_path is not None:
            kwargs["panel_path"] = panel_path
        ml4t = run_ml4t60(**kwargs)
    except Exception as exc:  # noqa: BLE001
        ml4t = {"ok": False, "status": "ERROR", "reason": f"{type(exc).__name__}: {exc}", "places_order": False, "picks": {}}
    try:
        hold = run_holdqual60(ledger_path, now=now, dry_run=dry_run, config_hash=config_hash)
    except Exception as exc:  # noqa: BLE001
        hold = {"ok": False, "status": "ERROR", "reason": f"{type(exc).__name__}: {exc}", "places_order": False, "picks": []}
    return {
        "ok": bool(ml4t.get("ok")) and bool(hold.get("ok")),
        "places_order": False,
        "dry_run": dry_run,
        "config_sha256": config_hash,
        "ml4t60": ml4t,
        "holdqual60": hold,
        "ledger": str(ledger_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Forward shadow leads. Never places orders.")
    parser.add_argument("--dry-run", action="store_true", help="Produce picks or DATA_BLOCKED reasons without writing.")
    parser.add_argument("--ledger", default=str(REAL_LEDGER))
    parser.add_argument("--config", default=str(CONFIG_PATH))
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument("--out", default="", help="Optional JSON output path.")
    args = parser.parse_args()
    if args.dry_run and Path(args.ledger).resolve() == REAL_LEDGER.resolve():
        ledger_path = Path(args.ledger)
    else:
        ledger_path = Path(args.ledger)
    before = None
    if args.dry_run and ledger_path.exists():
        before = ledger_path.read_bytes()
    result = run_shadow_leads(
        ledger_path=ledger_path,
        dry_run=args.dry_run,
        config_path=Path(args.config),
        workers=args.workers,
    )
    if args.dry_run and ledger_path.exists() and before is not None and ledger_path.read_bytes() != before:
        result["ok"] = False
        result["dry_run_wrote_ledger"] = True
    text = json.dumps(result, indent=2, default=str)
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    return 0 if result.get("ok") or args.dry_run else 1


if __name__ == "__main__":
    raise SystemExit(main())
