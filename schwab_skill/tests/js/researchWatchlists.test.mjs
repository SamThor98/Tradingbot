import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  MAX_COMPARE,
  MAX_GROUPS,
  MAX_MEMBERS_PER_GROUP,
  RESEARCH_WATCHLISTS_KIND,
  UNKNOWN,
  applyWatchlistEvent,
  bindResearchWatchlists,
  createEmptyWatchlistCollection,
  createWatchlistSession,
  downloadWatchlistCollection,
  normalizeEvidenceClock,
  parseWatchlistCollectionText,
  researchWatchlistsHtml,
  serializeWatchlistCollection,
  latestEvidenceClock,
  verifyWatchlistMarketPayload,
  watchlistMarketRequest,
  watchlistMarketTickers,
} from "../../webapp/static/modules/researchWatchlists.js";

function operatorMarketPayload(tickers, asOf, rows) {
  return {
    schema_id: "research_watchlist_market_data_v1",
    audience: "operator",
    authorized: true,
    status: "ok",
    as_of: asOf,
    tickers: [...tickers],
    rows,
  };
}

function measuredRow(ticker, asOf, close) {
  return {
    ticker,
    close,
    close_date: asOf,
    missing: false,
    stale: false,
    cutoff: asOf,
    price_basis: "split_adjusted_close",
    horizons: { 1: { status: "ok", vs_spy_pp: 0.25 }, 5: { status: "unavailable" }, 20: { status: "unavailable" } },
    provenance: { relpath: `eod/${ticker}.csv`, sha256: "abc123", price_basis: "split_adjusted_close" },
  };
}

const CSS = readFileSync(new URL("../../webapp/static/researchWatchlists.css", import.meta.url), "utf8");
const SRC = readFileSync(new URL("../../webapp/static/modules/researchWatchlists.js", import.meta.url), "utf8");

function fakeRoot() {
  const listeners = { click: [], input: [], change: [], submit: [] };
  return {
    addEventListener(type, fn) {
      listeners[type].push(fn);
    },
    removeEventListener(type, fn) {
      listeners[type] = (listeners[type] || []).filter((item) => item !== fn);
    },
    dispatch(type, event) {
      for (const fn of listeners[type] || []) fn(event);
    },
  };
}

function attrTarget(attrs) {
  return {
    value: attrs.value,
    files: attrs.files,
    id: attrs.id,
    getAttribute(name) {
      return attrs[name] ?? null;
    },
    closest(selector) {
      const match = selector.match(/^\[([^\]]+)\]$/);
      if (!match) return null;
      const key = match[1];
      return attrs[key] != null ? this : null;
    },
    querySelector(selector) {
      const id = selector.match(/#([A-Za-z0-9_-]+)/)?.[1];
      return id && attrs.fields?.[id] ? { value: attrs.fields[id] } : null;
    },
  };
}

function seedTwoNames() {
  let state = createEmptyWatchlistCollection();
  state = applyWatchlistEvent(state, { type: "addGroup", name: "Quality" }).state;
  const groupId = state.groups[0].id;
  state = applyWatchlistEvent(state, { type: "addMember", groupId, ticker: "aaa" }).state;
  state = applyWatchlistEvent(state, { type: "addMember", groupId, ticker: "BBB" }).state;
  state = applyWatchlistEvent(state, {
    type: "updateMember",
    groupId,
    ticker: "AAA",
    identity: { name: "Alpha Co", sector: "Tech", industry: "Software", exchange: "XNAS" },
    note: "User thesis A",
  }).state;
  state = applyWatchlistEvent(state, {
    type: "addEvidence",
    groupId,
    ticker: "AAA",
    label: "10-K note",
    asOf: "2026-12-20",
    note: "User-entered observation",
  }).state;
  return { state, groupId };
}

test("empty collection stays blank and does not invent tickers or clocks", () => {
  const html = researchWatchlistsHtml(createEmptyWatchlistCollection());
  assert.match(html, /No groups yet/);
  assert.match(html, /In-memory collection/);
  assert.doesNotMatch(html, /NTCT|AAPL|last_close/i);
  assert.match(html, /does not load prices, peer medians, or consensus/);
  assert.match(html, /does not replace the US scanner/);
});

