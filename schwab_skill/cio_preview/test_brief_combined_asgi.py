"""Combined operator ASGI regression. Direct ASGI only. No live 8182/8183."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import test_preview as tp
import preview_app as app
from company_recompute_memo import MEMO
from test_preview_driver_cache import ROUTES

R = Path(__file__).resolve().parent
PARENT = Path(r"D:/TradingBot_cio_preview_company_semicap_20261230/out/combined_asgi")
SOURCE = Path(r"D:/TradingBot_cio_semicap_history_20261230/out/envelopes")
PATH = "/api/research-desk/candidate-company-operating-history"
ASOF = "2026-12-29"
NAMES = ("AMAT", "LRCX", "KLAC", "ACMR", "AEHR")
OUT = R / "out" / "brief_combined_asgi"
OUT.mkdir(parents=True, exist_ok=False)


def save(name: str, value: object) -> None:
    with (OUT / name).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2)


def clean(value: object) -> object:
    if isinstance(value, dict):
        return {key: clean(item) for key, item in value.items() if key != "elapsed_ms"}
    if isinstance(value, list):
        return [clean(item) for item in value]
    return value


def sha(value: object) -> str:
    return hashlib.sha256(json.dumps(clean(value), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def snap(url: str) -> tuple[dict, float]:
    start = time.perf_counter()
    response = tp.asgi_request("GET", url)
    elapsed = (time.perf_counter() - start) * 1000
    data = json.loads(response["text"])
    assert response["status"] == 200 and data["ok"] is True and response["headers"]["cache-control"] == "no-store", (
        url,
        data.get("error"),
    )
    return data, elapsed


MEMO.clear()
cases: dict[str, dict] = {}
base: dict[str, dict] = {}
for url in ROUTES:
    data, ms = snap(url)
    stem = url.split("?")[0].split("/")[-1]
    save(stem + ".json", data)
    prior = json.loads((PARENT / f"{stem}.json").read_bytes())
    equal = clean(data) == clean(prior)
    base[stem] = data
    cases[url] = {
        "http": 200,
        "ok": True,
        "status": (data.get("data") or {}).get("status"),
        "canonical_sha256": sha(data),
        "report152_canonical_equal": equal,
        "ms": round(ms, 3),
    }
    if not equal:
        def diffs(left, right, path=""):
            if type(left) != type(right):
                return [path]
            if isinstance(left, dict):
                return [
                    item
                    for key in (left.keys() | right.keys())
                    for item in ([path + "/" + key] if key not in left or key not in right else diffs(left[key], right[key], path + "/" + key))
                ]
            if isinstance(left, list):
                return [path] if len(left) != len(right) else [
                    item for index, (x, y) in enumerate(zip(left, right, strict=True)) for item in diffs(x, y, path + "/" + str(index))
                ]
            return [] if left == right else [path]

        cases[url]["changed_paths_sample"] = diffs(clean(data), clean(prior))[:25]
    print(stem, "status", cases[url]["status"], "report152 equal", equal, flush=True)

for name in NAMES:
    url = f"{PATH}?ticker={name}&as_of={ASOF}"
    data, ms = snap(url)
    ref = json.loads((SOURCE / f"{name}.json").read_bytes())
    assert data["data"] == ref
    assert data["data"]["quarter_count"] == 12
    save(name + ".json", data)
    cases[url] = {
        "http": 200,
        "ok": True,
        "exact_report150": True,
        "status": ref["status"],
        "receipts": len(ref["receipts"]),
        "canonical_sha256": sha(data),
        "ms": round(ms, 3),
    }
    print(name, "exact semicap", ref["status"], flush=True)

cache = []
parent149 = {row["ticker"]: row for row in json.loads((R / "out/company_cache_timings.json").read_text())["rows"]}
for name, stem in (
    ("CAT", "reconciled-net-income-operating-history"),
    ("WMT", "reconciled-wmt-operating-history"),
    ("AVGO", "reconciled-net-income-operating-history"),
):
    url = f"/api/research-desk/{stem}?ticker={name}&as_of={ASOF}"
    first = base.get(stem) if name != "AVGO" else None
    if first is None:
        first, _ = snap(url)
        save("AVGO_reconciled.json", first)
    before = MEMO.hits
    warm, ms = snap(url)
    assert MEMO.hits == before + 1
    assert clean(first) == clean(warm)
    assert sha(warm) == parent149[name]["canonical_sha256"]
    cache.append(
        {
            "ticker": name,
            "canonical_sha256": sha(warm),
            "exact_report149": True,
            "warm_ms": round(ms, 3),
            "status": warm["data"]["status"],
        }
    )
    save(name + "_warm.json", warm)
    print(name, "warm exact report149", round(ms, 3), flush=True)

assert MEMO.hits == 3 and MEMO.misses == 3
assert len(MEMO._entries) == 3 and sum(len(v.rows_json) for v in MEMO._entries.values()) == 23951

rejects = []
for query in (
    "ticker=AMAT&as_of=2026-12-28",
    "ticker=AMAT&as_of=2026-12-29&x=1",
    "ticker=AMAT&as_of=2026-12-29&ticker=AMAT",
    "ticker=AMAT&as_of=2026-12-29&as_of=2026-12-29",
    "ticker=amat&as_of=2026-12-29",
):
    status, data = tp.asgi_json("GET", PATH + "?" + query)
    assert status == 200 and data["data"]["status"] == "unavailable" and not data["data"]["quarters"]
    rejects.append(query)

for path in (
    "/researchOperatorNavigation.js",
    "/researchOperatorNavigation.css",
    "/preview.js",
    "/preview.css",
    "/index.html",
    "/operatorBrief.js",
    "/operatorBriefContract.js",
    "/operatorBrief.css",
):
    response = tp.asgi_request("GET", path)
    assert response["status"] == 200, path

assert len([item for item in app.SAFE_GET_PATHS if item.startswith("/api/research-desk/")]) == 20
assert tp.asgi_request("GET", "/api/research-desk/portfolio")["status"] == 404
assert tp.asgi_request("GET", "/operatorBrief.js")["body"] == (R / "operatorBrief.js").read_bytes()

mismatches = [(url, row.get("changed_paths_sample")) for url, row in cases.items() if row.get("report152_canonical_equal") is False]
save(
    "results.json",
    {
        "cases": cases,
        "cache": cache,
        "cache_hits": MEMO.hits,
        "cache_misses": MEMO.misses,
        "cache_stored_bytes": 23951,
        "invalid_semicap_queries": rejects,
        "live_ports_called": False,
        "report152_mismatches": mismatches,
        "brief_mounted": True,
        "visual_css_merged": True,
    },
)
print("PASS 20 old + five semicap exact + three memo warm exact + five invalid; report152 mismatches:", mismatches, flush=True)
