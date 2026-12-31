/**
 * Today CIO prospective readiness (UX-15). Offline fixtures only.
 * No live dashboard, broker, or research-desk HTTP requests.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  CIO_EDGE_HREF,
  CIO_PROSPECTIVE_TIMEOUT_MS,
  buildCioBriefing,
  cioBriefingHtml,
  summarizeCioProspectiveReadiness,
} from "../../webapp/static/modules/cioBriefing.js";

const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/cioBriefing.js", import.meta.url), "utf8");
const MODULE_SRC = readFileSync(new URL("../../webapp/static/modules/cioBriefing.js", import.meta.url), "utf8");
const XSS = "<img src=x onerror=alert(1)>";

function loadedPayload(overrides = {}) {
  return {
    status: "loaded",
    ledger_available: true,
    enrollment: {
      consensus_snapshots: 56,
      receipt_verified_snapshots: 0,
      provisional_snapshots: 56,
      candidate_events: 0,
      eligible_events: 0,
    },
    provenance: { ledger_updated_at: "2026-12-29T21:10:27Z" },
    readiness: {
      status: "UNMEASURED",
      ledger_state: "provisional",
      as_of: "2026-12-29T21:10:27Z",
      counts: {
        real_events: 0,
        measurable_events: null,
        matured_events: null,
      },
    },
    promotion: false,
    confidence_score: null,
    primary_endpoint: null,
    ...overrides,
  };
}

test("omitted readiness keeps the seven CIO answers and original html contract", () => {
  const brief = buildCioBriefing({});
  assert.deepEqual(
    brief.items.map((item) => item.id),
    ["changed", "portfolio", "hurt", "opportunity", "pending", "trust", "system"],
  );
  const html = cioBriefingHtml(brief);
  assert.match(html, /Last scan time is Unknown/);
  assert.match(html, /Plugin LIVE stays regime_v2_only/);
  assert.doesNotMatch(html, /data-cio-readiness/);
  assert.doesNotMatch(html, /Book value \$0/);
});

test("loaded provisional payload uses as-of and true ledger counts", () => {
  const summary = summarizeCioProspectiveReadiness(loadedPayload(), { ok: true });
  assert.equal(summary.asOf, "2026-12-29T21:10:27Z");
  assert.equal(summary.counts.consensus_snapshots, "56");
  assert.equal(summary.counts.receipt_verified_snapshots, "0");
  assert.equal(summary.counts.provisional_snapshots, "56");
  assert.equal(summary.counts.candidate_events, "0");
  assert.equal(summary.counts.eligible_events, "0");
  assert.equal(summary.readinessCounts.real_events, "0");
  assert.equal(summary.readinessCounts.measurable_events, "Unknown");
  assert.equal(summary.readinessCounts.matured_events, "Unknown");
  assert.match(summary.copy, /UNMEASURED/);
  assert.match(summary.copy, /provisional/i);
  assert.match(summary.copy, /not verified receipts/);
  assert.match(summary.copy, /not a trade instruction/);
  assert.doesNotMatch(summary.copy, /confidence/i);
  assert.equal(summary.href, CIO_EDGE_HREF);

  const html = cioBriefingHtml(buildCioBriefing({}), { readiness: summary });
  assert.match(html, /data-cio-readiness="unmeasured"/);
  assert.match(html, /Open Edge/);
  assert.match(html, /section=edge/);
  assert.match(html, /Verified receipts 0/);
  assert.match(html, /Measurable events Unknown/);
  assert.doesNotMatch(html, /PF /);
  assert.doesNotMatch(html, /promote/i);
});

test("stored zeros stay zero and missing or malformed counts stay Unknown", () => {
  const zeros = summarizeCioProspectiveReadiness(
    loadedPayload({
      enrollment: {
        consensus_snapshots: 0,
        receipt_verified_snapshots: 0,
        provisional_snapshots: 0,
        candidate_events: 0,
        eligible_events: 0,
      },
      readiness: { status: "UNMEASURED", ledger_state: "empty", as_of: "2026-12-29T21:10:27Z", counts: { real_events: 0 } },
    }),
    { ok: true },
  );
  assert.equal(zeros.counts.consensus_snapshots, "0");
  assert.equal(zeros.counts.candidate_events, "0");
  assert.match(zeros.copy, /Consensus snapshots 0/);
  assert.doesNotMatch(zeros.copy, /Consensus snapshots Unknown/);

  for (const bad of [null, "", true, false, -1, 1.5, "0"]) {
    const summary = summarizeCioProspectiveReadiness(
      loadedPayload({
        enrollment: {
          consensus_snapshots: bad,
          receipt_verified_snapshots: 0,
          provisional_snapshots: 0,
          candidate_events: 0,
          eligible_events: 0,
        },
      }),
      { ok: true },
    );
    assert.equal(summary.counts.consensus_snapshots, "Unknown");
    assert.equal(summary.state, "partial");
    assert.match(summary.copy, /stay Unknown/);
    assert.doesNotMatch(summary.copy, /Consensus snapshots 0/);
  }
});

test("missing ledger and missing as-of stay Unknown rather than zero", () => {
  const missing = summarizeCioProspectiveReadiness(
    {
      status: "missing",
      ledger_available: false,
      enrollment: null,
      provenance: { ledger_updated_at: null },
      readiness: { status: "UNMEASURED", ledger_state: "missing", as_of: null, counts: { real_events: null } },
    },
    { ok: true },
  );
  assert.equal(missing.state, "absent");
  assert.equal(missing.asOf, "Unknown");
  assert.equal(missing.counts.consensus_snapshots, "Unknown");
  assert.match(missing.copy, /Missing is not zero/);
  assert.doesNotMatch(missing.copy, /Consensus snapshots 0/);
});

test("tenant gap does not print operator ledger counts", () => {
  const summary = summarizeCioProspectiveReadiness(
    {
      status: "unavailable",
      authorized: false,
      authorization: "not_authorized",
      ledger_available: false,
      enrollment: null,
      headline: "Prospective evidence is operator-scoped.",
      source_gaps: [{ id: "prospective_scope", reason: "not authorized" }],
    },
    { ok: true },
  );
  assert.equal(summary.state, "tenant_gap");
  assert.equal(summary.counts.consensus_snapshots, "Unknown");
  assert.match(summary.copy, /Operator ledger counts are not shown/);
  assert.doesNotMatch(summary.copy, /56/);
  assert.doesNotMatch(summary.copy, /Consensus snapshots 0/);
});

test("old runtime or failed endpoint is explicit unavailable with no synthetic data", () => {
  const missingRoute = summarizeCioProspectiveReadiness(null, { ok: false, error: "Not Found" });
  assert.equal(missingRoute.state, "unavailable");
  assert.match(missingRoute.copy, /endpoint is unavailable/);
  assert.match(missingRoute.copy, /No synthetic counts/);
  assert.equal(missingRoute.counts.consensus_snapshots, "Unknown");
  assert.doesNotMatch(missingRoute.copy, /56/);

  const absent = summarizeCioProspectiveReadiness(null, { ok: true });
  assert.equal(absent.state, "unavailable");
  assert.match(absent.copy, /payload is absent/);
});

test("readiness html escapes untrusted payload text", () => {
  const summary = summarizeCioProspectiveReadiness(
    loadedPayload({
      readiness: { status: XSS, ledger_state: "provisional", as_of: XSS, counts: { real_events: 0 } },
    }),
    { ok: true },
  );
  const html = cioBriefingHtml(buildCioBriefing({}), { readiness: summary });
  assert.equal(html.includes("<img"), false);
  assert.match(html, /&lt;img src=x onerror=alert\(1\)&gt;/i);
});

test("panel source fetches prospective evidence after the seven answers with a bounded timeout", () => {
  assert.match(PANEL_SRC, /\/api\/research-desk\/prospective-evidence/);
  assert.match(PANEL_SRC, /CIO_PROSPECTIVE_TIMEOUT_MS/);
  assert.match(PANEL_SRC, /summarizeCioProspectiveReadiness/);
  assert.match(MODULE_SRC, /Checking stored prospective evidence/);
  assert.equal(CIO_PROSPECTIVE_TIMEOUT_MS, 8000);
  assert.match(PANEL_SRC, /timeoutMs: 20000/);
});

function fakeEl(id) {
  const el = {
    id,
    innerHTML: "",
    dataset: {},
    attributes: {},
    setAttribute(name, value) {
      this.attributes[name] = String(value);
    },
    removeAttribute(name) {
      delete this.attributes[name];
    },
    getAttribute(name) {
      return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : undefined;
    },
    addEventListener() {},
    querySelector(selector) {
      if (selector === "[data-cio-retry]" && this.innerHTML.includes("data-cio-retry")) {
        if (!this._retry || this._retryHtml !== this.innerHTML) {
          const btn = fakeEl("retry");
          btn.click = () => {};
          this._retry = btn;
          this._retryHtml = this.innerHTML;
        }
        return this._retry;
      }
      if (selector === "[data-cio-item='opportunity'] a") {
        return {
          setAttribute() {},
        };
      }
      return null;
    },
  };
  return el;
}

const body = fakeEl("cioBriefingBody");
const section = fakeEl("cioBriefingSection");
const refreshBtn = fakeEl("refreshBtn");
let hostsReady = false;

globalThis.localStorage = {
  getItem: () => null,
  setItem: () => {},
  removeItem: () => {},
};
globalThis.document = {
  readyState: "complete",
  getElementById(id) {
    if (!hostsReady) return null;
    if (id === "cioBriefingBody") return body;
    if (id === "cioBriefingSection") return section;
    if (id === "refreshBtn") return refreshBtn;
    return null;
  },
  addEventListener() {},
};

const calls = [];
const routes = new Map();
const { api } = await import("../../webapp/static/modules/api.js");
api.get = async (path, options = {}) => {
  calls.push({ path, timeoutMs: options.timeoutMs });
  const handler = routes.get(path);
  if (!handler) return { ok: false, error: `unexpected ${path}` };
  return handler(path, options);
};

function ok(data) {
  return { ok: true, data };
}

function fail(error) {
  return { ok: false, error, user_message: error };
}

function setPrimaryOk() {
  routes.set("/api/scan/status?view=summary", async () =>
    ok({ last_scan: { at: "2026-12-29T14:47:00Z", signals_found: 1, signals: [{ ticker: "UFPT" }] } }),
  );
  routes.set("/api/portfolio", async () =>
    ok({ positions_count: 1, total_market_value: 10, provenance: { as_of: "2026-12-29T17:00:00Z" } }),
  );
  routes.set("/api/pending-trades", async () => ok([]));
  routes.set("/api/health/deep", async () => ok({ quote_ok: true, connection_state: "connected" }));
  routes.set("/api/validation/status", async () => ok({ passed: true }));
}

const { refreshCioBriefing } = await import("../../webapp/static/panels/cioBriefing.js");
hostsReady = true;

test("seven CIO answers paint before a slow prospective source returns", async () => {
  calls.length = 0;
  routes.clear();
  setPrimaryOk();
  let release;
  const pending = new Promise((resolve) => {
    release = resolve;
  });
  routes.set("/api/research-desk/prospective-evidence", async () => {
    await pending;
    return ok(loadedPayload());
  });
  body.innerHTML = "";
  const refresh = refreshCioBriefing();
  const started = Date.now();
  while (!body.innerHTML.includes("What changed since the last review?") && Date.now() - started < 500) {
    await new Promise((resolve) => setTimeout(resolve, 10));
  }
  assert.match(body.innerHTML, /What changed since the last review/);
  assert.match(body.innerHTML, /UFPT/);
  assert.match(body.innerHTML, /Checking stored prospective evidence/);
  assert.equal(section.dataset.state, "success");
  assert.equal(body.getAttribute("aria-busy"), undefined);
  release();
  await refresh;
  assert.match(body.innerHTML, /Consensus snapshots 56/);
  assert.match(body.innerHTML, /As-of <time datetime="2026-12-29T21:10:27Z" title="2026-12-29T21:10:27Z">Dec 29, 2026, 21:10 UTC<\/time>/);
  const prospectiveCall = calls.find((row) => row.path === "/api/research-desk/prospective-evidence");
  assert.equal(prospectiveCall.timeoutMs, CIO_PROSPECTIVE_TIMEOUT_MS);
});

test("failed prospective source leaves primary success and partial states unchanged", async () => {
  calls.length = 0;
  routes.clear();
  setPrimaryOk();
  routes.set("/api/research-desk/prospective-evidence", async () => fail("Not Found"));
  body.innerHTML = "";
  await refreshCioBriefing();
  assert.equal(section.dataset.state, "success");
  assert.match(body.innerHTML, /endpoint is unavailable/);
  assert.match(body.innerHTML, /No synthetic counts/);
  assert.doesNotMatch(body.innerHTML, /Consensus snapshots 56/);
  assert.doesNotMatch(body.innerHTML, /Which briefing feeds failed/);

  routes.set("/api/pending-trades", async () => fail("pending down"));
  await refreshCioBriefing();
  assert.equal(section.dataset.state, "partial");
  assert.match(body.innerHTML, /Pending queue feed is unavailable/);
  assert.match(body.innerHTML, /endpoint is unavailable/);
  assert.match(body.innerHTML, /role="status"/);
});

test("late prospective readiness cannot overwrite a newer Today refresh", async () => {
  calls.length = 0;
  routes.clear();
  setPrimaryOk();
  let first = true;
  routes.set("/api/research-desk/prospective-evidence", async () => {
    if (first) {
      first = false;
      await new Promise((resolve) => setTimeout(resolve, 50));
      return ok(
        loadedPayload({
          enrollment: {
            consensus_snapshots: 11,
            receipt_verified_snapshots: 0,
            provisional_snapshots: 11,
            candidate_events: 0,
            eligible_events: 0,
          },
        }),
      );
    }
    return ok(
      loadedPayload({
        enrollment: {
          consensus_snapshots: 22,
          receipt_verified_snapshots: 0,
          provisional_snapshots: 22,
          candidate_events: 0,
          eligible_events: 0,
        },
      }),
    );
  });
  body.innerHTML = "";
  const older = refreshCioBriefing();
  await new Promise((resolve) => setTimeout(resolve, 10));
  const newer = refreshCioBriefing();
  await Promise.all([older, newer]);
  assert.match(body.innerHTML, /Consensus snapshots 22/);
  assert.doesNotMatch(body.innerHTML, /Consensus snapshots 11/);
});
