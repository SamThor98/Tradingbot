import { fileURLToPath } from "node:url";
/**
 * Candidate company-history renderer. Actual hardened adapter envelopes only.
 * No network, no dashboard reload, no production 3-name fallback.
 */

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  APPROVED_REPORT111_ADAPTER_SHA256,
  CANDIDATE_COMPANY_HISTORY_FIXED_AS_OF,
  CANDIDATE_COMPANY_HISTORY_INTEGRATION,
  CANDIDATE_COMPANY_HISTORY_SCHEMA_ID,
  CANDIDATE_COMPANY_HISTORY_TICKERS,
  HARDENED_REPORT108_ADAPTER_SHA256,
  candidateCompanyHistoryPath,
  candidateCompanyHistoryUnsupportedHtml,
  canonicalCandidateHistoryDigest,
  classifyCandidateCompanyHistoryPayload,
  isCandidateCompanyHistoryTicker,
  researchCandidateCompanyHistoryHtml,
} from "../../webapp/static/modules/researchCandidateCompanyHistory.js";
import { classifyCompanyOperatingHistoryPayload } from "../../webapp/static/modules/researchCompanyOperatingHistory.js";

const MODULE_SRC = readFileSync(
  new URL("../../webapp/static/modules/researchCandidateCompanyHistory.js", import.meta.url),
  "utf8",
);
const CSS_SRC = readFileSync(
  new URL("../../webapp/static/researchCandidateCompanyHistory.css", import.meta.url),
  "utf8",
);
const ENVELOPE_ROOT = fileURLToPath(new URL("../fixtures/js_envelopes/report110_candidate_history_renderer", import.meta.url));

function load(name) {
  return JSON.parse(readFileSync(`${ENVELOPE_ROOT}/${name}`, "utf8"));
}

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

const MSFT = load("msft_operator.json");
const CAT = load("cat_operator.json");
const AMZN = load("amzn_operator.json");
const AVGO = load("avgo_operator.json");
const AMD = load("amd_operator.json");
const META = load("meta_operator.json");
const GOOGL = load("googl_operator.json");
const WMT = load("wmt_operator.json");
const TENANT = load("tenant_msft.json");
const WRONG_CUTOFF = load("wrong_cutoff_msft.json");
const META_FIRST5 = load("meta_rejected_first5.json");
const WMT_FIRST5 = load("wmt_rejected_first5.json");
const AAPL = load("aapl_rejected.json");
const INVALID_ASOF = load("invalid_asof_msft.json");
const TENANT_META = load("tenant_meta.json");
const MSFT_SHARD = load("msft_rejected_shard.json");
const GOOG = load("goog_rejected_shard.json");
const WRONG_CUTOFF_META = load("wrong_cutoff_meta.json");

const EIGHT = [MSFT, CAT, AMZN, AVGO, AMD, META, GOOGL, WMT];

test("module stays fetch-free and does not invent a live path", () => {
  assert.equal(MODULE_SRC.includes("fetch("), false);
  assert.equal(MODULE_SRC.includes("XMLHttpRequest"), false);
  assert.equal(MODULE_SRC.includes("8182"), false);
  assert.equal(MODULE_SRC.includes("8183"), false);
  assert.equal(candidateCompanyHistoryPath(), "");
  assert.equal(CANDIDATE_COMPANY_HISTORY_INTEGRATION.mounted, false);
  assert.equal(CANDIDATE_COMPANY_HISTORY_INTEGRATION.autoFetch, false);
  assert.equal(CANDIDATE_COMPANY_HISTORY_INTEGRATION.fallbackTicker, "");
  assert.deepEqual([...CANDIDATE_COMPANY_HISTORY_TICKERS], ["MSFT", "CAT", "AMZN", "AVGO", "AMD", "META", "GOOGL", "WMT"]);
  assert.equal(CANDIDATE_COMPANY_HISTORY_SCHEMA_ID, "research_company_operating_history_v1");
  assert.equal(CANDIDATE_COMPANY_HISTORY_FIXED_AS_OF, "2026-12-29");
  assert.equal(HARDENED_REPORT108_ADAPTER_SHA256, "00dd5aa2dc52a709d5ddabc0f3f03681628a46c4151c174b8886cb4ff104815f");
  assert.equal(APPROVED_REPORT111_ADAPTER_SHA256, "fd80ed7fe7c685c4c906a6d594d97439812a446ab57b693c7eb35ea86868e565");
  assert.equal(isCandidateCompanyHistoryTicker("meta"), true);
  assert.equal(isCandidateCompanyHistoryTicker("GOOG"), false);
  assert.equal(isCandidateCompanyHistoryTicker("AAPL"), false);
  assert.match(CSS_SRC, /rcch-receipt-scroll/);
  assert.match(CSS_SRC, /max-width: 720px/);
});