test("user-entered identity, notes, and evidence clocks round-trip without auto timestamps", () => {
  const { state, groupId } = seedTwoNames();
  const member = state.groups[0].members.find((row) => row.ticker === "AAA");
  assert.equal(member.identity.name, "Alpha Co");
  assert.equal(member.note, "User thesis A");
  assert.equal(member.evidence[0].asOf, "2026-12-20");
  const blankClock = applyWatchlistEvent(state, {
    type: "addEvidence",
    groupId,
    ticker: "BBB",
    label: "Review later",
    asOf: "",
    note: "Clock not entered",
  });
  assert.equal(blankClock.ok, true);
  const bbb = blankClock.state.groups[0].members.find((row) => row.ticker === "BBB");
  assert.equal(bbb.evidence[0].asOf, null);
  const html = researchWatchlistsHtml(blankClock.state);
  assert.match(html, /Alpha Co/);
  assert.match(html, /2026-12-20/);
  assert.match(html, new RegExp(UNKNOWN));
});

test("invalid tickers, clocks, and caps fail closed", () => {
  let state = createEmptyWatchlistCollection();
  for (let i = 1; i <= MAX_GROUPS; i += 1) {
    const added = applyWatchlistEvent(state, { type: "addGroup", name: `Group ${i}` });
    assert.equal(added.ok, true);
    state = added.state;
  }
  const overflow = applyWatchlistEvent(state, { type: "addGroup", name: "Overflow" });
  assert.equal(overflow.ok, false);
  const groupId = state.groups[0].id;
  assert.equal(applyWatchlistEvent(state, { type: "addMember", groupId, ticker: "??" }).ok, false);
  assert.equal(normalizeEvidenceClock("2026-13-40").ok, false);
  assert.equal(normalizeEvidenceClock("yesterday").ok, false);
  assert.equal(normalizeEvidenceClock("2026-12-20T15:00:00").ok, false);
  assert.equal(normalizeEvidenceClock("2026-12-20T15:00:00Z").ok, true);
  for (let i = 0; i < MAX_MEMBERS_PER_GROUP; i += 1) {
    const ticker = `T${String(i).padStart(2, "0")}`;
    const added = applyWatchlistEvent(state, { type: "addMember", groupId, ticker });
    assert.equal(added.ok, true, ticker);
    state = added.state;
  }
  assert.equal(applyWatchlistEvent(state, { type: "addMember", groupId, ticker: "ZZZZ" }).ok, false);
});

test("comparison uses only user-entered fields and requires two names", () => {
  const { state, groupId } = seedTwoNames();
  let next = applyWatchlistEvent(state, { type: "toggleCompare", groupId, ticker: "AAA" }).state;
  let html = researchWatchlistsHtml(next);
  assert.match(html, /Select two to/);
  next = applyWatchlistEvent(next, { type: "toggleCompare", groupId, ticker: "BBB" }).state;
  html = researchWatchlistsHtml(next);
  assert.match(html, /Cross-company comparison/);
  assert.match(html, /User thesis A/);
  assert.match(html, /User-entered comparison, not a market snapshot/);
  assert.doesNotMatch(html, /P\/E|EV \/ revenue|Sharadar|last close/i);
  next = applyWatchlistEvent(next, { type: "addMember", groupId, ticker: "CCC" }).state;
  next = applyWatchlistEvent(next, { type: "toggleCompare", groupId, ticker: "CCC" }).state;
  next = applyWatchlistEvent(next, { type: "addMember", groupId, ticker: "DDD" }).state;
  next = applyWatchlistEvent(next, { type: "toggleCompare", groupId, ticker: "DDD" }).state;
  next = applyWatchlistEvent(next, { type: "addMember", groupId, ticker: "EEE" }).state;
  const capped = applyWatchlistEvent(next, { type: "toggleCompare", groupId, ticker: "EEE" });
  assert.equal(capped.ok, false);
  assert.equal(capped.state.compareKeys.length, MAX_COMPARE);
});

