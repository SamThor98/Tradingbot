from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASGI = ROOT / "out" / "acceptance_asgi"
PINS = {
    "AAPL": (171400, "e2d13ec144d92662f1337894b4e211d3d813a4a59b18ad139164a9f75452ec7f", 60),
    "NVDA": (172887, "4674f96a767daf0da092a6a2be3f09df4962cbeec3f7f1ff9c2de3ff1ddfe21e", 71),
    "CVX": (113583, "38dfc550e9c6d221d0a58e88cb6271ab46a2cf64d07c13c439c07f9eb179e275", 45),
}


def main() -> None:
    for ticker, (nbytes, sha, receipts) in PINS.items():
        path = ASGI / f"company-operating-history__ticker={ticker}&as_of=2026-12-29.json"
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        payload = json.loads(raw.decode("utf-8"))
        data = payload["data"]
        print("===", ticker, "===")
        print("bytes", len(raw), "match", len(raw) == nbytes, digest == sha)
        print("envelope", sorted(payload.keys()))
        print("data_keys", sorted(data.keys()))
        print("schema", data.get("schema_id"), "status", data.get("status"), "as_of", data.get("as_of"))
        print("identity", json.dumps(data.get("identity"), sort_keys=True)[:800])
        print("receipts_len", len(data.get("receipts") or []), "expected", receipts)
        if data.get("receipts"):
            print("receipt0_keys", sorted(data["receipts"][0].keys()))
            print("receipt0", json.dumps(data["receipts"][0], sort_keys=True)[:1200])
        q0 = data["quarters"][0]
        print("q0_keys", sorted(q0.keys()))
        print("q0", json.dumps({k: q0[k] for k in q0 if k not in {"revenue", "operating_income"}}, sort_keys=True)[:1500])
        print("q0_revenue", json.dumps(q0.get("revenue"), sort_keys=True)[:2000])
        print("q0_oi", json.dumps(q0.get("operating_income"), sort_keys=True)[:2000])
        print("quarters:")
        for row in data["quarters"]:
            rev = row.get("revenue") or {}
            oi = row.get("operating_income") or {}
            print(
                row.get("fiscal_year"),
                row.get("fiscal_period"),
                row.get("start"),
                row.get("end"),
                "days",
                row.get("days") or row.get("duration_days"),
                "rev",
                rev.get("status"),
                rev.get("raw"),
                rev.get("concept"),
                rev.get("derived"),
                rev.get("reason"),
                "oi",
                oi.get("status"),
                oi.get("raw"),
                oi.get("concept"),
                oi.get("derived"),
                oi.get("reason"),
            )
        if ticker == "CVX":
            print("cvx_q0_full", json.dumps(q0, sort_keys=True)[:4000])


if __name__ == "__main__":
    main()
