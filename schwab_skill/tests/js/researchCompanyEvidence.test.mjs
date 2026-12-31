import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

const STATIC = join(dirname(fileURLToPath(import.meta.url)), "../../webapp/static");
const mod = await import(new URL("../../webapp/static/modules/researchCompanyEvidence.js", import.meta.url));

const fact = (value) => ({ status: "measured", value, reason: null, concept: "Tag" });
const unknown = (reason) => ({ status: "unknown", value: null, reason, concept: null });
const receipt = { accession: "0000789019-26-000001", form: "10-Q", filed: "2026-10-28" };
const envelope = (extra) => ({
  status: "ok",
  as_of: "2026-12-29",
  cik: "0000789019",
  source: { through: "2026-12-29", submissions: { kind: "reviewed_pin" } },
  caveats: ["Research only."],
  rows: [],
  ...extra,
});

test("usdCompact scales and keeps missing values missing", () => {
  assert.equal(mod.usdCompact(35_481_000_000), "$35.48B");
  assert.equal(mod.usdCompact(-264_000_000), "-$264.0M");
  assert.equal(mod.usdCompact(0), "$0");
  assert.equal(mod.usdCompact(null), "—");
});

test("reason codes read as sentences, including prefixed and unmapped ones", () => {
  assert.equal(mod.reasonText("companyfacts_missing"), "The SEC companyfacts file is not on this machine.");
  assert.equal(mod.reasonText("revenue_related_tags_disagree"), "Revenue: The filing's related tags disagree.");
  assert.equal(mod.reasonText("some_new_code"), "Some new code.");
});

test("closed payloads show the reason and no table", () => {
  for (const view of mod.COMPANY_VIEWS) {
    const html = mod.companyViewHtml(view.id, { status: "unavailable", reason: "submissions_missing", rows: [] });
    assert.match(html, /Unavailable\. The SEC filing index is not on this machine\./);
    assert.doesNotMatch(html, /<table/);
  }
  assert.match(mod.calendarHtml(null), /Unavailable/);
});

test("calendar labels windows as estimates and keeps unavailable rows visible", () => {
  const html = mod.calendarHtml(
    envelope({
      status: "partial",
      reason: "some_companies_unavailable",
      rows: [
        {
          ticker: "MSFT",
          name: "Microsoft",
          status: "ok",
          next_window: { status: "estimated", start: "2027-01-24", end: "2027-01-30" },
          releases: [{ released_on: "2026-10-28", released_session: "after_close" }],
        },
        { ticker: "CAT", name: "<b>Cat</b>", status: "unavailable", reason: "submissions_missing", next_window: null, releases: [] },
      ],
    }),
  );
  assert.match(html, /2027-01-24 to 2027-01-30/);
  assert.match(html, /estimates, not dates confirmed by the company/);
  assert.match(html, /2026-10-28, after the close/);
  assert.match(html, /The SEC filing index is not on this machine/);
  assert.match(html, /&lt;b&gt;Cat/);
});

test("calendar shows a pending release as the last one and flags old sources", () => {
  const row = {
    ticker: "MSFT",
    name: "Microsoft",
    status: "ok",
    next_window: { status: "unknown", reason: "newer_release_awaiting_periodic_report" },
    releases: [{ released_on: "2026-10-28", released_session: "after_close" }],
    pending_release: { released_on: "2027-01-27", released_session: "before_open" },
  };
  const html = mod.calendarHtml(envelope({ as_of: "2027-01-28", rows: [{ ...row, source: { through: "2027-01-27" } }] }));
  assert.match(html, /<td>2027-01-27, before the open<\/td>/);
  assert.doesNotMatch(html, /2026-10-28/);
  const old = mod.calendarHtml(
    envelope({ as_of: "2027-02-15", rows: [{ ...row, pending_release: null, source: { through: "2026-12-29" } }] }),
  );
  assert.match(old, /2026-10-28, after the close \(stored filings end 2026-12-29\)/);
  const stale = mod.calendarHtml(
    envelope({
      as_of: "2026-12-31",
      status: "partial",
      reason: "some_sources_behind_as_of",
      rows: [
        {
          ...row,
          pending_release: null,
          status: "partial",
          reason: "source_behind_as_of",
          next_window: { status: "unknown", reason: "source_too_old_for_window" },
          source: { through: "2026-12-20" },
        },
      ],
    }),
  );
  assert.match(stale, /Some stored filing indexes end before this date/);
  assert.match(stale, /Unknown\. The stored filings are too old to say/);
  assert.doesNotMatch(stale, /2027-01-24 to 2027-01-30/);
});