test("actual eight-name operator envelopes classify with source-specific pins", () => {
  for (const payload of EIGHT) {
    const gate = classifyCandidateCompanyHistoryPayload(payload, { expectedTicker: payload.ticker });
    assert.equal(gate.ok, true, `${payload.ticker} ${gate.reason || ""}`);
    assert.equal(payload.quarters.length, 12);
    assert.equal(payload.as_of, "2026-12-29");
    assert.equal(payload.audience, "operator");
    assert.equal(payload.authorization, "canonical_quarantine");
    assert.equal(payload.pit_certified, false);
    assert.equal(payload.alpha, null);
    assert.equal(canonicalCandidateHistoryDigest(payload.quarters).length, 64);
    assert.equal(canonicalCandidateHistoryDigest(payload.receipts).length, 64);
  }
  for (const payload of [MSFT, CAT, AMZN, AVGO, AMD]) {
    assert.equal(payload.source_profile, "candidate_reviewed_quarantine");
  }
  for (const payload of [META, GOOGL, WMT]) {
    assert.equal(payload.source_profile, "shard_reviewed_quarantine");
  }
  assert.equal(MSFT.quarters[0].revenue.raw, 92279000000);
  assert.equal(AMZN.quarters[0].revenue.raw, 201944000000);
  assert.equal(AMD.quarters[0].revenue.raw, 13377000000);
  assert.equal(META.quarters[0].revenue.raw, 64601000000);
});

test("frozen 3-name classifier rejects candidate and shard envelopes", () => {
  assert.equal(classifyCompanyOperatingHistoryPayload(MSFT).ok, false);
  assert.equal(classifyCompanyOperatingHistoryPayload(META).ok, false);
});

test("rendered pins keep unknown metrics honest", () => {
  const msftHtml = researchCandidateCompanyHistoryHtml(MSFT, { expectedTicker: "MSFT" });
  const amznHtml = researchCandidateCompanyHistoryHtml(AMZN, { expectedTicker: "AMZN" });
  const amdHtml = researchCandidateCompanyHistoryHtml(AMD, { expectedTicker: "AMD" });
  const catHtml = researchCandidateCompanyHistoryHtml(CAT, { expectedTicker: "CAT" });
  const avgoHtml = researchCandidateCompanyHistoryHtml(AVGO, { expectedTicker: "AVGO" });
  const metaHtml = researchCandidateCompanyHistoryHtml(META, { expectedTicker: "META" });
  const googlHtml = researchCandidateCompanyHistoryHtml(GOOGL, { expectedTicker: "GOOGL" });
  const wmtHtml = researchCandidateCompanyHistoryHtml(WMT, { expectedTicker: "WMT" });

  assert.match(msftHtml, /92,279m/);
  assert.match(amznHtml, /201,944m/);
  assert.match(amdHtml, /13,377m/);
  assert.match(metaHtml, /64,601m/);
  assert.match(msftHtml, /not a backtest/);
  assert.match(msftHtml, /tabindex="0"/);
  assert.match(msftHtml, /Reviewed quarter digest/);

  const catNi = [...catHtml.matchAll(/data-rcch-driver="net_income">([^<]*)/g)].map((row) => row[1]);
  const avgoNi = [...avgoHtml.matchAll(/data-rcch-driver="net_income">([^<]*)/g)].map((row) => row[1]);
  assert.equal(catNi.length, 12);
  assert.equal(avgoNi.length, 12);
  assert.equal(catNi.every((value) => value.startsWith("Unknown")), true);
  assert.equal(avgoNi.every((value) => value.startsWith("Unknown")), true);

  for (const end of ["2025-12-27", "2025-09-27", "2025-06-28"]) {
    const rowHtml = amdHtml.split(`data-period-end="${end}"`)[1].split("</tr>")[0];
    assert.match(rowHtml, /data-rcch-driver="operating_cash_flow">Unknown/);
    assert.match(rowHtml, /alias_same_period_conflict/);
  }

  const googlQ4 = googlHtml.split('data-period-end="2025-12-31"')[1].split("</tr>")[0];
  assert.match(googlQ4, /data-rcch-driver="revenue">Unknown/);
  assert.match(googlQ4, /data-rcch-driver="operating_margin">Unknown/);
  assert.match(googlQ4, /q4_derivation_unavailable/);

  const wmtRev = [...wmtHtml.matchAll(/data-rcch-driver="revenue">([^<]*)/g)].map((row) => row[1]);
  const wmtMargin = [...wmtHtml.matchAll(/data-rcch-driver="operating_margin">([^<]*)/g)].map((row) => row[1]);
  assert.equal(wmtRev.length, 12);
  assert.equal(wmtMargin.length, 12);
  assert.equal(wmtRev.every((value) => value.startsWith("Unknown")), true);
  assert.equal(wmtMargin.every((value) => value.startsWith("Unknown")), true);
  assert.match(wmtHtml, /alias_same_period_conflict/);
});

