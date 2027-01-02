import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";

import {
  bindIndustryTotalReturnEvidence,
  classifyIndustryTotalReturnStatus,
  formatCount,
  formatDrawdownPctFromFraction,
  formatSignedPctFromFraction,
  industryTotalReturnEvidenceHtml,
  measuredNumber,
} from "../../webapp/static/modules/industryTotalReturnEvidence.js";

const SRC = readFileSync(new URL("../../webapp/static/modules/industryTotalReturnEvidence.js", import.meta.url), "utf8");
const LOCKED = process.env.TRADINGBOT_CIO_INDUSTRY_TR_DIR || "D:/TradingBot_alpha_sector_total_return_20261229";
const NEEDS_LOCKED = {
  skip: existsSync(`${LOCKED}/manifest.json`) ? false : "locked sector total-return bundle is absent",
};
const ORDER_ONLY = ["2024-06-30", "2026-05-31", "2026-06-30", "2026-07-31", "2026-11-30"];

function readLockedJson(name) {
  return JSON.parse(readFileSync(`${LOCKED}/${name}`, "utf8"));
}

function changeCounts(price, cash) {
  let ordered = 0;
  let membership = 0;
  const orderOnly = [];
  for (let i = 0; i < price.months.length; i += 1) {
    const left = price.months[i];
    const right = cash.months[i];
    const listChanged =
      JSON.stringify(left.longs) !== JSON.stringify(right.longs) ||
      JSON.stringify(left.shorts) !== JSON.stringify(right.shorts);
    const membershipChanged =
      JSON.stringify([...left.longs].sort()) !== JSON.stringify([...right.longs].sort()) ||
      JSON.stringify([...left.shorts].sort()) !== JSON.stringify([...right.shorts].sort());
    const weightChanged = JSON.stringify(left.weights) !== JSON.stringify(right.weights);
    if (listChanged) ordered += 1;
    if (membershipChanged || weightChanged) membership += 1;
    if (listChanged && !membershipChanged && !weightChanged) orderOnly.push(left.holding_date);
  }
  return { ordered, membership, orderOnly };
}

function actualPayload() {
  const manifest = readLockedJson("manifest.json");
  const price = readLockedJson("study_price_only.json");
  const cash = readLockedJson("study_cash_reinvested.json");
  const counts = changeCounts(price, cash);
  return {
    schema_id: "industry_total_return_evidence_v1",
    ok: true,
    status: "diagnostic_not_qualified_no_promotion",
    reason: null,
    authorized: true,
    audience: "operator",
    research_only: true,
    promotion: false,
    profitability_claim: false,
    alpha_claim: false,
    qualification: false,
    spec: manifest.spec,
    period: {
      first_holding_date: price.summary.first_holding_date,
      last_holding_date: price.summary.last_holding_date,
      n_months: price.summary.n_months,
    },
    matched: {
      n_months: manifest.summaries.price_only.n_months,
      changed_books: counts.ordered,
      ordered_book_list_changes: counts.ordered,
      membership_or_weight_changes: counts.membership,
      order_only_holding_dates: counts.orderOnly,
      price_only: {
        ...price.summary,
        return_basis: price.source.return_basis,
        price_basis: price.source.price_basis,
      },
      cash_reinvested: {
        ...cash.summary,
        return_basis: cash.source.return_basis,
        price_basis: cash.source.price_basis,
      },
      headline: {
        price_only_cagr_net: price.summary.cagr_net,
        cash_reinvested_cagr_net: cash.summary.cagr_net,
        price_only_max_drawdown_net: price.summary.max_drawdown_net,
        cash_reinvested_max_drawdown_net: cash.summary.max_drawdown_net,
      },
    },
    prior_price_only_178: {
      n_months: 178,
      first_holding_date: "2012-02-29",
      last_holding_date: "2026-11-30",
      comparable_to_matched_88: false,
      remeasured_by_this_loader: false,
      verified_by_locked_artifact: false,
      note: "Separate earlier period. This loader did not remeasure that baseline.",
    },
    receipts: {
      manifest_sha256: "f309cf12ff54f49847928ad06190fb81871f40f22debfcfb25d5f7a17e482d9b",
      engine_sha256: manifest.engine_sha256,
      issuer_workbook_sha256: manifest.issuer_workbook.sha256,
      extract_sha256: manifest.issuer_workbook.extract_sha256,
      artifact_sha256: manifest.artifact_sha256,
    },
    coverage_notes: {
      issuer_workbook_sha256: manifest.issuer_workbook.sha256,
      extract_sha256: manifest.issuer_workbook.extract_sha256,
      issuer_total_rows: manifest.issuer_total_rows,
      candidate_rows: manifest.candidate_rows,
      excluded_candidate_rows: manifest.excluded_candidate_rows,
      common_panel_distribution_rows: manifest.common_panel_distribution_rows,
      xly_strict_0_006_amount_pass: manifest.coverage.XLY.action_qa.strict_0_006_amount_pass,
      xly_annual_amount_abs_error_usd: manifest.coverage.XLY.action_qa.annual_amount_abs_error_usd,
    },
    limitations: manifest.limitations,
    caveats: [
      "This is a locked matched diagnostic. It is not qualification, not promotion, and not alpha.",
    ],
  };
}

