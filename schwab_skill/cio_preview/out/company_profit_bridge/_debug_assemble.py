from __future__ import annotations

from company_profit_bridge import (
    SOURCE_PINS,
    _original_index,
    _quarter_ok,
    _receipt_group,
    _source_ok,
    load_pinned_source,
)

for ticker in ("AAPL", "NVDA"):
    data = load_pinned_source(ticker)
    print(ticker, "loaded", data is not None, "source_ok", data is not None and _source_ok(data, ticker))
    if data is None:
        continue
    pin = SOURCE_PINS[ticker]
    originals = _original_index(data["quarters"])
    print(" originals", len(originals))
    for row in data["quarters"][:2]:
        q = _quarter_ok(row, revenue_concept=str(pin["revenue_concept"]), oi_concept=str(pin["operating_income_concept"]))
        print(" quarter", row["fiscal_year"], row["fiscal_period"], q is not None)
        if q is None:
            rev = row["revenue"]
            oi = row["operating_income"]
            print("  rev", rev.get("status"), rev.get("raw"), rev.get("concept"), (rev.get("provenance") or {}).get("tag"), rev.get("derived"))
            print("  oi", oi.get("status"), oi.get("raw"), oi.get("concept"), (oi.get("provenance") or {}).get("tag"), oi.get("derived"))
            continue
        print("  rev_receipt", _receipt_group(q["revenue_metric"], originals) is not None)
        print("  oi_receipt", _receipt_group(q["operating_income_metric"], originals) is not None)
        if _receipt_group(q["revenue_metric"], originals) is None:
            metric = q["revenue_metric"]
            prov = metric.get("provenance") or {}
            print("   rev fail", metric.get("derived"), prov.get("original"), prov.get("accn"), prov.get("unit"), metric.get("unit"), metric.get("derivation"), prov.get("rounding_residual_raw"), prov.get("alternate_raw"))
            print("   components", prov.get("component_accessions"))