test("every company view names the company its figures belong to", () => {
  for (const view of mod.COMPANY_VIEWS) {
    const open = mod.companyViewHtml(view.id, envelope({ ticker: "MSFT", name: "<i>Microsoft</i>" }));
    assert.match(open, /<strong>MSFT · &lt;i&gt;Microsoft/);
    const closed = mod.companyViewHtml(view.id, { ticker: "AMD", status: "unavailable", reason: "submissions_missing", rows: [] });
    assert.match(closed, /AMD: unavailable\./);
  }
});

test("unknown values never render as zero and carry their reason", () => {
  const html = mod.financingHtml(
    envelope({
      rows: [
        {
          period_end: "2026-09-30",
          cash: fact(0),
          debt: unknown("debt_parts_do_not_add_up"),
          net_debt: unknown("debt_parts_do_not_add_up"),
          equity: fact(5_000_000_000),
          cash_flow_year_to_date: { start: "2026-01-01", end: "2026-09-30", debt_raised: fact(2_000_000) },
          receipt,
        },
      ],
      offerings: { count: 1, since: "2023-12-30", history_complete: true, rows: [{ ...receipt, kinds: ["prospectus"] }] },
    }),
  );
  assert.match(html, />\$0</);
  assert.match(html, /The reported debt parts do not add up/);
  assert.match(html, /2026-01-01 to 2026-09-30/);
  assert.match(html, /Prospectus \(debt or stock\)/);
  assert.match(html, /https:\/\/www\.sec\.gov\/Archives\/edgar\/data\/789019\/000078901926000001\//);
});

test("bridge shows both effects, and unknown quarters keep their reason", () => {
  const html = mod.bridgeHtml(
    envelope({
      rows: [
        {
          status: "measured",
          period_end: "2026-06-30",
          fourth_quarter_derived: true,
          prior_operating_income: fact(34e9),
          operating_income: fact(40e9),
          revenue_effect: 7e9,
          margin_effect: -1e9,
          margin_change_bp: -120,
          receipt,
        },
        { status: "unknown", reason: "revenue_related_tags_disagree", period_end: "2026-03-31" },
      ],
    }),
  );
  assert.match(html, /\+\$7\.00B/);
  assert.match(html, /-\$1\.00B/);
  assert.match(html, /-1\.2 pts/);
  assert.match(html, /Q4, derived/);
  assert.match(html, /Unknown\. Revenue: The filing&#39;s related tags disagree/);
});

test("annual cash formats ratios", () => {
  const html = mod.annualCashHtml(
    envelope({
      rows: [
        {
          period_end: "2025-12-31",
          operating_cash_flow: fact(1e9),
          capex: fact(4e8),
          free_cash_flow: fact(6e8),
          free_cash_flow_to_revenue: fact(0.2019),
          net_income: fact(-1),
          operating_cash_flow_to_net_income: unknown("denominator_not_positive"),
          receipt,
        },
      ],
    }),
  );
  assert.match(html, /20\.2%/);
  assert.match(html, /Not meaningful when the base is zero or negative/);
});

test("company options are grouped and escaped", () => {
  const html = mod.companyOptionsHtml([
    { ticker: "MSFT", name: "Microsoft", group: "candidate" },
    { ticker: "X", name: '"><script>', group: "filing_intel" },
  ]);
  assert.match(html, /<optgroup label="Candidates"><option value="MSFT">/);
  assert.doesNotMatch(html, /<script>/);
});

test("index hosts every element the panel uses, and the panel only reads", () => {
  const html = readFileSync(join(STATIC, "index.html"), "utf8");
  const panel = readFileSync(join(STATIC, "panels/researchCompanyEvidence.js"), "utf8");
  for (const [, id] of panel.matchAll(/byId\("([^"]+)"\)/g)) {
    assert.equal(html.split(`id="${id}"`).length, 2, `${id} should appear once`);
  }
  for (const view of mod.COMPANY_VIEWS) assert.ok(html.includes(`data-sec-company-view="${view.id}"`));
  assert.ok(html.includes("/static/researchCompanyEvidence.css?v=__APP_VERSION__"));
  assert.ok(html.includes("/static/panels/researchCompanyEvidence.js?v=__APP_VERSION__"));
  assert.doesNotMatch(panel, /api\.(post|put|patch|delete)/);
  assert.match(panel, /researchSecCompanyTicker"\)\?\.addEventListener\("change"/);
});
