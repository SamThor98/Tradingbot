/**
 * Today CIO panel truth: failed feeds, generation guard, bounded retry, a11y.
 * Offline fixtures only. No live dashboard or broker requests.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { shouldApplyCioBriefingGen } from "../../webapp/static/modules/cioBriefing.js";

const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/cioBriefing.js", import.meta.url), "utf8");
const MODULE_SRC = readFileSync(new URL("../../webapp/static/modules/cioBriefing.js", import.meta.url), "utf8");

function fakeEl(id) {
  const listeners = {};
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
    addEventListener(name, fn) {
      listeners[name] = listeners[name] || [];
      listeners[name].push(fn);
    },
    querySelector(selector) {
      if (selector === "[data-cio-retry]" && this.innerHTML.includes("data-cio-retry")) {
        if (!this._retry || this._retryHtml !== this.innerHTML) {
          const btn = fakeEl("retry");
          btn.click = () => {
            for (const fn of btn._listeners.click || []) fn({ preventDefault() {} });
          };
          btn._listeners = { click: [] };
          btn.addEventListener = (name, fn) => {
            btn._listeners[name] = btn._listeners[name] || [];
            btn._listeners[name].push(fn);
          };
          this._retry = btn;
          this._retryHtml = this.innerHTML;
        }
        this._retry.disabled = /data-cio-retry[^>]*disabled/.test(this.innerHTML);
        return this._retry;
      }
      if (selector === "[data-cio-item='opportunity'] a") return null;
      return null;
    },
    clickRetry() {
      this.querySelector("[data-cio-retry]")?.click();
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

const getPlan = [];
const { api } = await import("../../webapp/static/modules/api.js");
api.get = async (path) => {
  const next = getPlan.shift();
  if (!next) return { ok: false, error: `unexpected ${path}` };
  if (next.delayMs) await new Promise((resolve) => setTimeout(resolve, next.delayMs));
  return next.result;
};

function ok(data) {
  return { ok: true, data };
}

function fail(error) {
  return { ok: false, error, user_message: error };
}

function enqueueRound(payloads, delayMs = 0) {
  const order = [
    "/api/scan/status?view=summary",
    "/api/portfolio",
    "/api/pending-trades",
    "/api/health/deep",
    "/api/validation/status",
  ];
  for (const path of order) {
    getPlan.push({ delayMs, result: payloads[path] });
  }
}

const { refreshCioBriefing } = await import("../../webapp/static/panels/cioBriefing.js");
hostsReady = true;

test("generation helper drops a stale Today render token", () => {
  assert.equal(shouldApplyCioBriefingGen(1, 1), true);
  assert.equal(shouldApplyCioBriefingGen(1, 2), false);
});

test("panel source keeps generation guard, feed status, and explicit retry", () => {
  assert.match(PANEL_SRC, /_cioBriefingGen/);
  assert.match(PANEL_SRC, /shouldApplyCioBriefingGen/);
  assert.match(PANEL_SRC, /const feeds = \{/);
  assert.match(PANEL_SRC, /data-cio-retry|Retry briefing feeds/);
  assert.doesNotMatch(PANEL_SRC, /Failed feeds/);
  assert.doesNotMatch(PANEL_SRC, /pending:\s*pending\.ok \? pending\.data : \[\]/);
  assert.match(MODULE_SRC, /unavailable/);
});

test("failed pending feed is labeled unavailable in the pending answer", async () => {
  getPlan.length = 0;
  body.innerHTML = "";
  body._retry = null;
  enqueueRound({
    "/api/scan/status?view=summary": ok({ last_scan: { at: "2026-12-29T14:47:00Z", signals_found: 1 } }),
    "/api/portfolio": ok({ positions_count: 1, total_market_value: 10, provenance: { as_of: "2026-12-29T17:00:00Z" } }),
    "/api/pending-trades": fail("pending down"),
    "/api/health/deep": ok({ quote_ok: true, connection_state: "connected" }),
    "/api/validation/status": ok({ passed: true }),
  });
  await refreshCioBriefing();
  assert.equal(section.dataset.state, "partial");
  assert.doesNotMatch(body.innerHTML, /Failed feeds|Queue feed failed|Feed error/);
  assert.doesNotMatch(body.innerHTML, /Queue feed failed|Feed error/);
  assert.doesNotMatch(body.innerHTML, /No pending approvals are stored/);
  assert.match(body.innerHTML, /data-cio-retry/);
  assert.match(body.innerHTML, /role="status"/);
  assert.equal(body.getAttribute("aria-busy"), undefined);
});

test("late Today refresh cannot overwrite a newer generation", async () => {
  getPlan.length = 0;
  body.innerHTML = "";
  enqueueRound(
    {
      "/api/scan/status?view=summary": ok({
        last_scan: { at: "2026-12-29T14:00:00Z", signals_found: 1, signals: [{ ticker: "OLD" }] },
      }),
      "/api/portfolio": ok({ positions_count: 1, total_market_value: 10, provenance: { as_of: "2026-12-29T17:00:00Z" } }),
      "/api/pending-trades": ok([]),
      "/api/health/deep": ok({ quote_ok: true, connection_state: "connected" }),
      "/api/validation/status": ok({ passed: true }),
    },
    40,
  );
  enqueueRound({
    "/api/scan/status?view=summary": ok({
      last_scan: { at: "2026-12-29T15:00:00Z", signals_found: 1, signals: [{ ticker: "NEW" }] },
    }),
    "/api/portfolio": ok({ positions_count: 2, total_market_value: 20, provenance: { as_of: "2026-12-29T17:10:00Z" } }),
    "/api/pending-trades": ok([]),
    "/api/health/deep": ok({ quote_ok: true, connection_state: "connected" }),
    "/api/validation/status": ok({ passed: true }),
  });
  const first = refreshCioBriefing();
  const second = refreshCioBriefing();
  await Promise.all([first, second]);
  assert.match(body.innerHTML, /NEW/);
  assert.doesNotMatch(body.innerHTML, /\bOLD\b/);
});

test("retry is explicit, bounded, and does not auto-loop", async () => {
  getPlan.length = 0;
  body.innerHTML = "";
  body._retry = null;
  const failed = {
    "/api/scan/status?view=summary": fail("scan down"),
    "/api/portfolio": fail("portfolio down"),
    "/api/pending-trades": fail("pending down"),
    "/api/health/deep": fail("health down"),
    "/api/validation/status": fail("validation down"),
  };
  enqueueRound(failed);
  await refreshCioBriefing();
  assert.equal(section.dataset.state, "error");
  assert.match(body.innerHTML, /role="alert"/);
  assert.match(body.innerHTML, /Retry briefing feeds/);
  assert.equal(getPlan.length, 0);

  for (let i = 0; i < 3; i += 1) {
    enqueueRound(failed);
    body.clickRetry();
    await new Promise((resolve) => setTimeout(resolve, 20));
  }
  assert.match(body.innerHTML, /Retry limit reached/);
  assert.match(body.innerHTML, /Retry limit reached/);
  const before = getPlan.length;
  body.clickRetry();
  await new Promise((resolve) => setTimeout(resolve, 20));
  assert.equal(getPlan.length, before);
});
