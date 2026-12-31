import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  bindResearchSourceCoverage,
  classifyCoverageStatus,
  filterAndSortSources,
  formatCoverageCount,
  measuredNumber,
  researchSourceCoverageHtml,
} from "../../webapp/static/modules/researchSourceCoverage.js";

const CSS = readFileSync(new URL("../../webapp/static/researchSourceCoverage.css", import.meta.url), "utf8");
const SRC = readFileSync(new URL("../../webapp/static/modules/researchSourceCoverage.js", import.meta.url), "utf8");

const MEASURED = {
  status: "partial",
  as_of: "2026-12-29",
  checked_at: "2026-12-29T18:04:14Z",
  counts: { sources: 3, checked: 2, unchecked: 1, stale: 1, missing: 0, partial: 1, ok: 0 },
  sources: [
    {
      id: "eodhd_compact",
      section: "price_cache",
      role: "pricing",
      label: "EODHD compact daily bars",
      checked: true,
      status: "partial",
      last_check: "2026-12-29T18:04:14Z",
      last_success: "2026-12-29T18:04:14-06:00",
      last_bar: "2026-12-29",
      original_url: "https://eodhd.com/",
      coverage: { present: 3, requested: 4, failures_count: 0, export_missing: 1 },
      sector_coverage: { sp: 2, etf: 1 },
      missing_fields: [],
      notes: "Refresh status is cached metadata.",
    },
    {
      id: "eodhd_us_all",
      section: "price_cache",
      role: "pricing",
      label: "EODHD us_all daily bars",
      checked: true,
      status: "stale",
      stale: true,
      last_bar: "2026-12-18",
      coverage: { files: 10, sample_last: "2026-12-18" },
    },
    {
      id: "earnings_cache",
      section: "earnings_expectations",
      role: "earnings",
      label: "<script>alert(1)</script>",
      checked: false,
      status: "unchecked",
      coverage: { rows_with_hour: 0, rows: null },
      original_url: "javascript:alert(1)",
    },
  ],
  uncovered: [
    { id: "USO", section: "driver_sources", reason: "wanted_driver_proxy_missing", manual: true },
    { id: "pit_gics_history", section: "pit_membership", reason: "historical_gics_membership_not_stored", manual: true },
  ],
  caveats: ["Source health is not predictive validity and is not a profit-factor result."],
  documentation: { summary: "Cached research inputs only." },
  impact_validation: { status: "not_run", profit_factor: null },
};

function fakeRoot() {
  const listeners = { click: [], change: [], input: [], toggle: [] };
  const root = {
    contains: () => true,
    addEventListener(type, fn) {
      listeners[type].push(fn);
    },
    removeEventListener(type, fn) {
      listeners[type] = (listeners[type] || []).filter((item) => item !== fn);
    },
    querySelector() {
      return {
        querySelector(selector) {
          if (selector.includes("section")) return { value: "price_cache" };
          if (selector.includes("status")) return { value: "stale" };
          if (selector.includes("query")) return { value: "us_all" };
          return { value: "" };
        },
      };
    },
    dispatch(type, event) {
      for (const fn of listeners[type] || []) fn(event);
    },
  };
  return root;
}

test("heading, sections, clocks, and coverage render from measured payload", () => {
  const html = researchSourceCoverageHtml(MEASURED);
  assert.match(html, /What research inputs are actually present\?/);
  assert.match(html, /APEX Data Sources/);
  assert.match(html, /Price and cache completeness/);
  assert.match(html, /Point-in-time membership/);
  assert.match(html, /SEC and filing availability/);
  assert.match(html, /Earnings expectations/);
  assert.match(html, /Driver sources/);
  assert.match(html, /Benchmark return basis/);
  assert.match(html, /EODHD compact daily bars/);
  assert.match(html, /datetime="2026-12-29T18:04:14Z"/);
  assert.match(html, /3 \/ 4/);
  assert.match(html, /https:\/\/eodhd.com\//);
  assert.match(html, /wanted_driver_proxy_missing/);
  assert.match(html, /Documentation and limits/);
  assert.match(html, /not predictive validity/);
  assert.match(html, /<span>Partial<\/span><strong class="mono-nums">1<\/strong>/);
  assert.match(html, /tabindex="0"/);
  assert.match(html, /role="region"/);
  assert.match(html, /aria-label="Cached source coverage"/);
  assert.match(html, /Scroll sideways to see all columns\./);
  assert.match(html, /<th scope="col" aria-sort="ascending"><button type="button" data-rsc-sort="section">Section<\/button><\/th>/);
  assert.doesNotMatch(html, /<button[^>]*aria-sort=/);
});

test("unknown stays Unknown and stored zero stays zero", () => {
  assert.equal(measuredNumber(null), null);
  assert.equal(measuredNumber(0), 0);
  assert.equal(formatCoverageCount(null), "Unknown");
  assert.equal(formatCoverageCount(0), "0");
  const html = researchSourceCoverageHtml({
    status: "ok",
    counts: { sources: 1, checked: 1, unchecked: 0, stale: 0, missing: 0, partial: 1 },
    sources: [
      {
        id: "filing_intel_cache",
        section: "sec_filing",
        label: "Filing cache",
        checked: true,
        status: "partial",
        coverage: { daily_index: 0, submissions: null },
      },
    ],
  });
  assert.match(html, /daily_index<\/span> <strong class="mono-nums">0<\/strong>/);
  assert.match(html, /submissions<\/span> <strong>Unknown<\/strong>/);
  assert.doesNotMatch(html, /submissions<\/span> <strong class="mono-nums">0<\/strong>/);
  assert.match(html, /<span>Missing<\/span><strong class="mono-nums">0<\/strong>/);
});

test("null payload overview stays Unknown and measured zero stays zero", () => {
  const missing = researchSourceCoverageHtml(null);
  assert.match(missing, /<span>Sources<\/span><strong class="mono-nums">Unknown<\/strong>/);
  assert.match(missing, /<span>Partial<\/span><strong class="mono-nums">Unknown<\/strong>/);
  assert.doesNotMatch(missing, /<span>Sources<\/span><strong class="mono-nums">0<\/strong>/);
  const zero = researchSourceCoverageHtml({
    status: "ok",
    counts: { sources: 0, checked: 0, unchecked: 0, stale: 0, missing: 0, partial: 0 },
    sources: [],
  });
  assert.match(zero, /<span>Sources<\/span><strong class="mono-nums">0<\/strong>/);
  assert.match(zero, /<span>Partial<\/span><strong class="mono-nums">0<\/strong>/);
});

test("unavailable, stale, and unchecked stay distinct", () => {
  assert.equal(classifyCoverageStatus(null), "unknown");
  assert.equal(classifyCoverageStatus({ status: "unavailable", reason: "tenant_scope_required" }), "unavailable");
  assert.equal(classifyCoverageStatus({ status: "stale" }), "stale");
  const html = researchSourceCoverageHtml({
    status: "unavailable",
    authorized: false,
    reason: "tenant_scope_required",
    sources: [],
    counts: { sources: 0, checked: 0, unchecked: 0, stale: 0, missing: 0, partial: 0 },
  });
  assert.match(html, /tenant_scope_required/);
  assert.match(html, /data-rsc-status="unavailable"/);
});

test("malicious labels and urls are escaped and javascript links dropped", () => {
  const html = researchSourceCoverageHtml(MEASURED);
  assert.doesNotMatch(html, /<script>alert\(1\)<\/script>/);
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/);
  assert.doesNotMatch(html, /javascript:alert/);
  assert.match(html, /No original link/);
});

