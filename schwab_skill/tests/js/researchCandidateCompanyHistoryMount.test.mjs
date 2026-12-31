/**
 * Mounted expanded candidate company history in the Research desk and ticker context.
 * Offline fixtures only. No 8182/8183.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  beginTickerContextFromScreener,
  invalidateTickerContextForDirectCompany,
  loadTickerContextCompanyHistory,
  navigateTickerContextDestination,
  refreshCompanyDesk,
  refreshResearchDeskTab,
} from "../../webapp/static/panels/researchDesk.js";

const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");

function load(root, name) {
  return JSON.parse(readFileSync(new URL(`../fixtures/js_envelopes/${root}/${name}`, import.meta.url), "utf8"));
}

const SCREENER = load("report107_ticker_context_host", "cached_screener_actual.json").data;
const AAPL_HISTORY = load("report107_ticker_context_host", "company_history_aapl.json").data;
const CANDIDATES = Object.fromEntries(
  ["msft", "cat", "amzn", "avgo", "amd", "meta", "googl", "wmt"].map((name) => [
    name.toUpperCase(),
    load("report110_candidate_history_renderer", `${name}_operator.json`),
  ]),
);
const TENANT_MSFT = load("report110_candidate_history_renderer", "tenant_msft.json");

function installHostDom() {
  const nodes = new Map();
  function el(id) {
    if (!nodes.has(id)) {
      nodes.set(id, {
        id,
        value: "",
        innerHTML: "",
        dataset: {},
        classList: { toggle() {}, contains() { return false; }, add() {}, remove() {} },
        children: [],
        querySelector(sel) {
          const key = String(sel || "");
          if (key.includes("researchCompanyOperatingHistoryHost")) {
            if (!this.innerHTML.includes("researchCompanyOperatingHistoryHost")) return null;
            if (!this._historyHost) {
              const body = this;
              this._historyHost = {
                querySelector(inner) {
                  if (String(inner).includes("data-rtc-load-history") && this.innerHTML.includes("data-rtc-load-history")) {
                    return { addEventListener() {} };
                  }
                  return null;
                },
                querySelectorAll() { return []; },
              };
              Object.defineProperty(this._historyHost, "innerHTML", {
                get() { return body._historyHtml || ""; },
                set(html) {
                  body._historyHtml = html;
                  body.innerHTML = `${body.innerHTML.replace(/<div id="researchCompanyOperatingHistoryHost"[\s\S]*$/, "")}<div id="researchCompanyOperatingHistoryHost" data-research-company-operating-history-host="1">${html}</div>`;
                },
              });
            }
            return this._historyHost;
          }
          return null;
        },
        querySelectorAll() { return []; },
        insertAdjacentHTML(_pos, html) { this.innerHTML += html; },
        addEventListener() {},
        removeEventListener() {},
        setAttribute() {},
        getAttribute() { return null; },
        focus() {},
        contains() { return false; },
      });
    }
    return nodes.get(id);
  }
  globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
  globalThis.window = {
    location: { href: "https://127.0.0.1:8767/" },
    history: { state: null, replaceState() {} },
    dispatchEvent() { return true; },
    setInterval,
    clearInterval,
  };
  globalThis.document = {
    documentElement: { dataset: { colorTheme: "light" } },
    body: { dataset: {}, classList: { contains() { return false; } } },
    head: { appendChild() {} },
    activeElement: null,
    getElementById: (id) => el(id),
    querySelector: () => null,
    querySelectorAll: () => [],
    createElement: () => ({ rel: "", href: "", setAttribute() {}, dataset: {} }),
    addEventListener() {},
  };
  return { el };
}

function historyHtml(el) {
  return el("researchCompanyBody")._historyHtml || "";
}

async function settle() {
  for (let i = 0; i < 20; i += 1) await new Promise((resolve) => setTimeout(resolve, 5));
}

function mockFetch(handler) {
  const calls = [];
  const prior = globalThis.fetch;
  globalThis.fetch = async (path) => {
    const url = String(path);
    calls.push(url);
    const data = handler(url);
    if (data === 404) return { ok: false, status: 404, text: async () => JSON.stringify({ ok: false, error: "missing" }) };
    return { ok: true, status: 200, text: async () => JSON.stringify({ ok: true, data }) };
  };
  return { calls, restore: () => { globalThis.fetch = prior; } };
}

test("Research desk host references the candidate renderer and the candidate ticker-context policy", () => {
  assert.match(PANEL_SRC, /from "\.\.\/modules\/researchCandidateCompanyHistory\.js"/);
  assert.match(PANEL_SRC, /from "\.\.\/modules\/researchTickerContextCandidatePolicy\.js"/);
  assert.match(PANEL_SRC, /researchCandidateCompanyHistory\.css/);
  assert.doesNotMatch(PANEL_SRC, /from "\.\.\/modules\/researchTickerContext\.js"/);
});

test("direct Company search renders candidate history for each of the eight reviewed companies", async () => {
  for (const [ticker, envelope] of Object.entries(CANDIDATES)) {
    const { el } = installHostDom();
    invalidateTickerContextForDirectCompany();
    el("researchCompanyTicker").value = ticker;
    const mock = mockFetch((url) => {
      if (url.startsWith(`/api/research-desk/company/${ticker}`)) return { ticker, found: true };
      if (url === `/api/research-desk/candidate-company-operating-history?ticker=${ticker}&as_of=2026-12-29`) return envelope;
      return 404;
    });
    try {
      await refreshCompanyDesk(ticker);
      await settle();
      assert.equal(
        mock.calls.some((url) => url === `/api/research-desk/candidate-company-operating-history?ticker=${ticker}&as_of=2026-12-29`),
        true,
        ticker,
      );
      assert.equal(mock.calls.some((url) => url.startsWith("/api/research-desk/company-operating-history")), false, ticker);
      const html = historyHtml(el);
      assert.match(html, /research-candidate-company-history/, ticker);
      assert.match(html, new RegExp(`data-rcch-ticker="${ticker}"`), ticker);
    } finally {
      mock.restore();
    }
  }
});

test("unknown candidate metrics stay Unknown and are not drawn as zero", async () => {
  const { el } = installHostDom();
  invalidateTickerContextForDirectCompany();
  el("researchCompanyTicker").value = "WMT";
  const mock = mockFetch((url) => {
    if (url.startsWith("/api/research-desk/company/WMT")) return { ticker: "WMT", found: true };
    if (url.includes("candidate-company-operating-history?ticker=WMT")) return CANDIDATES.WMT;
    return 404;
  });
  try {
    await refreshCompanyDesk("WMT");
    await settle();
    const html = historyHtml(el);
    assert.match(html, /Unknown/);
    assert.doesNotMatch(html, />\s*0m\s*</);
  } finally {
    mock.restore();
  }
});

test("direct AAPL search still uses the original three-name route", async () => {
  const { el } = installHostDom();
  invalidateTickerContextForDirectCompany();
  el("researchCompanyTicker").value = "AAPL";
  const mock = mockFetch((url) => {
    if (url.startsWith("/api/research-desk/company/AAPL")) return { ticker: "AAPL", found: true };
    if (url === "/api/research-desk/company-operating-history?ticker=AAPL&as_of=2026-12-29") return AAPL_HISTORY;
    return 404;
  });
  try {
    await refreshCompanyDesk("AAPL");
    await settle();
    assert.equal(mock.calls.some((url) => url.includes("candidate-company-operating-history")), false);
    assert.match(historyHtml(el), /research-company-operating-history/);
  } finally {
    mock.restore();
  }
});

test("unavailable or tenant candidate payloads fail closed without quarters", async () => {
  for (const bad of [
    TENANT_MSFT,
    { schema_id: "research_company_operating_history_v1", ok: false, status: "unavailable", reason: "reviewed_adapter_hash_mismatch", quarters: [], receipts: [] },
    { ...CANDIDATES.MSFT, ticker: "CAT" },
  ]) {
    const { el } = installHostDom();
    invalidateTickerContextForDirectCompany();
    el("researchCompanyTicker").value = "MSFT";
    const mock = mockFetch((url) => {
      if (url.startsWith("/api/research-desk/company/MSFT")) return { ticker: "MSFT", found: true };
      if (url.includes("candidate-company-operating-history")) return bad;
      return 404;
    });
    try {
      await refreshCompanyDesk("MSFT");
      await settle();
      const html = historyHtml(el);
      assert.doesNotMatch(html, /data-rcch-ticker="MSFT"/);
      assert.doesNotMatch(html, /92,279m/);
    } finally {
      mock.restore();
    }
  }
});

test("carried candidate Company History waits for explicit Load and then uses the candidate route", async () => {
  const { el } = installHostDom();
  const mock = mockFetch((url) => {
    if (url === "/api/research-desk/candidate-company-operating-history?ticker=META&as_of=2026-12-29") return CANDIDATES.META;
    return 404;
  });
  try {
    const started = beginTickerContextFromScreener({ selectedTicker: "META", envelope: SCREENER });
    assert.equal(started.ok, true, started.reason);
    const moved = await navigateTickerContextDestination("company-history");
    assert.equal(moved.ok, true, moved.reason);
    await refreshResearchDeskTab("company");
    await settle();
    assert.equal(mock.calls.some((url) => url.includes("company-operating-history")), false);
    assert.match(el("researchCompanyBody").innerHTML, /data-rtc-load-history="META"/);
    const loaded = await loadTickerContextCompanyHistory();
    assert.equal(loaded?.ticker, "META");
    assert.equal(
      mock.calls.filter((url) => url === "/api/research-desk/candidate-company-operating-history?ticker=META&as_of=2026-12-29").length,
      1,
    );
    assert.match(historyHtml(el), /data-rcch-ticker="META"/);
  } finally {
    mock.restore();
  }
});

test("GOOG and ASML are not substituted and never request candidate history", async () => {
  for (const ticker of ["GOOG", "ASML"]) {
    installHostDom();
    const mock = mockFetch(() => 404);
    try {
      beginTickerContextFromScreener({ selectedTicker: ticker, envelope: SCREENER });
      await navigateTickerContextDestination("company-history");
      await loadTickerContextCompanyHistory();
      await settle();
      assert.equal(mock.calls.some((url) => url.includes("candidate-company-operating-history")), false, ticker);
      assert.equal(mock.calls.some((url) => url.includes("ticker=GOOGL")), false, ticker);
    } finally {
      mock.restore();
    }
  }
});
