"""CLI for ML4T-06 and HOLD_QUAL_60D_PIT forward shadow leads. Observation only."""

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
from shadow_holdqual_pit import (
    check_sec_snapshot_age,
    load_pit_config,
    run_holdqual_pit,
)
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
    hold_override=None,
    facts_path: Path | None = None,
    ref_path: Path | None = None,
    skip_refresh_wait: bool | None = None,
    refresh_query=None,
) -> dict[str, Any]:
    now_explicit = now is not None
    now = now or datetime.now(timezone.utc)
    snapshot = check_sec_snapshot_age(dry_run=True, now=now)
    ml4t: dict[str, Any]
    hold: dict[str, Any]
    config_hash = None
    try:
        cfg = load_frozen_config(config_path)
        config_hash = cfg["config_sha256"]
        panel_sha256 = str((cfg.get("ml4t60") or {}).get("panel_sha256") or "")
    except ConfigHashError as exc:
        ml4t = {
            "ok": False,
            "status": "HASH_MISMATCH",
            "reason": str(exc),
            "places_order": False,
            "dry_run": dry_run,
            "picks": {},
        }
        panel_sha256 = ""
        cfg = None
    except Exception as exc:  # noqa: BLE001
        ml4t = {"ok": False, "status": "CONFIG_ERROR", "reason": f"{type(exc).__name__}: {exc}", "places_order": False, "picks": {}}
        panel_sha256 = ""
        cfg = None
    else:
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
                "skip_refresh_wait": skip_refresh_wait,
                "refresh_query": refresh_query,
            }
            if panel_path is not None:
                kwargs["panel_path"] = panel_path
            ml4t = run_ml4t60(**kwargs)
        except Exception as exc:  # noqa: BLE001
            ml4t = {"ok": False, "status": "ERROR", "reason": f"{type(exc).__name__}: {exc}", "places_order": False, "picks": {}}
    pit_hash = None
    try:
        pit_hash = load_pit_config().get("config_sha256")
        hold = run_holdqual_pit(
            ledger_path,
            now=now,
            dry_run=dry_run,
            price_dirs=price_dirs,
            workers=workers,
            live_override=hold_override,
            facts_path=facts_path,
            ref_path=ref_path,
            config_hash=pit_hash,
            now_explicit=now_explicit,
            skip_refresh_wait=skip_refresh_wait,
            refresh_query=refresh_query,
            ml4t_refresh_wait=ml4t.get("refresh_wait") if isinstance(ml4t.get("refresh_wait"), dict) else None,
        )
    except Exception as exc:  # noqa: BLE001
        hold = {"ok": False, "status": "ERROR", "reason": f"{type(exc).__name__}: {exc}", "places_order": False, "picks": []}
    return {
        "ok": bool(ml4t.get("ok")) and bool(hold.get("ok")),
        "places_order": False,
        "dry_run": dry_run,
        "config_sha256": config_hash,
        "ml4t60": ml4t,
        "holdqual60": hold,
        "sec_snapshot_age": snapshot,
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
