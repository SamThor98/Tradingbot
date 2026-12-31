/** Macro brief and release table rendering. No network and no browser. */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  formatPrinted,
  macroBriefHtml,
  macroPayloadProblem,
  macroReleaseTablesHtml,
} from "../../webapp/static/modules/researchMacroCanonical.js";
import { fetchMacro, macroPath } from "../../webapp/static/panels/researchMacroCanonical.js";

const DESK_SRC = readFileSync(new URL("../../webapp/static/panels/researchDesk.js", import.meta.url), "utf8");

const ENVELOPE = {
  as_of: "2026-12-29",
  audience: "operator",
  authorized: true,
  promotion: false,
  research_only: true,
  status: "ok",
  reason: null,
};

function group(overrides = {}) {
  return {
    id: "bls_jolts",
    label: "Job openings and turnover",
    basis: "canonical_release",
    status: "ok",
    reason: null,
    publication_date: "2026-12-01",
    retrieved_at: "2026-12-30T12:00:00Z",
    source_url: "https://www.bls.gov/news.release/jolts.nr0.htm",
    newer_release_due: false,
    rows: [
      {
        id: "jolts_job_openings_level",
        name: "Job openings",
        value_printed: "7739",
        unit: "thousands",
        period: "2026-10",
        seasonal_adjustment: "SA",
        preliminary: true,
        changes: [
          { horizon: "mom", value_printed: "214", unit: "thousands", printed_or_derived: "derived" },
          { horizon: "yoy", value_printed: null, unit: "percent", printed_or_derived: "derived" },
        ],
      },
    ],
    ...overrides,
  };
}

function brief(groups, overrides = {}) {
  return {
    ...ENVELOPE,
    schema_id: "research_macro_brief_v1",
    group_count: groups.length,
    available_group_count: groups.filter((item) => item.status === "ok").length,
    sections: [{ id: "labor", title: "Labor", groups }],
    ...overrides,
  };
}

test("printed numbers keep their decimals, zero stays zero, missing stays Unknown", () => {
  assert.equal(formatPrinted("7739"), "7,739");
  assert.equal(formatPrinted("748738"), "748,738");
  assert.equal(formatPrinted("22.0"), "22.0");
  assert.equal(formatPrinted("0.0"), "0.0");
  assert.equal(formatPrinted("-0.1"), "\u22120.1");
  for (const missing of [null, undefined, "", "n/a", 4.3]) assert.equal(formatPrinted(missing), "Unknown");
});

test("the brief shows value, change, period, date and source", () => {
  const html = macroBriefHtml(brief([group()]));
  assert.match(html, /7,739/);
  assert.match(html, /\+214<\/span> thousands vs prior month/);
  assert.match(html, /Unknown<\/span> vs year ago/);
  assert.match(html, /2026-10<\/span> <span class="rmc-flag">preliminary/);
  assert.match(html, /retrieved 2026-12-30 UTC/);
  assert.match(html, /Published 2026-12-01/);
  assert.match(html, /href="https:\/\/www\.bls\.gov\/news\.release\/jolts\.nr0\.htm"/);
  assert.doesNotMatch(html, /newer release was scheduled/);
});

test("the prior quarter's own growth rate is not shown as a change", () => {
  const row = {
    ...group().rows[0],
    changes: [{ horizon: "prior_quarter", value_printed: "2.2", unit: "percent change, annual rate", printed_or_derived: "printed" }],
  };
  const html = macroBriefHtml(brief([group({ rows: [row] })]));
  assert.match(html, />2\.2<\/span> percent change, annual rate in the prior quarter/);
  assert.doesNotMatch(html, /\+2\.2/);
});

test("a stale release and a fixed copy are both labeled", () => {
  assert.match(macroBriefHtml(brief([group({ newer_release_due: true })])), /A newer release was scheduled by this date/);
  assert.match(macroBriefHtml(brief([group({ basis: "pinned_brief_20261230", publication_date: null })])), /Publication date not recorded.*does not refresh/);
});

test("a release with no printed next date says it may be out of date", () => {
  assert.match(macroBriefHtml(brief([group({ newer_release_due: null })])), /no next release date, so a newer release may be out/);
  assert.doesNotMatch(macroBriefHtml(brief([group()])), /may be out/);
});

