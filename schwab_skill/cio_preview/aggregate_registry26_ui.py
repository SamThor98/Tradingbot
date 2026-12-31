"""Strict aggregate of three UI shard receipts. Counts alone are insufficient."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE_IDS = (
    "source_coverage_catalog",
    "cached_screener_leadership",
    "company_profit_bridge_AAPL",
    "company_profit_bridge_NVDA",
    "company_profit_bridge_CVX",
    "alphabet_profit_bridge",
    "fundamentals_comparison_ttm",
    "labor_macro",
    "inflation_cpi",
    "retail_sales",
    "valuation_scope",
    "cvx_reconciled_history",
    "ppi_macro",
    "annual_cash_conversion",
    "weekly_stage_context",
    "current_sector_breadth",
    "cvx_annual_tagged_cash",
    "housing_rendered",
    "bea_pce_release",
    "fed_g17_table11",
    "msft_annual_tagged_cash",
    "treasury_nominal_par_curve",
    "bls_jolts",
    "bea_gdp_release",
    "bls_eci_table_a",
    "fed_g19_release",
)
VARIANTS = (
    (390, "light"),
    (390, "dark"),
    (768, "light"),
    (768, "dark"),
    (1440, "light"),
    (1440, "dark"),
)
EXPECTED = {(source_id, width, theme) for source_id in SOURCE_IDS for width, theme in VARIANTS}
SHARD_SPECS = (
    {
        "worker": "0",
        "report": ROOT / "out" / "registry26_joint_ui_w0" / "ui_report.json",
        "exit": ROOT / "out" / "registry26_joint_ui_w0" / "process.json",
        "viewports": {(390, "light"), (390, "dark")},
        "global": True,
    },
    {
        "worker": "1",
        "report": ROOT / "out" / "registry26_joint_ui_w1" / "ui_report.json",
        "exit": ROOT / "out" / "registry26_joint_ui_w1" / "process.json",
        "viewports": {(768, "light"), (768, "dark")},
        "global": False,
    },
    {
        "worker": "2",
        "report": ROOT / "out" / "registry26_joint_ui_w2" / "ui_report.json",
        "exit": ROOT / "out" / "registry26_joint_ui_w2" / "process.json",
        "viewports": {(1440, "light"), (1440, "dark")},
        "global": False,
    },
)
TICKER_LOAD = {
    "company_profit_bridge_AAPL": "AAPL",
    "company_profit_bridge_NVDA": "NVDA",
    "company_profit_bridge_CVX": "CVX",
    "alphabet_profit_bridge": "GOOGL",
    "cvx_reconciled_history": "CVX",
    "cvx_annual_tagged_cash": "CVX",
}
LOAD_TEXT = {
    "msft_annual_tagged_cash": ("71.611", "66.987", "Unknown"),
    "bea_pce_release": ("4.2",),
    "fed_g17_table11": ("76.7",),
    "treasury_nominal_par_curve": ("5.07%",),
    "bls_jolts": ("7739", "Dec 29, 2026"),
    "bea_gdp_release": ("4.3",),
    "bls_eci_table_a": ("September 2026",),
    "fed_g19_release": ("5,224.4",),
}


def sha(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    return hashlib.sha256(data).hexdigest(), len(data)


def main() -> None:
    reports = []
    ports = []
    profiles = []
    outs = []
    screenshot_pins = []
    all_rows = []
    for spec in SHARD_SPECS:
        if not spec["report"].exists() or not spec["exit"].exists():
            raise SystemExit(f"missing shard receipt {spec['worker']}")
        process = json.loads(spec["exit"].read_text(encoding="utf-8"))
        if process.get("exit_code") != 0:
            raise SystemExit(f"shard {spec['worker']} exit {process.get('exit_code')}")
        report = json.loads(spec["report"].read_text(encoding="utf-8"))
        if report.get("fatal"):
            raise SystemExit(f"shard {spec['worker']} fatal {report.get('fatal')}")
        if report.get("errors"):
            raise SystemExit(f"shard {spec['worker']} errors {report.get('errors')}")
        if str(report.get("worker")) != spec["worker"]:
            raise SystemExit(f"shard worker mismatch {report.get('worker')}")
        if bool(report.get("global")) is not spec["global"]:
            raise SystemExit(f"shard global flag {spec['worker']}")
        port = report.get("port")
        if port in {8000, 8182, 8183} or not isinstance(port, int):
            raise SystemExit(f"shard port {port}")
        ports.append(port)
        outs.append(str(spec["report"].parent))
        profiles.append(process.get("profile") or "")
        shard_keys = set()
        for row in report.get("destinations") or []:
            key = (row["sourceId"], row["width"], row["theme"])
            shard_keys.add(key)
            all_rows.append(row)
            if row["sourceId"] == "source_coverage_catalog":
                if row.get("activeTab") != "sources" or row.get("returnTab") != "sources":
                    raise SystemExit(f"catalog left sources {key}")
                continue
            if row.get("returnTab") != "sources" or row.get("returnRsr") != row["sourceId"]:
                raise SystemExit(f"return mismatch {key} {row.get('returnTab')} {row.get('returnRsr')}")
            if row["sourceId"] == "msft_annual_tagged_cash":
                if row.get("cardFocused") is not True or row.get("armed") not in {"", None}:
                    raise SystemExit(f"msft loader {key}")
            elif row["sourceId"] in TICKER_LOAD:
                if row.get("loadFocused") is not True or row.get("loadTicker") != TICKER_LOAD[row["sourceId"]]:
                    raise SystemExit(f"load focus {key}")
            elif row.get("hostFocused") is not True or row.get("hostInView") is not True or row.get("hostPresent") is not True:
                raise SystemExit(f"host focus {key}")
            for needle in LOAD_TEXT.get(row["sourceId"], ()):
                if needle not in str(row.get("text") or ""):
                    raise SystemExit(f"load text {key} missing {needle}")
        expected_shard = {
            (source_id, width, theme)
            for source_id in SOURCE_IDS
            for width, theme in spec["viewports"]
        }
        if shard_keys != expected_shard:
            raise SystemExit(f"shard {spec['worker']} source-variant set mismatch")
        palette_variants = {
            (item.get("width"), item.get("theme")) for item in report.get("variants") or []
        }
        if palette_variants != spec["viewports"]:
            raise SystemExit(f"shard {spec['worker']} palette variants {palette_variants}")
        for item in report.get("variants") or []:
            palette = item.get("palette") or {}
            if "ticker=AAPL" not in str(palette.get("afterAapl", {}).get("search")):
                raise SystemExit("palette AAPL")
            if "ticker=NVDA" not in str(palette.get("afterNvda", {}).get("search")):
                raise SystemExit("palette NVDA")
            hist = palette.get("afterNvda", {}).get("hist") or []
            if not any(entry[0] == "push" and "ticker=NVDA" in str(entry[1]) for entry in hist):
                raise SystemExit("palette push")
            if any(entry[0] == "replace" and "ticker=NVDA" in str(entry[1]) for entry in hist):
                raise SystemExit("palette replace")
            if "ticker=AAPL" not in str(palette.get("afterBack", {}).get("search")):
                raise SystemExit("palette back")
            if palette.get("afterBack", {}).get("load") != "AAPL":
                raise SystemExit("palette back load")
            if "ticker=NVDA" not in str(palette.get("afterForward", {}).get("search")):
                raise SystemExit("palette forward")
            if palette.get("afterForward", {}).get("load") != "NVDA":
                raise SystemExit("palette forward load")
            if any(entry[0] == "push" for entry in (palette.get("afterDup", {}).get("hist") or [])):
                raise SystemExit("duplicate ticker push")
        expected_shots = set()
        for width, theme in spec["viewports"]:
            expected_shots.add(f"screenshots/registry_{width}_{theme}.png")
            for source_id in SOURCE_IDS:
                expected_shots.add(f"screenshots/{source_id}_{width}_{theme}.png")
            expected_shots.add(f"screenshots/palette_back_forward_{width}_{theme}.png")
            if width == 390 and theme == "light":
                expected_shots.add("screenshots/bea_pce_release_return_390_light.png")
                expected_shots.add("screenshots/company_profit_bridge_AAPL_return_390_light.png")
        if spec["global"]:
            expected_shots.add("screenshots/overlay_escape_keeps_terrain_390_light.png")
        shot_files = {shot.get("file") for shot in report.get("screenshots") or []}
        if shot_files != expected_shots:
            raise SystemExit(f"shard {spec['worker']} screenshot set mismatch")
        for shot in report.get("screenshots") or []:
            path = spec["report"].parent / shot["file"]
            if not path.exists():
                raise SystemExit(f"missing screenshot {path}")
            digest, size = sha(path)
            if digest != shot.get("sha256") or size != shot.get("bytes"):
                raise SystemExit(f"screenshot pin {path}")
            screenshot_pins.append(
                {
                    "file": str(path.relative_to(ROOT)).replace("\\", "/"),
                    "sha256": digest,
                    "bytes": size,
                }
            )
        reports.append(report)

    if len(set(ports)) != 3:
        raise SystemExit(f"shard ports not unique {ports}")
    if len(set(outs)) != 3:
        raise SystemExit(f"shard outs not unique {outs}")
    keys = [(row["sourceId"], row["width"], row["theme"]) for row in all_rows]
    if set(keys) != EXPECTED or len(keys) != 156:
        raise SystemExit("canonical source-id x variant set mismatch")
    noncatalog = [row for row in all_rows if row["sourceId"] != "source_coverage_catalog"]
    if len(noncatalog) != 150:
        raise SystemExit(f"noncatalog returns {len(noncatalog)}")
    if any(row.get("returnRsr") != row["sourceId"] or row.get("returnTab") != "sources" for row in noncatalog):
        raise SystemExit("noncatalog return set")
    catalog_rows = [row for row in all_rows if row["sourceId"] == "source_coverage_catalog"]
    if len(catalog_rows) != 6 or any(row.get("activeTab") != "sources" for row in catalog_rows):
        raise SystemExit("catalog sources")
    checks = reports[0].get("checks") or {}
    if checks.get("staleAsync", {}).get("activeTab") != "brief" or checks.get("staleAsync", {}).get("housingFocused"):
        raise SystemExit("stale async")
    if checks.get("staleTab", {}).get("tab") != "sources" or checks.get("staleTab", {}).get("jolts"):
        raise SystemExit("stale tab")
    if checks.get("overlayPrecedence", {}).get("activeTab") != "terrain" or checks.get("overlayPrecedence", {}).get("helpHidden") is not True:
        raise SystemExit("overlay")
    if checks.get("tamper") is not True or checks.get("registryTamper") is not True:
        raise SystemExit("tamper")
    dest = ROOT / "out" / "registry26_joint_ui_aggregate.json"
    dest.write_text(
        json.dumps(
            {
                "opens": 156,
                "canonical_source_variant_set": True,
                "noncatalog_returns": 150,
                "catalog_stays_sources": True,
                "catalog_visibility_claimed": False,
                "ports": ports,
                "outs": outs,
                "screenshot_pins": screenshot_pins,
                "global_checks": {
                    "staleAsync": checks.get("staleAsync"),
                    "staleTab": checks.get("staleTab"),
                    "overlayPrecedence": checks.get("overlayPrecedence"),
                    "tamper": checks.get("tamper"),
                    "registryTamper": checks.get("registryTamper"),
                },
                "status": "AGGREGATE_ONLY_NO_ACTIVATION",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print("PASS exact 26x6 source-variant set, 150 returns, screenshot pins, global checks")


if __name__ == "__main__":
    main()
