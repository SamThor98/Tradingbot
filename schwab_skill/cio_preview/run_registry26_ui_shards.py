"""Launch 3 independent Chromium UI shards on unique ephemeral ports."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHARDS = (
    {"worker": "0", "viewports": "390:light,390:dark", "global": "1", "out": "registry26_joint_ui_w0"},
    {"worker": "1", "viewports": "768:light,768:dark", "global": "0", "out": "registry26_joint_ui_w1"},
    {"worker": "2", "viewports": "1440:light,1440:dark", "global": "0", "out": "registry26_joint_ui_w2"},
)


def main() -> None:
    if "--execute" not in sys.argv:
        print(
            json.dumps(
                {
                    "execute": False,
                    "shards": SHARDS,
                    "expected_opens": 156,
                },
                indent=2,
            )
        )
        return
    started = time.time()
    procs = []
    for shard in SHARDS:
        out = ROOT / "out" / shard["out"]
        out.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env["REGISTRY26_WORKER"] = shard["worker"]
        env["REGISTRY26_VIEWPORTS"] = shard["viewports"]
        env["REGISTRY26_GLOBAL"] = shard["global"]
        env["REGISTRY26_OUT"] = shard["out"]
        log = (out / "shard.log").open("w", encoding="utf-8")
        proc = subprocess.Popen(
            ["node", "test_registry26_joint_ui.mjs"],
            cwd=ROOT,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        procs.append((shard, proc, log, time.time()))
    results = []
    failed = False
    for shard, proc, log, shard_started in procs:
        code = proc.wait()
        log.close()
        elapsed = time.time() - shard_started
        out = ROOT / "out" / shard["out"]
        receipt = {
            "worker": shard["worker"],
            "exit_code": code,
            "elapsed_sec": round(elapsed, 3),
            "out": shard["out"],
            "profile": f"chrome_w{shard['worker']}_*",
        }
        (out / "process.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        results.append(receipt)
        if code != 0:
            failed = True
    summary = {
        "elapsed_sec": round(time.time() - started, 3),
        "shards": results,
        "failed": failed,
    }
    (ROOT / "out" / "registry26_joint_ui_shards.json").write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    if failed:
        raise SystemExit("one or more shards failed")


if __name__ == "__main__":
    main()