test("filter and sort keep unknown coverage after measured rows", () => {
  const stale = filterAndSortSources(MEASURED.sources, { statusFilter: "stale" });
  assert.deepEqual(
    stale.map((row) => row.id),
    ["eodhd_us_all"],
  );
  const sorted = filterAndSortSources(MEASURED.sources, { sortKey: "coverage", sortDir: "desc" });
  assert.equal(sorted[0].id, "eodhd_us_all");
  assert.equal(sorted[sorted.length - 1].id, "earnings_cache");
  const html = researchSourceCoverageHtml(MEASURED, {
    section: "price_cache",
    statusFilter: "all",
    query: "us_all",
    sortKey: "label",
    sortDir: "asc",
  });
  assert.match(html, /EODHD us_all daily bars/);
  assert.doesNotMatch(html, /EODHD compact daily bars/);
  assert.match(html, /<select name="section"/);
  assert.match(html, /<input type="search"/);
  assert.match(html, /data-rsc-sort="coverage"/);
});

test("binder emits filter and sort without fetching", () => {
  const root = fakeRoot();
  const seen = [];
  bindResearchSourceCoverage(root, {
    onFilterChange: (state) => seen.push(["filter", state]),
    onSortChange: (key) => seen.push(["sort", key]),
  });
  root.dispatch("change", {
    target: {
      closest(selector) {
        return selector === "[data-rsc-filter]" ? { getAttribute: () => "section" } : null;
      },
    },
  });
  root.dispatch("click", {
    target: {
      closest(selector) {
        return selector === "[data-rsc-sort]"
          ? { getAttribute: () => "coverage" }
          : null;
      },
    },
  });
  assert.equal(seen[0][0], "filter");
  assert.equal(seen[0][1].section, "price_cache");
  assert.deepEqual(seen[1], ["sort", "coverage"]);
  assert.doesNotMatch(SRC, /\bfetch\s*\(/);
  assert.doesNotMatch(SRC, /XMLHttpRequest/);
  assert.match(CSS, /\.research-source-coverage/);
  assert.match(CSS, /focus-visible/);
});

test("stored overview counts render without rewriting measured totals", () => {
  const html = researchSourceCoverageHtml({
    status: "stale",
    counts: { sources: 16, checked: 16, unchecked: 0, stale: 4, missing: 0, partial: 10, ok: 2 },
    sources: [],
  });
  assert.match(html, /<span>Sources<\/span><strong class="mono-nums">16<\/strong>/);
  assert.match(html, /<span>Stale<\/span><strong class="mono-nums">4<\/strong>/);
  assert.match(html, /<span>Partial<\/span><strong class="mono-nums">10<\/strong>/);
  assert.match(html, /<span>Missing<\/span><strong class="mono-nums">0<\/strong>/);
});

test("source overview and table accessibility stay responsive", () => {
  const html = researchSourceCoverageHtml(MEASURED, { sortKey: "coverage", sortDir: "desc" });
  assert.match(html, /<div class="rsc-table-wrap" tabindex="0" role="region" aria-label="Cached source coverage">/);
  assert.match(html, /<th scope="col" aria-sort="descending"><button type="button" data-rsc-sort="coverage">Coverage<\/button><\/th>/);
  assert.doesNotMatch(html, /<button[^>]*aria-sort=/);
  assert.match(CSS, /@media \(min-width: 360px\)/);
  assert.match(CSS, /grid-template-columns:\s*repeat\(2,\s*minmax\(0,\s*1fr\)\)/);
  assert.match(CSS, /\.rsc-controls select,\s*\.rsc-controls input\s*\{[^}]*margin:\s*0/s);
  assert.match(CSS, /overflow-x:\s*clip/);
});
