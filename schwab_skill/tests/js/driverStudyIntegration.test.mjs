import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const OPERATOR_SRC = readFileSync(new URL("../../webapp/routes/research_desk.py", import.meta.url), "utf8");
const TENANT_SRC = readFileSync(new URL("../../webapp/routes/tenant_research_desk.py", import.meta.url), "utf8");

test("panel binds drivers tab hosts and does not fetch until that tab", async () => {
  assert.match(PANEL_SRC, /const DRIVER_STUDIES_TAB = "drivers"/);
  assert.match(PANEL_SRC, /researchDriverStudiesSection/);
  assert.match(PANEL_SRC, /researchDriverStudiesBody/);
  assert.match(PANEL_SRC, /driverStudiesHtml/);
  assert.match(PANEL_SRC, /bindDriverStudies/);
  assert.match(PANEL_SRC, /if \(key === DRIVER_STUDIES_TAB\) return refreshDriverStudiesDesk\(\)/);
  const bound = await requestsDuringBindResearchDesk();
  assert.ok(bound.includes("/api/research-desk/brief"), "bindResearchDesk should load the brief");
  assert.ok(!bound.some((url) => url.includes("/api/research-desk/driver-studies")), bound.join(","));
  assert.ok(!bound.some((url) => url.includes("/api/research-desk/industry-study")), bound.join(","));
  const streams = PANEL_SRC.split("export async function refreshResearchDeskStreams")[1].split("export function bindResearchDesk")[0];
  assert.doesNotMatch(streams, /drivers/);
});

test("frequency reload is generation-guarded and default GET asks for summary", () => {
  const refresh = PANEL_SRC.split("export async function refreshDriverStudiesDesk")[1].split("async function runIndustryStudy")[0];
  assert.match(refresh, /_driverStudyGen/);
  assert.match(refresh, /if \(gen !== _driverStudyGen\) return null/);
  assert.match(PANEL_SRC, /view=summary/);
  assert.match(PANEL_SRC, /frequency=\$\{encodeURIComponent\(frequency\)\}/);
});