test("explicit JSON export and confirmed import replace memory only after preview", () => {
  const { state } = seedTwoNames();
  const text = serializeWatchlistCollection(state);
  const parsed = JSON.parse(text);
  assert.equal(parsed.kind, RESEARCH_WATCHLISTS_KIND);
  assert.equal(parsed.groups[0].members[0].note, "User thesis A");
  const session = createWatchlistSession();
  const preview = session.handlers().onImportText(text);
  assert.equal(preview.ok, true);
  assert.equal(session.getState().groups.length, 0);
  const confirmed = session.handlers().onImportConfirm();
  assert.equal(confirmed.ok, true);
  assert.equal(session.getState().groups[0].members.length, 2);
  const exported = downloadWatchlistCollection(session.getState());
  assert.equal(exported.downloaded, false);
  assert.match(exported.text, /research_watchlist_collection/);
});

test("import rejects URLs, oversized text, portfolio fields, and unconfirmed replacement", () => {
  assert.equal(parseWatchlistCollectionText("https://example.invalid/watchlists.json").ok, false);
  assert.equal(parseWatchlistCollectionText("{").ok, false);
  assert.equal(parseWatchlistCollectionText("x".repeat(100001)).ok, false);
  const poisoned = {
    schemaVersion: 1,
    kind: RESEARCH_WATCHLISTS_KIND,
    holdings: [{ ticker: "AAA" }],
    groups: [],
  };
  assert.equal(parseWatchlistCollectionText(JSON.stringify(poisoned)).ok, false);
  const session = createWatchlistSession();
  session.handlers().onAddGroup("Keep");
  session.handlers().onImportText(serializeWatchlistCollection(seedTwoNames().state));
  session.handlers().onImportCancel();
  assert.equal(session.getState().groups[0].name, "Keep");
});

test("renderer escapes user values and keeps company links local", () => {
  let state = createEmptyWatchlistCollection();
  state = applyWatchlistEvent(state, { type: "addGroup", name: `<img src=x onerror=alert(1)>` }).state;
  const groupId = state.groups[0].id;
  state = applyWatchlistEvent(state, { type: "addMember", groupId, ticker: "AAA" }).state;
  state = applyWatchlistEvent(state, {
    type: "updateMember",
    groupId,
    ticker: "AAA",
    identity: { name: `<script>alert(1)</script>` },
    note: `"quoted" & note`,
  }).state;
  const html = researchWatchlistsHtml(state);
  assert.doesNotMatch(html, /<script>alert\(1\)<\/script>/);
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
  assert.match(html, /&quot;quoted&quot; &amp; note/);
  assert.match(html, /\/\?screen=research&amp;section=company&amp;ticker=AAA/);
  assert.match(html, /target="_blank"/);
  assert.match(html, /rel="noopener noreferrer"/);
  assert.match(html, /aria-pressed="true"/);
  assert.doesNotMatch(html, /role="tab"/);
});

