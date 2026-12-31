"""Measure cold versus prewarm first driver-summary ASGI request.

Each mode runs in a fresh process. Direct ASGI only. No bind.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
URL = "/api/research-desk/driver-studies?frequency=daily&view=summary"
VOLATILE = frozenset(
    {
        "elapsed_ms",
        "elapsed_sec",
        "audited_at",
        "checked_at",
        "last_check",
        "session_clock_now_et",
    }
)


def drop(payload: object) -> object:
    if isinstance(payload, dict):
        return {
            key: drop(value) for key, value in payload.items() if key not in VOLATILE
        }
    if isinstance(payload, list):
        return [drop(item) for item in payload]
    return payload


def signature(payload: object) -> str:
    raw = json.dumps(drop(payload), sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def run_mode(mode: str) -> dict[str, Any]:
    started = time.perf_counter()
    import test_preview as tp

    import_ms = (time.perf_counter() - started) * 1000
    prewarm_ms = 0.0
    prewarm_status = None
    if mode == "prewarm":
        warm_started = time.perf_counter()
        payload = tp.preview_app.prewarm_preview_driver_summary()
        prewarm_ms = (time.perf_counter() - warm_started) * 1000
        prewarm_status = payload.get("status") if isinstance(payload, dict) else None
    request_started = time.perf_counter()
    status, body = tp.asgi_json("GET", URL)
    request_ms = (time.perf_counter() - request_started) * 1000
    total_ms = (time.perf_counter() - started) * 1000
    data = body.get("data") if isinstance(body, dict) else None
    return {
        "mode": mode,
        "status": status,
        "ok": bool(body.get("ok")) if isinstance(body, dict) else False,
        "import_ms": round(import_ms, 3),
        "prewarm_ms": round(prewarm_ms, 3),
        "first_request_ms": round(request_ms, 3),
        "end_to_end_ms": round(total_ms, 3),
        "bytes": len(json.dumps(body, default=str).encode("utf-8")),
        "signature": signature(body),
        "as_of": data.get("as_of") if isinstance(data, dict) else None,
        "payload_status": data.get("status") if isinstance(data, dict) else None,
        "prewarm_status": prewarm_status,
        "gap_present": isinstance(data, dict) and "driver_gaps" in data,
        "live_ports_called": False,
    }


def spawn(mode: str) -> dict[str, Any]:
    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "measure_prewarm_first_request.py"),
            "--mode",
            mode,
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr or proc.stdout or f"{mode} failed")
    return json.loads(proc.stdout)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("cold", "prewarm"))
    args = parser.parse_args()
    if args.mode:
        print(json.dumps(run_mode(args.mode)))
        return
    OUT.mkdir(exist_ok=True)
    cold = spawn("cold")
    prewarm = spawn("prewarm")
    receipt = {
        "url": URL,
        "transport": "direct_asgi",
        "live_ports_called": False,
        "cold": cold,
        "prewarm": prewarm,
        "signatures_equal": cold["signature"] == prewarm["signature"],
        "as_of_equal": cold["as_of"] == prewarm["as_of"],
        "startup_added_ms": prewarm["prewarm_ms"],
        "first_request_delta_ms": round(
            cold["first_request_ms"] - prewarm["first_request_ms"], 3
        ),
        "end_to_end_delta_ms": round(
            cold["end_to_end_ms"] - prewarm["end_to_end_ms"], 3
        ),
        "claim": "computation_moved_before_first_request",
    }
    (OUT / "prewarm_compare.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