test("measuredNumber keeps zero and drops missing", () => {
  assert.equal(measuredNumber(0), 0);
  assert.equal(measuredNumber(null), null);
  assert.equal(measuredNumber(""), null);
  assert.equal(formatCount(0), "0");
  assert.equal(formatCount(null), "—");
});

test("actual locked artifacts render ordered versus membership counts and issuer receipts", NEEDS_LOCKED, () => {
  const payload = actualPayload();
  assert.equal(payload.matched.n_months, 88);
  assert.equal(payload.matched.ordered_book_list_changes, 34);
  assert.equal(payload.matched.membership_or_weight_changes, 29);
  assert.deepEqual(payload.matched.order_only_holding_dates, ORDER_ONLY);
  const html = industryTotalReturnEvidenceHtml(payload);
  assert.match(html, /data-itre-status="ok"/);
  assert.doesNotMatch(html, /Not qualification/);
  assert.doesNotMatch(html, /Not promotion/);
  assert.doesNotMatch(html, /Not alpha/);
  assert.match(html, /\+0\.6481%/);
  assert.match(html, /-1\.2345%/);
  assert.match(html, /17\.8134%/);
  assert.match(html, /26\.0051%/);
  assert.match(html, /34 ordered ranked-book list changes/);
  assert.match(html, /29 of those months changed target weights or membership/);
  assert.match(html, /5 months changed rank order only/);
  assert.match(html, /2024-06-30, 2026-05-31, 2026-06-30, 2026-07-31, 2026-11-30/);
  assert.doesNotMatch(html, /34 of those formations changed/);
  assert.match(html, /cda51ef2c83cf024abc960ef072cdb7e4b452598d762bc793a99bd1a7c50e663/);
  assert.match(html, /Issuer rows 515; retained 506; quarantined 9; common-panel distributions 365/);
  assert.match(html, /XLY FY25 strict 0.006 USD check: failed/);
  assert.match(html, /0.00620950000000009/);
  assert.match(html, /Earlier 178-month price-only Industry baseline/);
  assert.match(html, /data-itre-comparable="false"/);
  assert.doesNotMatch(html, /Separate period. Not remeasured by this diagnostic/);
  assert.match(html, /2012-02-29/);
  assert.match(html, /2019-08-31/);
  assert.doesNotMatch(html, /0\.8834003082/);
  assert.equal(classifyIndustryTotalReturnStatus(payload), "ok");
});

test("fail-closed payload does not invent metrics", () => {
  const html = industryTotalReturnEvidenceHtml({
    schema_id: "industry_total_return_evidence_v1",
    ok: false,
    status: "invalid",
    reason: "sha256_mismatch:manifest.json",
    authorized: true,
    audience: "operator",
    research_only: true,
    promotion: false,
    profitability_claim: false,
    alpha_claim: false,
    qualification: false,
  });
  assert.match(html, /data-itre-status="error"/);
  assert.match(html, /sha256_mismatch:manifest.json/);
  assert.doesNotMatch(html, /\+0\.6481%/);
  assert.equal(classifyIndustryTotalReturnStatus(null), "unknown");
});

