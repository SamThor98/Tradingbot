"""Extract recent SEC companyfacts for HOLD_QUAL_60D_PIT live ranking.

Portable copy for the scheduled forward-ledger checkout. Writes only under
C:\\TB_data\\forward_ledger\\holdqual_pit\\. Does not overwrite original
research XBRL files and does not compute strategy returns.
"""

from __future__ import annotations

import json
import os
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

ZIP_PATH = Path(r"C:\TB_data\xbrl_full\companyfacts.zip")
ACC_PATH = Path(r"C:\TB_data\xbrl_full\accession_acceptance_index_full.parquet")
MAP_PATH = Path(r"C:\TB_data\xbrl_full\ticker_cik_map_full.parquet")
OUT_DIR = Path(r"C:\TB_data\forward_ledger\holdqual_pit")
OUT_PATH = OUT_DIR / "sec_facts_recent.parquet"
META_PATH = OUT_DIR / "sec_facts_recent_meta.json"
FILED_MIN = "2021-01-01"

CONCEPT_TAGS = {
    "gp": ["GrossProfit"],
    "assets": ["Assets"],
    "ni": ["NetIncomeLoss"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities"],
    "op_inc": [
        "OperatingIncomeLoss",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    ],
    "capex": [
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "PaymentsToAcquireProductiveAssets",
        "CapitalExpendituresIncurredButNotYetPaid",
    ],
    "shares": [
        "CommonStockSharesOutstanding",
        "EntityCommonStockSharesOutstanding",
        "WeightedAverageNumberOfDilutedSharesOutstanding",
        "WeightedAverageNumberOfSharesOutstandingBasic",
    ],
}
TAG_TO_CONCEPT: dict[str, tuple[str, int]] = {}
for _concept, _tags in CONCEPT_TAGS.items():
    for _prio, _tag in enumerate(_tags):
        TAG_TO_CONCEPT[_tag] = (_concept, _prio)

ALLOWED_FORMS = {"10-K", "10-Q", "10-K/A", "10-Q/A", "20-F", "40-F"}
UNIT_FOR = {
    "shares": "shares",
}


def _mtime_utc(path: Path) -> str | None:
    if not path.exists():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _atomic_write_parquet(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    frame.to_parquet(tmp, index=False)
    os.replace(tmp, path)


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def process_chunk(args: tuple[list[str], str]) -> list[tuple]:
    names, zip_path = args
    rows: list[tuple] = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        for name in names:
            try:
                data = json.loads(zf.read(name))
            except (json.JSONDecodeError, KeyError, OSError, UnicodeDecodeError, zipfile.BadZipFile):
                continue
            cik = str(data.get("cik", "")).zfill(10)
            facts = data.get("facts", {})
            for ns in ("us-gaap", "dei", "ifrs-full"):
                ns_dict = facts.get(ns)
                if not ns_dict:
                    continue
                for tag, tinfo in ns_dict.items():
                    mapped = TAG_TO_CONCEPT.get(tag)
                    if mapped is None:
                        continue
                    concept, prio = mapped
                    units = tinfo.get("units", {})
                    unit_key = UNIT_FOR.get(concept, "USD")
                    items = units.get(unit_key)
                    if not items:
                        continue
                    for it in items:
                        form = it.get("form")
                        if form not in ALLOWED_FORMS:
                            continue
                        filed = it.get("filed")
                        end = it.get("end")
                        val = it.get("val")
                        accn = it.get("accn")
                        if not filed or not end or val is None or not accn:
                            continue
                        if filed < FILED_MIN:
                            continue
                        start = it.get("start") or ""
                        rows.append((cik, concept, prio, tag, start, end, float(val), accn, form, filed))
    return rows


def extract_recent_facts(
    zip_path: Path = ZIP_PATH,
    acc_path: Path = ACC_PATH,
    map_path: Path = MAP_PATH,
    out_path: Path = OUT_PATH,
    meta_path: Path = META_PATH,
    workers: int | None = None,
) -> dict[str, Any]:
    t0 = time.time()
    if not zip_path.exists():
        raise FileNotFoundError(f"companyfacts zip missing: {zip_path}")
    if not acc_path.exists():
        raise FileNotFoundError(f"acceptance index missing: {acc_path}")
    if not map_path.exists():
        raise FileNotFoundError(f"ticker cik map missing: {map_path}")
    ciks = set(pd.read_parquet(map_path, columns=["cik"])["cik"].dropna().astype(str).str.zfill(10))
    with zipfile.ZipFile(zip_path, "r") as zf:
        all_names = [
            n
            for n in zf.namelist()
            if n.endswith(".json") and n.replace("CIK", "").replace(".json", "").zfill(10) in ciks
        ]
    n_workers = workers if workers is not None else min(12, os.cpu_count() or 8)
    n_workers = max(1, n_workers)
    chunks = [all_names[i::n_workers] for i in range(n_workers)]
    jobs = [(chunk, str(zip_path)) for chunk in chunks]
    all_rows: list[tuple] = []
    if n_workers <= 1:
        for job in jobs:
            all_rows.extend(process_chunk(job))
    else:
        with ProcessPoolExecutor(max_workers=n_workers) as pool:
            for res in pool.map(process_chunk, jobs):
                all_rows.extend(res)
    frame = pd.DataFrame(
        all_rows,
        columns=["cik", "concept", "prio", "tag", "start", "end", "val", "accn", "form", "filed"],
    )
    con = duckdb.connect()
    con.register("raw_df", frame)
    out_df = con.execute(
        f"""
        SELECT
            r.cik, r.concept, r.prio, r.tag, r.start, r."end", r.val, r.accn, r.form, r.filed,
            COALESCE(CAST(a.acceptance_datetime AS TIMESTAMP), CAST(r.filed AS TIMESTAMP) + INTERVAL 1 DAY) AS available_at,
            CASE WHEN a.acceptance_datetime IS NOT NULL THEN 1 ELSE 0 END AS has_exact_acceptance
        FROM raw_df r
        LEFT JOIN read_parquet('{acc_path.as_posix()}') a
          ON r.accn = a.accession
        """
    ).df()
    _atomic_write_parquet(out_df, out_path)
    filed_max = str(pd.to_datetime(out_df["filed"]).max().date()) if len(out_df) else None
    avail_max = str(pd.to_datetime(out_df["available_at"]).max()) if len(out_df) else None
    meta = {
        "path": str(out_path),
        "rows": len(out_df),
        "filed_min_filter": FILED_MIN,
        "filed_max": filed_max,
        "available_at_max": avail_max,
        "source_zip": str(zip_path),
        "source_zip_mtime": zip_path.stat().st_mtime,
        "source_zip_mtime_utc": _mtime_utc(zip_path),
        "source_acceptance_index": str(acc_path),
        "source_acceptance_mtime": acc_path.stat().st_mtime,
        "source_acceptance_mtime_utc": _mtime_utc(acc_path),
        "exact_acceptance_frac": float(out_df["has_exact_acceptance"].mean()) if len(out_df) else None,
        "concepts": sorted(CONCEPT_TAGS),
        "places_order": False,
        "elapsed_s": round(time.time() - t0, 1),
    }
    _atomic_write_text(meta_path, json.dumps(meta, indent=2) + "\n")
    return meta


def main() -> int:
    meta = extract_recent_facts()
    print(f"Saved {meta.get('rows')} rows to {meta.get('path')}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