test("fail-closed envelopes and adversarial mutations do not render quarters", () => {
  for (const payload of [TENANT, WRONG_CUTOFF, META_FIRST5, WMT_FIRST5, AAPL, INVALID_ASOF, TENANT_META, MSFT_SHARD, GOOG, WRONG_CUTOFF_META]) {
    const gate = classifyCandidateCompanyHistoryPayload(payload);
    assert.equal(gate.ok, false);
    const html = researchCandidateCompanyHistoryHtml(payload);
    assert.equal(html.includes("Twelve-quarter revenue and net income"), false);
  }

  const skipped = clone(MSFT);
  skipped.quarters[1].start = "2026-04-02";
  assert.match(classifyCandidateCompanyHistoryPayload(skipped).reason, /twelve contiguous/);

  const overlap = clone(MSFT);
  overlap.quarters[1].end = "2026-07-01";
  assert.match(classifyCandidateCompanyHistoryPayload(overlap).reason, /twelve contiguous/);

  const fiscal = clone(MSFT);
  fiscal.quarters[1].fiscal_period = "Q2";
  assert.match(classifyCandidateCompanyHistoryPayload(fiscal).reason, /twelve contiguous/);

  const future = clone(MSFT);
  future.receipts[0].accepted_at = "2026-12-30T00:00:00.000Z";
  future.receipts[0].availability_intraday = "2026-12-30T00:00:00.000Z";
  assert.match(classifyCandidateCompanyHistoryPayload(future).reason, /receipts are incomplete/);

  const shadow = clone(MSFT);
  shadow.receipts[0].availability_basis = "date_only_filing";
  assert.match(classifyCandidateCompanyHistoryPayload(shadow).reason, /receipts are incomplete/);

  const duplicate = clone(MSFT);
  duplicate.receipts.push(clone(duplicate.receipts[0]));
  assert.match(classifyCandidateCompanyHistoryPayload(duplicate).reason, /receipts are incomplete/);

  const forgedUnknown = clone(CAT);
  forgedUnknown.quarters[0].net_income.raw = 1;
  forgedUnknown.quarters[0].net_income.value = "0.000001";
  forgedUnknown.quarters[0].net_income.usd_millions = "0.000001";
  assert.match(classifyCandidateCompanyHistoryPayload(forgedUnknown).reason, /unknown metrics/);

  const forgedMargin = clone(WMT);
  forgedMargin.quarters[0].operating_margin.status = "measured";
  forgedMargin.quarters[0].operating_margin.raw = 0.1;
  forgedMargin.quarters[0].operating_margin.value = 0.1;
  forgedMargin.quarters[0].operating_margin.raw_unit = "decimal";
  assert.match(classifyCandidateCompanyHistoryPayload(forgedMargin).reason, /unknown metrics/);

  const clock = clone(MSFT);
  clock.quarters[0].revenue.provenance.filed = "2026-10-27";
  assert.match(classifyCandidateCompanyHistoryPayload(clock).reason, /monetary fields/);

  const digestOnly = clone(MSFT);
  digestOnly.quarters[0].revenue.raw = 92279000001;
  digestOnly.quarters[0].revenue.usd_millions = "92279.000001";
  digestOnly.quarters[0].revenue.value = "92279.000001";
  assert.match(classifyCandidateCompanyHistoryPayload(digestOnly).reason, /digest/);

  const selfDeclared = clone(MSFT);
  selfDeclared.provenance.reviewed_history.sha256 = "0".repeat(64);
  assert.match(classifyCandidateCompanyHistoryPayload(selfDeclared).reason, /signed provenance/);

  const profile = clone(META);
  profile.source_profile = "candidate_reviewed_quarantine";
  assert.equal(classifyCandidateCompanyHistoryPayload(profile).ok, false);

  const identity = clone(MSFT);
  identity.identity.cik = "0000000000";
  assert.equal(classifyCandidateCompanyHistoryPayload(identity).ok, false);
});

test("text escaping and unsupported ticker stay fail-closed", () => {
  const poisoned = clone(MSFT);
  poisoned.identity.entity_name = `<img src=x onerror=alert(1)>`;
  const html = researchCandidateCompanyHistoryHtml(poisoned);
  assert.equal(html.includes("<img src=x"), false);

  const unsupported = candidateCompanyHistoryUnsupportedHtml(`<script>alert(1)</script>`);
  assert.equal(unsupported.includes("<script>"), false);
  assert.match(unsupported, /&lt;script&gt;/);
  assert.match(unsupported, /META, GOOGL, and WMT/);
  assert.match(unsupported, /No fallback quarters are shown/);
});