test("binder emits group, compare, export, and import preview actions", () => {
  const root = fakeRoot();
  const seen = [];
  bindResearchWatchlists(root, {
    onAddGroup: (name) => seen.push(["group", name]),
    onToggleCompare: (payload) => seen.push(["compare", payload.ticker]),
    onExport: () => seen.push(["export"]),
    onImportText: (text) => seen.push(["import", text]),
    onFilterChange: (query) => seen.push(["filter", query]),
    onMarketCutoff: (asOf) => seen.push(["cutoff", asOf]),
    onRequestMarketData: ({ asOf }) => seen.push(["market", asOf]),
  });
  root.dispatch("submit", {
    preventDefault() {},
    target: attrTarget({ "data-rw-group-form": "", fields: { rwGroupName: "Income" } }),
  });
  root.dispatch("change", { target: attrTarget({ "data-rw-compare": "AAA", "data-rw-group": "g1" }) });
  root.dispatch("click", { target: attrTarget({ "data-rw-export": "" }) });
  root.dispatch("submit", {
    preventDefault() {},
    target: attrTarget({ "data-rw-import-form": "", fields: { rwImportText: "{\"kind\":\"research_watchlist_collection\"}" } }),
  });
  root.dispatch("input", { target: { id: "rwFilter", value: "alp" } });
  root.dispatch("input", { target: { id: "rwMarketCutoff", value: "2026-12-28" } });
  root.dispatch("submit", {
    preventDefault() {},
    target: attrTarget({ "data-rw-market-form": "", fields: { rwMarketCutoff: "2026-12-29" } }),
  });
  assert.deepEqual(seen, [
    ["group", "Income"],
    ["compare", "AAA"],
    ["export"],
    ["import", "{\"kind\":\"research_watchlist_collection\"}"],
    ["filter", "alp"],
    ["cutoff", "2026-12-28"],
    ["cutoff", "2026-12-29"],
    ["market", "2026-12-29"],
  ]);
});

test("host-injected cache payload stays separate from user notes and Unknown when missing", async () => {
  const seeded = seedTwoNames();
  const selected = applyWatchlistEvent(seeded.state, { type: "selectMember", groupId: seeded.groupId, ticker: "AAA" }).state;
  const emptyHtml = researchWatchlistsHtml(selected);
  assert.match(emptyHtml, /Cached market fields/);
  assert.match(emptyHtml, /User-entered notes stay in the panel above/);
  assert.match(emptyHtml, /User thesis A/);
  assert.doesNotMatch(emptyHtml, /343\.40/);
  const session = createWatchlistSession({
    loadMarketData: async ({ tickers, asOf }) =>
      operatorMarketPayload(
        tickers,
        asOf,
        tickers.map((ticker) =>
          ticker === "AAA"
            ? measuredRow(ticker, asOf, 10.5)
            : {
                ticker,
                close: null,
                close_date: null,
                missing: true,
                stale: null,
                cutoff: asOf,
                price_basis: "split_adjusted_close",
                horizons: {},
                provenance: null,
              },
        ),
      ),
  });
  session.handlers().onAddGroup("Quality");
  session.handlers().onAddMember({ groupId: session.getState().groups[0].id, ticker: "AAA" });
  session.handlers().onAddMember({ groupId: session.getState().groups[0].id, ticker: "BBB" });
  session.handlers().onUpdateMember({
    groupId: session.getState().groups[0].id,
    ticker: "AAA",
    note: "Keep this note private",
  });
  session.handlers().onSelectMember({ groupId: session.getState().groups[0].id, ticker: "AAA" });
  session.handlers().onMarketCutoff("2026-12-29");
  const loaded = await session.handlers().onRequestMarketData();
  assert.equal(loaded.ok, true);
  const html = researchWatchlistsHtml(session.getState(), session.getUi());
  assert.match(html, /Keep this note private/);
  assert.match(html, /10\.50/);
  assert.match(html, /eod\/AAA\.csv/);
  assert.match(html, /abc123/);
  assert.match(html, /0\.25 pp/);
  assert.match(html, /missing/);
  assert.match(html, /aligned to cached SPY/);
  assert.match(html, /Requested 2 of 2 collection names/);
  assert.equal(watchlistMarketTickers(session.getState()).join(","), "AAA,BBB");
});

test("cache request fails closed without cutoff or host loader", async () => {
  const session = createWatchlistSession();
  session.handlers().onAddGroup("Quality");
  session.handlers().onAddMember({ groupId: "g1", ticker: "AAA" });
  const noCutoff = await session.handlers().onRequestMarketData();
  assert.equal(noCutoff.ok, false);
  session.handlers().onMarketCutoff("2026-12-29");
  const noHost = await session.handlers().onRequestMarketData();
  assert.equal(noHost.ok, false);
  assert.match(session.getUi().marketError, /Host has not injected/);
});

