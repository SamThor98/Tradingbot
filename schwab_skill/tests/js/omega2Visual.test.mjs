import test from "node:test";
import assert from "node:assert/strict";

import { applyProvenance, readProvenance, staleLead } from "../../webapp/static/modules/freshness.js";
import { resolveLandingFrameState, systemHealthWarnings } from "../../webapp/static/modules/landingTrust.js";
import { buildSystemNextDecision } from "../../webapp/static/modules/systemLanes.js";

function fakeEl() {
  const attrs = {};
  const listeners = {};
  return {
    attrs,
    listeners,
    dataset: {},
    textContent: "",
    hidden: false,
    children: [],
    setAttribute(k, v) { attrs[k] = String(v); },
    getAttribute(k) { return attrs[k] ?? null; },
    replaceChildren(...kids) { this.children = kids; },
    appendChild(kid) { this.children.push(kid); },
    addEventListener(type, fn) { listeners[type] = fn; },
    querySelector(sel) {
      const cls = sel.slice(1);
      return this.children.find((c) => String(c.className || "").split(" ").includes(cls)) || null;
    },
    closest(sel) {
      const s = String(sel || "");
      if (!s || s.includes("dataStreamsHealth") || s.includes("researchSourceCoverageSection") || s.includes("platformRefreshSection")) {
        return { id: "dataStreamsHealth" };
      }
      return null;
    },
  };
}

test("provenance details open from the keyboard", () => {
  const prior = globalThis.document;
  globalThis.document = { createElement: () => fakeEl() };
  try {
    const host = fakeEl();
    const prov = { kind: "cached", source: "position intel", as_of: new Date().toISOString() };
    applyProvenance(host, prov);
    const badge = host.querySelector(".provenance-badge");
    const details = host.querySelector(".provenance-details");
    assert.equal(badge.attrs.role, "button");
    assert.equal(badge.attrs.tabindex, "0");
    assert.equal(badge.attrs["aria-describedby"], details.id);
    assert.equal(details.hidden, true);
    const key = (k) => badge.listeners.keydown({ key: k, preventDefault() {}, stopPropagation() {} });
    key("Enter");
    assert.equal(details.hidden, false);
    assert.equal(badge.attrs["aria-expanded"], "true");
    applyProvenance(host, prov);
    assert.equal(host.querySelector(".provenance-details").hidden, false);
    const again = host.querySelector(".provenance-badge");
    again.listeners.keydown({ key: "Escape", preventDefault() {}, stopPropagation() {} });
    assert.equal(host.querySelector(".provenance-details").hidden, true);
  } finally {
    globalThis.document = prior;
  }
});

test("stale wording cites the budget only when exceeded", () => {
  const recent = readProvenance({ kind: "cached", as_of: new Date().toISOString(), stale: true, stale_after_sec: 300 });
  assert.match(staleLead(recent), /is marked stale/);
  const old = readProvenance({ kind: "cached", as_of: "2020-01-01T00:00:00Z", stale_after_sec: 300 });
  assert.match(staleLead(old), /older than 300s/);
});

test("Today shows a stale scan", () => {
  const chips = resolveLandingFrameState("operations", {
    pending: 0,
    queuePhase: "ready",
    scanPhase: "ready",
    connectionPhase: "ready",
    lastScanAt: new Date(Date.now() - 3 * 3600_000).toISOString(),
    lastScanDiagnostics: { data_quality: "ok" },
    health: { authState: "connected" },
  }).chips;
  assert.match(chips[1].label, /Last scan/);
  assert.equal(chips[1].tone, "neutral");
});

test("failed validation is not reported as ready to trade", () => {
  const health = {
    authState: "connected",
    quoteOk: true,
    errRate: 0,
    deepReachable: true,
    validation: { exists: true, passed: false, run_status: "completed" },
  };
  assert.equal(systemHealthWarnings(health).length, 1);
  const chip = resolveLandingFrameState("diagnostics", { health, blockers: [] }).chips[0];
  assert.equal(chip.label, "Health degraded");
  const next = buildSystemNextDecision({ authState: "connected", systemState: "degraded", healthWarning: "x" });
  assert.doesNotMatch(next.title, /green/);
  const ok = { ...health, validation: { exists: true, passed: true } };
  assert.equal(resolveLandingFrameState("diagnostics", { health: ok, blockers: [] }).chips[0].label, "Can trade");
});
