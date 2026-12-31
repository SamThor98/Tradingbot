/**
 * Research Desk as-of contract: every dated request carries the selected cutoff,
 * and views that cannot answer for that date are withheld. Offline.
 */

import test from "node:test";
import assert from "node:assert/strict";

import {
  deskCutoffAllows,
  loadWatchlistMarketData,
  refreshResearchDeskTab,
  requestValuationPrefillCandidates,
  withDeskAsOf,
} from "../../webapp/static/panels/researchDesk.js";

function installDesk(query = "") {
  const nodes = new Map();
  const requests = [];
  let respond = () => ({ ok: false, error: "stubbed" });
  function node() {
    const attrs = {};
    return {
      attrs,
      value: "",
      innerHTML: "",
      dataset: {},
      style: {},
      classList: { toggle() {}, contains: () => false, add() {}, remove() {} },
      querySelector(sel) {
        const id = /^#([\w-]+)$/.exec(String(sel))?.[1];
        return id && this.innerHTML.includes(`id="${id}"`) ? el(id) : null;
      },
      querySelectorAll: () => [],
      insertAdjacentHTML(pos, html) {
        this.innerHTML = pos === "afterbegin" ? html + this.innerHTML : this.innerHTML + html;
      },
      addEventListener() {},
      removeEventListener() {},
      setAttribute(name, value) {
        attrs[name] = String(value);
      },
      removeAttribute(name) {
        delete attrs[name];
      },
      getAttribute: (name) => attrs[name] ?? null,
      appendChild() {},
      remove() {},
      focus() {},
      contains: () => false,
    };
  }
  const el = (id) => {
    if (!nodes.has(id)) nodes.set(id, node());
    return nodes.get(id);
  };
  const location = { href: `https://127.0.0.1:8182/${query}` };
  globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
  globalThis.window = { location, history: { state: null, replaceState() {} }, dispatchEvent: () => true, setInterval, clearInterval };
  globalThis.document = {
    documentElement: { dataset: {} },
    body: node(),
    head: node(),
    activeElement: null,
    getElementById: el,
    querySelector: () => null,
    querySelectorAll: () => [],
    createElement: node,
    addEventListener() {},
  };
  globalThis.fetch = async (path) => {
    requests.push(String(path));
    const body = respond(String(path));
    return { ok: body.ok === true, status: body.ok === true ? 200 : 400, headers: { get: () => null }, text: async () => JSON.stringify(body) };
  };
  return {
    el,
    requests,
    select(next) {
      location.href = `https://127.0.0.1:8182/${next}`;
    },
    respondWith(fn) {
      respond = fn;
    },
  };
}

const settle = () => new Promise((resolve) => setTimeout(resolve, 20));
const only = (requests, part) => requests.filter((path) => path.includes(part));
const cutoffOf = (path) => new URL(path, "https://x.test").searchParams.get("as_of");

const DATED_TABS = [
  ["drivers", "/driver-studies"],
  ["terrain", "/market-terrain"],
  ["sources", "/source-coverage"],
];

test("dated tabs send the selected as_of", async () => {
  for (const [tab, route] of DATED_TABS) {
    const desk = installDesk("?screen=research&as_of=2026-11-20");
    await refreshResearchDeskTab(tab);
    await settle();
    const sent = only(desk.requests, route);
    assert.equal(sent.length, 1, tab);
    assert.equal(cutoffOf(sent[0]), "2026-11-20", tab);
  }
});

test("dated tabs omit as_of when none is selected, so the server uses today", async () => {
  for (const [tab, route] of DATED_TABS) {
    const desk = installDesk("?screen=research");
    await refreshResearchDeskTab(tab);
    await settle();
    const sent = only(desk.requests, route);
    assert.equal(sent.length, 1, tab);
    assert.equal(cutoffOf(sent[0]), null, tab);
  }
});

test("a malformed as_of reaches the server as typed instead of becoming today", async () => {
  const desk = installDesk("?as_of=2026-02-30");
  await refreshResearchDeskTab("terrain");
  assert.equal(cutoffOf(only(desk.requests, "/market-terrain")[0]), "2026-02-30");
  assert.equal(withDeskAsOf("/x?a=1", "a&b=c"), "/x?a=1&as_of=a%26b%3Dc");
});

