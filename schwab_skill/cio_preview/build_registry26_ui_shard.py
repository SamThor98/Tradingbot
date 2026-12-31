"""Build the sharded 26-registry UI worker from the current23 nav test."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "test_registry23_nav_combined_ui.mjs"
DST = ROOT / "test_registry26_joint_ui.mjs"


def main() -> None:
    text = SRC.read_text(encoding="utf-8")
    text = text.replace(
        "Joint 23-registry + nav UI QA. Ephemeral loopback only; not 8182/8183/8000.",
        "Joint 26-registry UI shard. Ephemeral loopback only; not 8182/8183/8000.",
    )
    text = text.replace(
        'const OUT = join(D, "out", "registry23_nav_combined_ui");\n'
        "const SHOTS = join(OUT, \"screenshots\");\n"
        "mkdirSync(SHOTS, { recursive: true });\n"
        "const VIEWPORTS = [\n"
        '  [390, "light"],\n'
        '  [390, "dark"],\n'
        '  [768, "light"],\n'
        '  [768, "dark"],\n'
        '  [1440, "light"],\n'
        '  [1440, "dark"],\n'
        "];\n",
        'const WORKER = process.env.REGISTRY26_WORKER || "0";\n'
        'const GLOBAL = process.env.REGISTRY26_GLOBAL === "1";\n'
        'const OUT = join(D, "out", process.env.REGISTRY26_OUT || `registry26_joint_ui_w${WORKER}`);\n'
        "const SHOTS = join(OUT, \"screenshots\");\n"
        "mkdirSync(SHOTS, { recursive: true });\n"
        "const ALL_VIEWPORTS = [\n"
        '  [390, "light"],\n'
        '  [390, "dark"],\n'
        '  [768, "light"],\n'
        '  [768, "dark"],\n'
        '  [1440, "light"],\n'
        '  [1440, "dark"],\n'
        "];\n"
        "const VIEWPORTS = (process.env.REGISTRY26_VIEWPORTS || \"390:light,390:dark\")\n"
        "  .split(\",\")\n"
        "  .map((item) => {\n"
        "    const [width, theme] = item.split(\":\");\n"
        "    return [Number(width), theme];\n"
        "  });\n"
        "if (!VIEWPORTS.length || VIEWPORTS.some(([width, theme]) => !ALL_VIEWPORTS.some((row) => row[0] === width && row[1] === theme))) {\n"
        '  throw new Error("invalid shard viewports");\n'
        "}\n",
    )
    text = text.replace(
        '  ["bls_jolts", "terrain", "researchJoltsHost"],\n];',
        '  ["bls_jolts", "terrain", "researchJoltsHost"],\n'
        '  ["bea_gdp_release", "terrain", "researchBeaGdpHost"],\n'
        '  ["bls_eci_table_a", "terrain", "researchEciHost"],\n'
        '  ["fed_g19_release", "terrain", "researchG19Host"],\n];',
    )
    text = text.replace(
        '  if (path === "/api/research-desk/bea-pce-release" || path === "/api/research-desk/fed-g17-table11") {\n',
        '  if (path === "/api/research-desk/bea-gdp-release") {\n'
        '    sendWrapped(join(R, "data", "bea_gdp_payload.json"));\n'
        "    return;\n"
        "  }\n"
        '  if (path === "/api/research-desk/bls-eci-table-a") {\n'
        '    sendWrapped(join(R, "eci_evidence", "data", "eci_payload.json"));\n'
        "    return;\n"
        "  }\n"
        '  if (path === "/api/research-desk/fed-g19-release") {\n'
        '    sendWrapped(join(R, "g19_evidence", "data", "g19_payload.json"));\n'
        "    return;\n"
        "  }\n"
        '  if (path === "/api/research-desk/bea-pce-release" || path === "/api/research-desk/fed-g17-table11") {\n',
    )
    text = text.replace(
        '      if (registryTamper) data.registered_rows = 24;\n',
        '      if (registryTamper) data.registered_rows = 27;\n',
    )
    text = text.replace(
        "const profile = join(OUT, `chrome_${Date.now()}`);",
        "const profile = join(OUT, `chrome_w${WORKER}_${Date.now()}`);",
    )
    text = text.replace(
        "file: `out/registry23_nav_combined_ui/screenshots/${name}`,",
        "file: `screenshots/${name}`,",
    )
    text = text.replace(
        "document.querySelectorAll('#researchSourceRegistryHost .rsr-card').length===23",
        "document.querySelectorAll('#researchSourceRegistryHost .rsr-card').length===26",
    )
    text = text.replace(
        '      "registry 23",',
        '      "registry 26",',
    )
    text = text.replace(
        "    assert.equal(cards.cards === 23 && cards.nav === 23 && cards.clocks, true, JSON.stringify(cards));",
        "    assert.equal(cards.cards === 26 && cards.nav === 26 && cards.clocks, true, JSON.stringify(cards));",
    )
    text = text.replace(
        '      if (sourceId === "bls_jolts") assert.ok(state.text.includes("7739") && state.text.includes("Dec 29, 2026"));\n',
        '      if (sourceId === "bls_jolts") assert.ok(state.text.includes("7739") && state.text.includes("Dec 29, 2026"));\n'
        '      if (sourceId === "bea_gdp_release") assert.ok(state.text.includes("4.3"));\n'
        '      if (sourceId === "bls_eci_table_a") assert.ok(state.text.includes("September 2026"));\n'
        '      if (sourceId === "fed_g19_release") assert.ok(state.text.includes("5224.4"));\n',
    )
    # Palette history checks stay per-shard viewport so 6 cases are covered without duplication.
    # Remaining global checks after the palette loop stay gated.
    marker = '  await openFresh(390, "light", "/?tab=company-history&ticker=GOOG&as_of=2026-12-29");'
    if marker not in text:
        raise SystemExit("missing global marker")
    text = text.replace(marker, "  if (GLOBAL) {\n  " + marker, 1)
    end = "  writeFileSync(join(OUT, \"ui_report.json\"), JSON.stringify(report, null, 2));\n  assert.equal(report.opens, 138);"
    if end not in text:
        raise SystemExit("missing report assert")
    text = text.replace(
        end,
        "  }\n  report.worker = WORKER;\n  report.viewports = VIEWPORTS;\n  report.global = GLOBAL;\n"
        "  writeFileSync(join(OUT, \"ui_report.json\"), JSON.stringify(report, null, 2));\n"
        "  assert.equal(report.opens, DESTINATIONS.length * VIEWPORTS.length);",
    )
    text = text.replace("assert.equal(report.destinations.length, 138);", "assert.equal(report.destinations.length, DESTINATIONS.length * VIEWPORTS.length);")
    # Palette/global assertions only when this worker owns global checks.
    # Palette assertions apply to every shard viewport.
    for needle in (
        '  if (report.checks.googReset.after.path !== "/" || report.checks.googReset.after.tab !== "brief") throw new Error("goog reset");',
        '  if ((report.checks.googReset.after.hist || []).some((row) => row[0] === "push")) throw new Error("goog reset pushed");',
        '  if (!(report.checks.googReset.after.hist || []).some((row) => row[0] === "replace" && row[1] === "/")) throw new Error("goog reset replace");',
        '  if (report.checks.dupReset.path !== "/" || report.checks.dupReset.tab !== "brief") throw new Error("dup reset");',
        '  if ((report.checks.dupReset.hist || []).some((row) => row[0] === "push")) throw new Error("dup reset pushed");',
        '  if (report.checks.directBack.activeTab !== "brief" || report.checks.directBack.href === "about:blank") throw new Error("direct back");',
        '  if (report.checks.directForward.activeTab !== "screener") throw new Error("direct forward");',
        '  if (report.checks.staleAsync.activeTab !== "brief" || report.checks.staleAsync.housingFocused) throw new Error("stale async steal");',
        '  if (report.checks.staleTab.tab !== "sources" || report.checks.staleTab.jolts) throw new Error("stale tab");',
        '  if (report.checks.overlayPrecedence.activeTab !== "terrain" || report.checks.overlayPrecedence.helpHidden !== true) throw new Error("overlay precedence");',
    ):
        if needle not in text:
            raise SystemExit(f"missing assert {needle}")
        text = text.replace(needle, "  if (GLOBAL) " + needle.strip())
    DST.write_text(text, encoding="utf-8")
    print(DST)


if __name__ == "__main__":
    main()
