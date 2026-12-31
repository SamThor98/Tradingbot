/**
 * Report 95 UI redteam: CSV, classify, path pin, identity, focus/tab.
 * Actual stored route payload only. No network, no dashboard reload, no data mutation.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  bindCachedScreener,
  cachedScreenerClassifiedView,
  cachedScreenerPath,
  cachedScreenerRows,
  captureCachedScreenerFocus,
  classifyCachedScreenerPayload,
  csvCell,
  evaluateCachedScreener,
  exportCachedScreener,
  focusCachedScreenerDetail,
  inspectCachedScreenerIdentity,
  renderCachedScreener,
  restoreCachedScreenerFocus,
  restoreCachedScreenerTickerFocus,
} from "../../webapp/static/modules/researchCachedScreener.js";

const PANEL_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");
const MODULE_SRC = readFileSync(new URL("../../webapp/static/modules/researchCachedScreener.js", import.meta.url), "utf8");
const ACTUAL = JSON.parse(
  readFileSync(
    new URL("../fixtures/js_envelopes/report97_cached_screener_redteam/cached_screener_actual.json", import.meta.url),
    "utf8",
  ),
);
const TENANT = JSON.parse(
  readFileSync(
    new URL("../fixtures/js_envelopes/report97_cached_screener_redteam/cached_screener_tenant_closed.json", import.meta.url),
    "utf8",
  ),
);
const INVALID = JSON.parse(
  readFileSync(
    new URL("../fixtures/js_envelopes/report97_cached_screener_redteam/cached_screener_invalid_asof.json", import.meta.url),
    "utf8",
  ),
);
const MALFORMED = JSON.parse(
  readFileSync(
    new URL("../fixtures/js_envelopes/report97_cached_screener_redteam/cached_screener_malformed_asof.json", import.meta.url),
    "utf8",
  ),
);

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function failClosed(payload) {
  const classified = classifyCachedScreenerPayload(payload);
  const view = cachedScreenerClassifiedView(payload);
  assert.equal(classified.ok, false, classified.reason);
  assert.equal(view.ok, false);
  assert.deepEqual(view.rows, []);
  assert.deepEqual(view.rejected, []);
  return classified;
}

test("latest actual envelope classifies and measures 1469/28 with 894 negatives", () => {
  const classified = classifyCachedScreenerPayload(ACTUAL);
  assert.equal(classified.ok, true, classified.reason);
  assert.equal(inspectCachedScreenerIdentity(ACTUAL), "");
  assert.equal(ACTUAL.status, "partial");
  assert.equal(ACTUAL.audience, "operator");
  assert.equal(ACTUAL.authorization, "operator");
  assert.equal(ACTUAL.promotion, false);
  assert.equal(ACTUAL.price_basis, "split_adjusted_close");
  assert.equal(ACTUAL.rows.length, 1469);
  assert.equal(ACTUAL.rejected.length, 28);
  const accepted = ACTUAL.rows.map((row) => row.ticker);
  const rejected = ACTUAL.rejected.map((row) => row.ticker);
  assert.equal(new Set(accepted).size, 1469);
  assert.equal(accepted.filter((ticker) => rejected.includes(ticker)).length, 0);
  const negatives = evaluateCachedScreener(ACTUAL, {
    conditions: [{ field: "ret_20", op: "lt", value: 0 }],
  });
  assert.equal(negatives.matchCount, 894);
  const preserved = cachedScreenerRows(ACTUAL);
  assert.equal(preserved.rows.length, 1469);
  assert.equal(preserved.duplicates, 0);
  const exported = exportCachedScreener(ACTUAL, { sortField: "ticker", sortDir: "asc" });
  const aapl = ACTUAL.rows.find((row) => row.ticker === "AAPL");
  assert.ok(aapl.ret_20 < 0);
  const line = exported.csv.split("\n").find((row) => row.startsWith("AAPL,"));
  assert.match(line, new RegExp(String(aapl.ret_20).replace(".", "\\.")));
  assert.doesNotMatch(line, /'-2\.994/);
});

test("csvCell guards leading Unicode whitespace or control before formula and leading breaks", () => {
  assert.equal(csvCell(-2.9943502824858803), "-2.9943502824858803");
  assert.equal(csvCell(-12), "-12");
  assert.equal(csvCell("=1+1"), `"'=1+1"`);
  assert.equal(csvCell("  =1+1"), `"'  =1+1"`);
  assert.equal(csvCell("\u00a0=cmd"), `"'\u00a0=cmd"`);
  assert.equal(csvCell("\u0000=1+1"), `"'\u0000=1+1"`);
  assert.equal(csvCell("\t=cmd"), `"'\t=cmd"`);
  assert.equal(csvCell("\tplain"), `"\tplain"`);
  assert.equal(csvCell("\rplain"), `"\rplain"`);
  assert.equal(csvCell("\nplain"), `"\nplain"`);
  assert.equal(csvCell("-2.99"), `"'-2.99"`);
  assert.equal(csvCell("plain"), "plain");
});

test("path helper is hard-pinned to 2026-12-29 and rejects malformed or unsupported dates", () => {
  assert.equal(cachedScreenerPath("2026-12-29"), "/api/research-desk/cached-screener?as_of=2026-12-29");
  assert.equal(cachedScreenerPath("2026-12-28"), "");
  assert.equal(cachedScreenerPath("2026-12-30"), "");
  assert.equal(cachedScreenerPath("2026-12-29T00:00:00Z"), "");
  assert.equal(cachedScreenerPath(" 2026-12-29"), "");
  assert.equal(cachedScreenerPath("not-a-date"), "");
  assert.equal(cachedScreenerPath(""), "");
  assert.equal(cachedScreenerPath(null), "");
});

test("wrong or missing status, identity, and authorization fail closed with no rows", () => {
  failClosed(TENANT);
  failClosed(INVALID);
  failClosed(MALFORMED);
  const missingAudience = clone(ACTUAL);
  delete missingAudience.audience;
  failClosed(missingAudience);
  const missingAuth = clone(ACTUAL);
  delete missingAuth.authorization;
  failClosed(missingAuth);
  const tenantAudience = clone(ACTUAL);
  tenantAudience.audience = "tenant";
  failClosed(tenantAudience);
  const missingStatus = clone(ACTUAL);
  delete missingStatus.status;
  failClosed(missingStatus);
  const badStatus = clone(ACTUAL);
  badStatus.status = "ready";
  failClosed(badStatus);
  const missingPromotion = clone(ACTUAL);
  delete missingPromotion.promotion;
  failClosed(missingPromotion);
  const promoted = clone(ACTUAL);
  promoted.promotion = true;
  failClosed(promoted);
  const missingBasis = clone(ACTUAL);
  delete missingBasis.price_basis;
  failClosed(missingBasis);
  const missingFlags = clone(ACTUAL);
  delete missingFlags.historical_qualification;
  failClosed(missingFlags);
});

test("duplicate accepted tickers, overlap, unknown status, bad close_date, and count conflicts fail closed", () => {
  const duplicate = clone(ACTUAL);
  duplicate.rows = [duplicate.rows[0], clone(duplicate.rows[0]), ...duplicate.rows.slice(1)];
  failClosed(duplicate);
  const quarantined = cachedScreenerRows({ rows: [ACTUAL.rows[0], clone(ACTUAL.rows[0]), ACTUAL.rows[1]] });
  assert.equal(quarantined.duplicates, 1);
  assert.deepEqual(
    quarantined.rows.map((row) => row.ticker),
    [ACTUAL.rows[1].ticker],
  );

  const overlap = clone(ACTUAL);
  overlap.rejected = [...overlap.rejected, { ticker: overlap.rows[0].ticker, reason: "forced_overlap" }];
  failClosed(overlap);

  const unknownStatus = clone(ACTUAL);
  unknownStatus.rows[0].status = "unknown";
  failClosed(unknownStatus);

  const badDate = clone(ACTUAL);
  badDate.rows[0].close_date = "2026-12-28";
  failClosed(badDate);

  const badCounts = clone(ACTUAL);
  badCounts.counts.accepted_rows = 1468;
  failClosed(badCounts);

  const badProvenance = clone(ACTUAL);
  badProvenance.rows[0].provenance = { relpath: "D:\\\\TradingBot\\\\secret.parquet", abspath_omitted: false };
  failClosed(badProvenance);
});

test("scroll region is keyboard reachable and Alt+Arrow page shortcuts are gone", () => {
  const html = renderCachedScreener(ACTUAL, {});
  assert.match(html, /class="research-cached-screener-scroll" tabindex="0" role="region" aria-label="Cached screener results table"/);
  assert.doesNotMatch(MODULE_SRC, /altKey/);
  assert.doesNotMatch(MODULE_SRC, /ArrowRight/);
  assert.match(PANEL_SRC, /captureCachedScreenerFocus/);
  assert.match(PANEL_SRC, /restoreCachedScreenerFocus/);
  assert.match(PANEL_SRC, /focusCachedScreenerDetail/);
  assert.match(PANEL_SRC, /restoreCachedScreenerTickerFocus/);
  assert.doesNotMatch(PANEL_SRC.split("function mountCachedScreenerHost")[1].split("async function loadCachedScreener")[0], /preventScroll/);

  const host = {
    listeners: {},
    addEventListener(type, fn) {
      (this.listeners[type] ||= []).push(fn);
    },
    removeEventListener(type, fn) {
      this.listeners[type] = (this.listeners[type] || []).filter((item) => item !== fn);
    },
    dispatch(type, event) {
      for (const fn of this.listeners[type] || []) fn(event);
    },
  };
  const pages = [];
  const actions = [];
  bindCachedScreener(host, {
    onAction(action) {
      actions.push(action);
    },
    onPage(dir) {
      pages.push(dir);
    },
  });
  host.dispatch("keydown", { key: "ArrowRight", altKey: true });
  host.dispatch("keydown", { key: "ArrowLeft", altKey: true });
  host.dispatch("keydown", { key: "Escape" });
  assert.deepEqual(pages, []);
  assert.equal(actions.at(-1).type, "clearSelect");
});

function fakeEl(attrs = {}, children = []) {
  const el = {
    attrs,
    children,
    parentElement: null,
    parentNode: null,
    classList: {
      contains(name) {
        return String(attrs.class || "")
          .split(/\s+/)
          .includes(name);
      },
    },
    tagName: attrs.tagName || "DIV",
    focused: false,
    scrolled: false,
    getAttribute(name) {
      return Object.prototype.hasOwnProperty.call(attrs, name) ? String(attrs[name]) : null;
    },
    focus() {
      this.focused = true;
    },
    scrollIntoView() {
      this.scrolled = true;
    },
    contains(node) {
      if (node === this) return true;
      return this.children.some((child) => child.contains(node));
    },
    querySelector(selector) {
      const walk = (node) => {
        if (matches(node, selector)) return node;
        for (const child of node.children) {
          const found = walk(child);
          if (found) return found;
        }
        return null;
      };
      for (const child of this.children) {
        const found = walk(child);
        if (found) return found;
      }
      return matches(this, selector) ? this : null;
    },
  };
  for (const child of children) {
    child.parentElement = el;
    child.parentNode = el;
  }
  return el;
}

function matches(node, selector) {
  if (selector === ".research-cached-screener-scroll") return node.classList.contains("research-cached-screener-scroll");
  if (selector === "[data-cached-screener-detail-pane]") return node.getAttribute("data-cached-screener-detail-pane") != null;
  if (selector === "[data-cached-screener-add] button[type='submit']") {
    return node.tagName === "BUTTON" && node.getAttribute("type") === "submit" && node.parentElement?.getAttribute("data-cached-screener-add") != null;
  }
  const attr = selector.match(/^\[([^=]+)="(.*)"\]$/);
  if (attr) return node.getAttribute(attr[1]) === attr[2];
  return false;
}

test("focus helpers restore sort/page controls, scroll detail into view, and Escape restores ticker", () => {
  const sort = fakeEl({ tagName: "BUTTON", "data-cached-screener-sort": "ret_20" });
  const page = fakeEl({ tagName: "BUTTON", "data-cached-screener-page": "next" });
  const ticker = fakeEl({ tagName: "BUTTON", "data-cached-screener-detail": "AAPL" });
  const scroll = fakeEl({ class: "research-cached-screener-scroll", tabindex: "0", role: "region", "aria-label": "Cached screener results table" }, [
    ticker,
  ]);
  const detail = fakeEl({ tagName: "ASIDE", "data-cached-screener-detail-pane": "AAPL", tabindex: "-1" });
  const submit = fakeEl({ tagName: "BUTTON", type: "submit" });
  const form = fakeEl({ tagName: "FORM", "data-cached-screener-add": "" }, [submit]);
  const root = fakeEl({}, [form, sort, page, scroll, detail]);

  const sortSnap = captureCachedScreenerFocus(root, sort);
  assert.equal(sortSnap["data-cached-screener-sort"], "ret_20");
  const restoredSort = restoreCachedScreenerFocus(root, sortSnap);
  assert.equal(restoredSort, sort);
  assert.equal(sort.focused, true);
  assert.equal(sort.scrolled, true);

  const pageSnap = captureCachedScreenerFocus(root, page);
  restoreCachedScreenerFocus(root, pageSnap);
  assert.equal(page.focused, true);

  const submitSnap = captureCachedScreenerFocus(root, submit);
  assert.equal(submitSnap.submit, true);
  restoreCachedScreenerFocus(root, submitSnap);
  assert.equal(submit.focused, true);

  const pane = focusCachedScreenerDetail(root);
  assert.equal(pane, detail);
  assert.equal(detail.focused, true);
  assert.equal(detail.scrolled, true);

  const restoredTicker = restoreCachedScreenerTickerFocus(root, "AAPL");
  assert.equal(restoredTicker, ticker);
  assert.equal(ticker.focused, true);

  const missing = restoreCachedScreenerTickerFocus(root, "ZZZZ");
  assert.equal(missing, scroll);
  assert.equal(scroll.focused, true);
});