test("export fetches exact full query only after click and never downloads summary as full", () => {
  const exportFn = PANEL_SRC.split("async function exportDriverStudyJson")[1].split("export async function refreshDriverStudiesDesk")[0];
  assert.match(exportFn, /api\.get/);
  assert.match(exportFn, /view=full/);
  assert.match(exportFn, /_driverIndustryQuery/);
  assert.match(exportFn, /isFullDriverExport/);
  assert.match(exportFn, /isFullIndustryExport/);
  assert.match(exportFn, /pinStudyExportPath/);
  assert.match(exportFn, /fullStudyMatchesSummary/);
  assert.doesNotMatch(exportFn, /_driverFullExportCache/);
  assert.match(PANEL_SRC, /new Blob\(/);
  assert.match(PANEL_SRC, /URL\.createObjectURL/);
  assert.doesNotMatch(exportFn, /_driverStudyPayload/);
  assert.doesNotMatch(exportFn, /upload|FormData|fetch\(/);
  assert.match(PANEL_SRC, /onExport\(kind\) \{\s*void exportDriverStudyJson\(kind\);/);
});

test("industry run sends bounded summary query and tenant routes stay unavailable", () => {
  const run = PANEL_SRC.split("async function runIndustryStudy")[1].split("function ensureStylesheet")[0];
  assert.match(run, /\/api\/research-desk\/industry-study/);
  assert.match(PANEL_SRC, /trading_bps/);
  assert.match(run, /view", "summary"/);
  assert.match(run, /_driverIndustryGen/);
  assert.match(OPERATOR_SRC, /\/api\/research-desk\/driver-studies/);
  assert.match(OPERATOR_SRC, /\/api\/research-desk\/industry-study/);
  assert.match(OPERATOR_SRC, /deliver_driver_study_payload/);
  assert.match(OPERATOR_SRC, /deliver_industry_study_payload/);
  assert.match(OPERATOR_SRC, /view must be summary or full/);
  assert.match(TENANT_SRC, /tenant_driver_studies_unavailable/);
  assert.match(TENANT_SRC, /tenant_industry_study_unavailable/);
  assert.match(TENANT_SRC, /view: str = Query\(default="summary"/);
  assert.doesNotMatch(TENANT_SRC, /build_driver_study_payload/);
});

test("Foundations selects and Sources filter/sort restore focus after rerender", () => {
  const foundationsCapture = PANEL_SRC.split("function captureFoundationsFocus")[1].split("function renderFoundationsHost")[0];
  const foundations = PANEL_SRC.split("function renderFoundationsHost")[1].split("export async function refreshFoundationsDesk")[0];
  assert.match(foundationsCapture, /researchFoundationsCategory/);
  assert.match(foundationsCapture, /researchFoundationsDepth/);
  assert.match(foundationsCapture, /researchFoundationsQuery/);
  assert.match(foundations, /restoreControlFocus/);
  const sourcesCapture = PANEL_SRC.split("function captureSourceCoverageFocus")[1].split("function renderSourceCoverageHost")[0];
  const sources = PANEL_SRC.split("function renderSourceCoverageHost")[1].split("export async function refreshSourceCoverageDesk")[0];
  assert.match(sourcesCapture, /data-rsc-filter/);
  assert.match(sourcesCapture, /data-rsc-sort/);
  assert.match(sources, /restoreControlFocus/);
});

test("screener binder hunks remain in the shared panel", () => {
  assert.match(PANEL_SRC, /function bindScreenerBuilder\(/);
  assert.match(PANEL_SRC, /data-screener-preset/);
  assert.match(PANEL_SRC, /refreshScreenerDesk/);
});

async function requestsDuringBindResearchDesk() {
  // Behavior check: bind the desk against a stub DOM and record every request.
  // Source-text scans of everything after bindResearchDesk broke once later
  // ticker-context functions were appended to the panel.
  const calls = [];
  const saved = {
    fetch: globalThis.fetch,
    document: globalThis.document,
    window: globalThis.window,
    localStorage: globalThis.localStorage,
  };
  const mk = (id) => ({
    id,
    dataset: {},
    innerHTML: "",
    value: "",
    style: {},
    classList: { contains() { return false; }, add() {}, remove() {}, toggle() {} },
    addEventListener() {},
    removeEventListener() {},
    setAttribute() {},
    getAttribute() { return null; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    appendChild() {},
    focus() {},
    closest() { return null; },
  });
  const nodes = new Map();
  globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
  globalThis.window = {
    location: { href: "https://127.0.0.1:1/", search: "" },
    history: { state: null, replaceState() {} },
    dispatchEvent() { return true; },
    setInterval,
    clearInterval,
    addEventListener() {},
  };
  globalThis.document = {
    documentElement: { dataset: {} },
    body: { dataset: {}, classList: { contains() { return false; }, add() {}, remove() {} } },
    head: { appendChild() {} },
    activeElement: null,
    getElementById: (id) => {
      if (!nodes.has(id)) nodes.set(id, mk(id));
      return nodes.get(id);
    },
    querySelector: () => null,
    querySelectorAll: () => [],
    createElement: () => mk("x"),
    addEventListener() {},
    removeEventListener() {},
  };
  globalThis.fetch = async (url) => {
    calls.push(String(url));
    return {
      ok: true,
      status: 200,
      headers: { get: () => "application/json" },
      json: async () => ({ ok: true, data: {} }),
      text: async () => "{}",
    };
  };
  try {
    const panel = await import("../../webapp/static/panels/researchDesk.js");
    panel.bindResearchDesk();
    await new Promise((resolve) => setTimeout(resolve, 300));
  } finally {
    for (const [key, value] of Object.entries(saved)) {
      if (value === undefined) delete globalThis[key];
      else globalThis[key] = value;
    }
  }
  return calls;
}