test("an unavailable group shows its reason and the refresh command, with no numbers", () => {
  const html = macroBriefHtml(
    brief([group(), group({ id: "bea_gdp", status: "unavailable", reason: "source_file_missing", rows: [] })], { status: "partial" }),
  );
  assert.match(html, /1 of 2 release groups available; 1 unavailable/);
  assert.match(html, /saved file is missing.*refresh_macro_canonical\.py/);
  const withheld = macroBriefHtml(brief([group({ status: "unavailable", reason: "published_after_as_of" })]));
  assert.match(withheld, /numbers are withheld/);
  assert.doesNotMatch(withheld, /7,739|refresh_macro_canonical/);
});

test("closed, wrong or promoted payloads show no numbers", () => {
  const good = brief([group()]);
  assert.equal(macroPayloadProblem(good, "research_macro_brief_v1"), "");
  for (const bad of [
    null,
    { ...good, schema_id: "other" },
    { ...good, promotion: true },
    { ...good, authorized: false, reason: "tenant_local_reads_forbidden" },
    { ...good, status: "invalid", reason: "invalid_as_of" },
  ]) {
    assert.doesNotMatch(macroBriefHtml(bad), /7,739/);
    assert.match(macroBriefHtml(bad), /rmc-unavailable/);
  }
});

test("server text is escaped and script links are dropped", () => {
  const html = macroBriefHtml(brief([group({ label: "<img src=x onerror=alert(1)>", source_url: "javascript:alert(1)" })]));
  assert.doesNotMatch(html, /<img|href="javascript/);
});

test("release tables show unpublished cells as Unknown and list missing sources", () => {
  const source = {
    id: "bea_gdp",
    label: "Gross domestic product",
    agency: "BEA",
    status: "ok",
    release: { title: "GDP (Third Estimate), 2026-Q3", release_id: "BEA 26-56", publication_date: "2026-12-23", next_release_date: null },
    receipts: [{ url: "https://www.bea.gov/news/2026/gdp" }],
    table: {
      unit: "Percent change (SAAR)",
      columns: [{ label: "Advance Estimate" }, { label: "Third Estimate" }],
      rows: [{ label: "Real GDI", group: null, values: [null, "4.6"] }],
    },
  };
  const missing = { id: "fed_g17", label: "Industrial production (G.17)", agency: "Fed", status: "unavailable", reason: "source_hash_mismatch" };
  const html = macroReleaseTablesHtml({ ...ENVELOPE, schema_id: "research_macro_canonical_v1", status: "partial", sources: [source, missing] });
  assert.match(html, /Real GDI<\/th><td class="rmc-num">Unknown<\/td><td class="rmc-num">4\.6<\/td>/);
  assert.match(html, /Next release: Unknown/);
  assert.match(html, /changed after it was downloaded/);
});

test("requests carry the exact date, and failures become a message", async () => {
  assert.equal(macroPath("brief", "2026-12-29"), "/api/research-desk/macro-brief?as_of=2026-12-29");
  const seen = [];
  const ok = await fetchMacro("canonical", "2026-12-29", async (path) => {
    seen.push(path);
    return { ok: true, data: { x: 1 } };
  });
  assert.deepEqual([seen, ok], [["/api/research-desk/macro-canonical?as_of=2026-12-29"], { data: { x: 1 }, error: "" }]);
  assert.match((await fetchMacro("brief", "2026-12-29", async () => ({ ok: false, status: 404 }))).error, /Restart it/);
  assert.match(
    (
      await fetchMacro("brief", "2026-12-29", async () => {
        throw new Error("offline");
      })
    ).error,
    /request failed/,
  );
});

test("the default request goes through the shared API client", async (t) => {
  globalThis.localStorage = { getItem: () => null, setItem() {}, removeItem() {} };
  globalThis.document = { getElementById: () => null, querySelector: () => null, dispatchEvent() {} };
  t.after(() => {
    delete globalThis.localStorage;
    delete globalThis.document;
  });
  const seen = [];
  t.mock.method(globalThis, "fetch", async (path) => {
    seen.push(String(path));
    return new Response(JSON.stringify({ ok: true, data: { x: 1 } }), { status: 200, headers: { "Content-Type": "application/json" } });
  });
  assert.deepEqual(await fetchMacro("brief", "2026-12-29"), { data: { x: 1 }, error: "" });
  assert.ok(seen.includes("/api/research-desk/macro-brief?as_of=2026-12-29"));
});

test("the desk loads the brief with Market Terrain and keeps it across redraws", () => {
  assert.match(DESK_SRC, /void loadMacroBrief\(body, terrainMacroAsOf\(_terrainPayload\)\)/);
  assert.equal(DESK_SRC.match(/mountMacroBrief\(body\)/g).length, 2);
});
