from __future__ import annotations

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASGI = ROOT / "out" / "acceptance_asgi"


def days(start: str, end: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days + 1


def main() -> None:
    for ticker in ("AAPL", "NVDA"):
        data = json.loads(
            (ASGI / f"company-operating-history__ticker={ticker}&as_of=2026-12-29.json").read_text(
                encoding="utf-8"
            )
        )["data"]
        print("===", ticker, "provenance", json.dumps(data.get("provenance"), sort_keys=True)[:1500])
        print("source_profile", data.get("source_profile"))
        print("warnings", data.get("warnings"))
        q = data["quarters"][1]
        print("orig_q_rev", json.dumps(q["revenue"], sort_keys=True)[:1800])
        print("orig_q_oi", json.dumps(q["operating_income"], sort_keys=True)[:1800])
        print("days:")
        for row in data["quarters"]:
            print(row["fiscal_year"], row["fiscal_period"], row["start"], row["end"], days(row["start"], row["end"]))
        tags = {}
        for rec in data["receipts"]:
            tags[rec.get("tag")] = tags.get(rec.get("tag"), 0) + 1
        print("receipt_tags", tags)
        print("receipt_sample_orig", json.dumps(data["receipts"][4], sort_keys=True)[:800])
    cvx = json.loads(
        (ASGI / "company-operating-history__ticker=CVX&as_of=2026-12-29.json").read_text(encoding="utf-8")
    )["data"]
    print("=== CVX provenance", json.dumps(cvx.get("provenance"), sort_keys=True)[:1500])
    reasons = []
    for row in cvx["quarters"]:
        reasons.append(
            (
                row["fiscal_year"],
                row["fiscal_period"],
                row["revenue"]["reason"],
                row["operating_income"]["reason"],
                row["net_income"].get("raw"),
            )
        )
    print("cvx_reasons", reasons)
    tags = {}
    for rec in cvx["receipts"]:
        tags[rec.get("tag")] = tags.get(rec.get("tag"), 0) + 1
    print("cvx_receipt_tags", tags)


if __name__ == "__main__":
    main()