test("evidence fixed at 2026-12-29 is withheld for an earlier as_of", async () => {
  const fixed = [
    ["drivers", ["/relationship-study", "/tail-risk-evidence", "/industry-total-return-evidence"]],
    ["sources", ["/benchmark-qualification-evidence", "/data-repair-readiness"]],
    ["screener", ["/cached-screener"]],
  ];
  for (const [tab, routes] of fixed) {
    const early = installDesk("?as_of=2026-12-28");
    await refreshResearchDeskTab(tab);
    await settle();
    for (const route of routes) assert.deepEqual(only(early.requests, route), [], route);
    const onDate = installDesk("?as_of=2026-12-29");
    await refreshResearchDeskTab(tab);
    await settle();
    for (const route of routes) assert.ok(only(onDate.requests, route).length > 0, route);
  }
});

test("current-only tabs make no request for a past or malformed as_of", async () => {
  const tabs = { brief: "Brief", map: "Map", sectors: "Sectors", earnings: "Earnings", financing: "Financing", edge: "Edge", company: "Company", following: "Following", notes: "Notes", library: "Library" };
  for (const query of ["?ticker=AAPL&as_of=2026-11-20", "?ticker=AAPL&as_of=nope"]) {
    for (const [tab, name] of Object.entries(tabs)) {
      const desk = installDesk(query);
      await refreshResearchDeskTab(tab);
      await settle();
      // The weekly stage on Following does accept a date, so it may ask for the selected one.
      const undated = desk.requests.filter((path) => cutoffOf(path) !== "2026-11-20");
      assert.deepEqual(undated, [], `${tab} ${query}`);
      assert.match(desk.el(`research${name}Body`).innerHTML, /data-research-live-only="1"/, tab);
    }
  }
  const live = installDesk("");
  await refreshResearchDeskTab("brief");
  assert.equal(only(live.requests, "/api/research-desk/brief").length, 1);
});

test("changing as_of drops the earlier payload before the new one arrives", async () => {
  const desk = installDesk("");
  desk.respondWith((path) =>
    path.includes("/source-coverage")
      ? { ok: true, data: { status: "ok", as_of: "2026-12-30", sources: [{ id: "s", label: "LATER-ROW", section: "price_cache", status: "ok" }] } }
      : { ok: false, error: "stubbed" },
  );
  await refreshResearchDeskTab("sources");
  const body = desk.el("researchSourceCoverageBody");
  assert.match(body.innerHTML, /LATER-ROW/);
  desk.select("?as_of=2026-11-20");
  desk.respondWith(() => ({ ok: false, error: "stubbed" }));
  const pending = refreshResearchDeskTab("sources");
  assert.doesNotMatch(body.innerHTML, /LATER-ROW/);
  await pending;
  assert.doesNotMatch(body.innerHTML, /LATER-ROW/);
});

test("valuation prefill cannot ask for a date after the selected as_of", async () => {
  const desk = installDesk("?as_of=2026-11-20");
  await refreshResearchDeskTab("valuation");
  await requestValuationPrefillCandidates({ ticker: "AAPL", asOf: "2026-12-29" });
  assert.deepEqual(only(desk.requests, "/valuation-prefill"), []);
  await requestValuationPrefillCandidates({ ticker: "AAPL", asOf: "2026-11-20" });
  assert.equal(only(desk.requests, "/valuation-prefill").length, 1);
});

test("a watchlist request after the selected as_of says it was withheld", async () => {
  const desk = installDesk("?as_of=2026-11-20");
  assert.equal(await loadWatchlistMarketData({ tickers: ["AAPL"], asOf: "2026-12-29" }), null);
  await refreshResearchDeskTab("following");
  assert.deepEqual(only(desk.requests, "/watchlist-market-data"), []);
  assert.match(desk.el("researchFollowingWatchlistHost").innerHTML, /Withheld: this evidence is dated 2026-12-29/);
  await loadWatchlistMarketData({ tickers: ["AAPL"], asOf: "2026-11-20" });
  await refreshResearchDeskTab("following");
  assert.equal(only(desk.requests, "/watchlist-market-data").length, 1);
  assert.doesNotMatch(desk.el("researchFollowingWatchlistHost").innerHTML, /Withheld:/);
});

test("cutoff comparison is strict about dates", () => {
  assert.equal(deskCutoffAllows("2026-12-29", ""), true);
  assert.equal(deskCutoffAllows("2026-12-29", "2026-12-29"), true);
  assert.equal(deskCutoffAllows("2026-12-29", "2026-12-28"), false);
  assert.equal(deskCutoffAllows("2026-12-29", "garbage"), false);
});