test("typed cutoff change clears stale numeric payload", async () => {
  const session = createWatchlistSession({
    loadMarketData: async ({ tickers, asOf }) =>
      operatorMarketPayload(
        tickers,
        asOf,
        tickers.map((ticker) => measuredRow(ticker, asOf, 10.5)),
      ),
  });
  session.handlers().onAddGroup("Quality");
  session.handlers().onAddMember({ groupId: session.getState().groups[0].id, ticker: "AAA" });
  session.handlers().onMarketCutoff("2026-12-29");
  assert.equal((await session.handlers().onRequestMarketData()).ok, true);
  assert.match(researchWatchlistsHtml(session.getState(), session.getUi()), /10\.50/);
  session.handlers().onMarketCutoff("2026-12-28");
  const html = researchWatchlistsHtml(session.getState(), session.getUi());
  assert.equal(session.getUi().marketPayload, null);
  assert.doesNotMatch(html, /10\.50/);
  assert.match(html, /Unknown/);
});

test("async out-of-order cache responses keep the latest generation only", async () => {
  const pending = [];
  const session = createWatchlistSession({
    loadMarketData: ({ tickers, asOf, generation }) =>
      new Promise((resolve) => {
        pending.push({ tickers, asOf, generation, resolve });
      }),
  });
  session.handlers().onAddGroup("Quality");
  session.handlers().onAddMember({ groupId: session.getState().groups[0].id, ticker: "AAA" });
  session.handlers().onMarketCutoff("2026-12-28");
  const first = session.handlers().onRequestMarketData();
  session.handlers().onMarketCutoff("2026-12-29");
  const second = session.handlers().onRequestMarketData();
  pending[1].resolve(
    operatorMarketPayload(pending[1].tickers, pending[1].asOf, [measuredRow("AAA", pending[1].asOf, 11.25)]),
  );
  const latest = await second;
  pending[0].resolve(
    operatorMarketPayload(pending[0].tickers, pending[0].asOf, [measuredRow("AAA", pending[0].asOf, 10.5)]),
  );
  const stale = await first;
  assert.equal(latest.ok, true);
  assert.equal(stale.discarded, true);
  const html = researchWatchlistsHtml(session.getState(), session.getUi());
  assert.match(html, /11\.25/);
  assert.doesNotMatch(html, /10\.50/);
  assert.equal(session.getUi().marketPayload.as_of, "2026-12-29");
});

test("market payload verifier rejects mixed cutoff, future dates, and wrong basis", () => {
  const request = { generation: 1, asOf: "2026-12-29", tickers: ["AAA"] };
  const good = operatorMarketPayload(["AAA"], "2026-12-29", [measuredRow("AAA", "2026-12-29", 10.5)]);
  assert.equal(verifyWatchlistMarketPayload(good, request).ok, true);
  assert.equal(verifyWatchlistMarketPayload({ ...good, audience: "tenant" }, request).ok, false);
  assert.equal(verifyWatchlistMarketPayload({ ...good, as_of: "2026-12-28" }, request).ok, false);
  assert.equal(
    verifyWatchlistMarketPayload(
      operatorMarketPayload(["AAA"], "2026-12-29", [{ ...measuredRow("AAA", "2026-12-30", 10.5), close_date: "2026-12-30" }]),
      request,
    ).ok,
    false,
  );
  assert.equal(
    verifyWatchlistMarketPayload(
      operatorMarketPayload(["AAA"], "2026-12-29", [{ ...measuredRow("AAA", "2026-12-29", 10.5), price_basis: "raw_close" }]),
      request,
    ).ok,
    false,
  );
});