test("unavailable status is classified separately", () => {
  const payload = {
    schema_id: "industry_total_return_evidence_v1",
    ok: false,
    status: "unavailable",
    reason: "artifact_unreadable",
    authorized: true,
    audience: "operator",
    research_only: true,
    promotion: false,
    profitability_claim: false,
    alpha_claim: false,
    qualification: false,
  };
  assert.equal(classifyIndustryTotalReturnStatus(payload), "unavailable");
  const html = industryTotalReturnEvidenceHtml(payload);
  assert.match(html, /data-itre-status="unavailable"/);
  assert.doesNotMatch(html, /\+0\.6481%/);
});

test("omitted schema auth or contradictory profit flag fail closed", NEEDS_LOCKED, () => {
  const base = actualPayload();
  const omittedSchema = { ...base };
  delete omittedSchema.schema_id;
  assert.equal(classifyIndustryTotalReturnStatus(omittedSchema), "invalid");
  assert.doesNotMatch(industryTotalReturnEvidenceHtml(omittedSchema), /\+0\.6481%/);

  const omittedAuth = { ...base };
  delete omittedAuth.authorized;
  assert.equal(classifyIndustryTotalReturnStatus(omittedAuth), "invalid");

  const profit = { ...base, profitability_claim: true };
  assert.equal(classifyIndustryTotalReturnStatus(profit), "invalid");
  const html = industryTotalReturnEvidenceHtml(profit);
  assert.match(html, /data-itre-status="invalid"/);
  assert.doesNotMatch(html, /\+0\.6481%/);
});

test("tenant rejection html does not leak prior baseline or direction", () => {
  const html = industryTotalReturnEvidenceHtml({
    schema_id: "industry_total_return_evidence_v1",
    ok: false,
    status: "rejected",
    reason: "tenant_access_denied",
    authorized: false,
    audience: "tenant",
    research_only: true,
    promotion: false,
    profitability_claim: false,
    alpha_claim: false,
    qualification: false,
    prior_price_only_178: {
      n_months: 178,
      first_holding_date: "2012-02-29",
      cagr_net: -0.008323157723829855,
    },
    matched: { headline: { price_only_cagr_net: 0.006481466626434784 } },
  });
  assert.match(html, /data-itre-status="rejected"/);
  assert.match(html, /Tenant Access Denied/);
  assert.doesNotMatch(html, /178-month/);
  assert.doesNotMatch(html, /2012-02-29/);
  assert.doesNotMatch(html, /\+0\.6481%/);
  assert.doesNotMatch(html, /-1\.2345%/);
  assert.doesNotMatch(html, /cash-reinvested/i);
});

test("untrusted limitation text is escaped", NEEDS_LOCKED, () => {
  const payload = actualPayload();
  payload.limitations = ["<img src=x onerror=alert(1)>"];
  const html = industryTotalReturnEvidenceHtml(payload);
  assert.doesNotMatch(html, /<img src=x/);
  assert.doesNotMatch(html, /onerror=alert/);
});

test("qualification or promotion flags fail closed", NEEDS_LOCKED, () => {
  const payload = actualPayload();
  payload.promotion = true;
  assert.equal(classifyIndustryTotalReturnStatus(payload), "invalid");
  const html = industryTotalReturnEvidenceHtml(payload);
  assert.match(html, /data-itre-status="invalid"/);
  assert.doesNotMatch(html, /\+0\.6481%/);
});

test("missing CAGR stays blank", NEEDS_LOCKED, () => {
  const payload = actualPayload();
  payload.matched.price_only.cagr_net = null;
  payload.matched.headline.price_only_cagr_net = null;
  const html = industryTotalReturnEvidenceHtml(payload);
  assert.match(html, /—/);
  assert.equal(formatSignedPctFromFraction(null), "—");
  assert.equal(formatDrawdownPctFromFraction(0), "0.0000%");
});

test("renderer source has no fetch or live trading calls", () => {
  assert.equal(SRC.includes("fetch("), false);
  assert.equal(SRC.includes("XMLHttpRequest"), false);
  assert.equal(/schwab/i.test(SRC), false);
  const host = {
    listeners: [],
    addEventListener(_type, fn) {
      this.listeners.push(fn);
    },
    removeEventListener() {},
  };
  const unbind = bindIndustryTotalReturnEvidence(host, {});
  assert.equal(typeof unbind, "function");
  unbind();
});
