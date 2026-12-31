from __future__ import annotations

import json
from pathlib import Path

p = Path(r"D:/TradingBot_cio_operator_brief_mobile_final_20261230/out/combined_asgi/source-coverage.json")
d = json.loads(p.read_text(encoding="utf-8"))["data"]
print("as_of", d["as_of"], "checked_at", d["checked_at"], "status", d["status"], "counts", d["counts"])
for s in d["sources"]:
    cov = s.get("coverage") or {}
    extra = ""
    if s["id"] == "eodhd_compact":
        extra = f" missing={cov.get('export_missing')} stale_active={cov.get('stale_active')}"
    if s["id"] == "driver_allowlist":
        extra = f" present={cov.get('present')} requested={cov.get('requested')} missing={cov.get('missing')}"
    if s["id"] == "compact_benchmarks":
        extra = f" present={cov.get('present')} missing={cov.get('missing')}"
    print(
        f"{s['id']:28} {s['status']:10} last_bar={s.get('last_bar')} reason={s.get('reason')}{extra}"
    )