test("selected-group request reports omitted names without calling them missing", () => {
  let state = createEmptyWatchlistCollection();
  state = applyWatchlistEvent(state, { type: "addGroup", name: "Core" }).state;
  const core = state.groups[0].id;
  state = applyWatchlistEvent(state, { type: "addMember", groupId: core, ticker: "AAA" }).state;
  state = applyWatchlistEvent(state, { type: "addGroup", name: "Satellites" }).state;
  const sat = state.groups[1].id;
  state = applyWatchlistEvent(state, { type: "addMember", groupId: sat, ticker: "BBB" }).state;
  state = applyWatchlistEvent(state, { type: "selectGroup", id: core }).state;
  const request = watchlistMarketRequest(state);
  assert.deepEqual(request.tickers, ["AAA"]);
  assert.equal(request.requested, 1);
  assert.equal(request.total, 2);
  assert.equal(request.omitted, 1);
  const html = researchWatchlistsHtml(state);
  assert.match(html, /Requested 1 of 2 collection names from selected group Core/);
  assert.match(html, /1 omitted name is not missing cache rows/);
});

test("strict import rejects nested forbidden keys, duplicate evidence ids, and nonarray shapes", () => {
  const base = JSON.parse(serializeWatchlistCollection(seedTwoNames().state));
  const nested = structuredClone(base);
  nested.groups[0].members[0].quotes = [{ last: 1 }];
  assert.equal(parseWatchlistCollectionText(JSON.stringify(nested)).ok, false);
  const dup = structuredClone(base);
  dup.groups[0].members[0].evidence.push({ ...dup.groups[0].members[0].evidence[0] });
  assert.equal(parseWatchlistCollectionText(JSON.stringify(dup)).ok, false);
  const nonarray = structuredClone(base);
  nonarray.groups[0].members = { ticker: "AAA" };
  assert.equal(parseWatchlistCollectionText(JSON.stringify(nonarray)).ok, false);
  const extra = structuredClone(base);
  extra.groups[0].members[0].broker = "none";
  assert.equal(parseWatchlistCollectionText(JSON.stringify(extra)).ok, false);
});

test("evidence clocks reject unreal timestamp dates and compare UTC offsets not lexical order", () => {
  assert.equal(normalizeEvidenceClock("2026-02-30T00:00:00Z").ok, false);
  assert.equal(normalizeEvidenceClock("2026-12-20").ok, true);
  assert.equal(normalizeEvidenceClock("2026-12-20").value, "2026-12-20");
  const latest = latestEvidenceClock([
    { asOf: "2026-12-21T03:00:00Z" },
    { asOf: "2026-12-20T23:00:00-05:00" },
  ]);
  assert.equal(latest, "2026-12-20T23:00:00-05:00");
});

test("membership change clears cached payload so notes stay in memory", async () => {
  const session = createWatchlistSession({
    loadMarketData: async ({ tickers, asOf }) =>
      operatorMarketPayload(
        tickers,
        asOf,
        tickers.map((ticker) => measuredRow(ticker, asOf, 10.5)),
      ),
  });
  session.handlers().onAddGroup("Quality");
  const groupId = session.getState().groups[0].id;
  session.handlers().onAddMember({ groupId, ticker: "AAA" });
  session.handlers().onUpdateMember({ groupId, ticker: "AAA", note: "Keep this note private" });
  session.handlers().onMarketCutoff("2026-12-29");
  await session.handlers().onRequestMarketData();
  session.handlers().onAddMember({ groupId, ticker: "BBB" });
  assert.equal(session.getUi().marketPayload, null);
  session.handlers().onSelectMember({ groupId, ticker: "AAA" });
  const html = researchWatchlistsHtml(session.getState(), session.getUi());
  assert.match(html, /Keep this note private/);
  assert.doesNotMatch(html, /10\.50/);
});

test("source stays local: no fetch, storage, portfolio reads, or auto persistence", () => {
  assert.doesNotMatch(SRC, /\bfetch\s*\(/);
  assert.doesNotMatch(SRC, /localStorage|sessionStorage|indexedDB|XMLHttpRequest|sendBeacon/);
  assert.doesNotMatch(SRC, /\/api\/portfolio|\/api\/research-desk\/following/);
  assert.match(SRC, /No module fetch, no auto persistence, no sharing/);
  assert.doesNotMatch(SRC, /\bfetch\s*\(/);
  assert.match(CSS, /@media \(max-width: 768px\)/);
  assert.match(CSS, /:focus-visible/);
  assert.match(CSS, /overflow-x: auto/);
});
