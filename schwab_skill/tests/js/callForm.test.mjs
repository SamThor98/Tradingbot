import test from "node:test";
import assert from "node:assert/strict";

import {
  callFormHtml,
  chicagoToday,
  emptyCallForm,
  formIsUntouched,
  humanizeCatalystType,
  payloadFromCallForm,
  plainCallError,
  scorecardHtml,
} from "../../webapp/static/proto/terminal/callForm.js";

test("chicagoToday uses America/Chicago", () => {
  assert.equal(chicagoToday(new Date("2027-01-02T04:30:00Z")), "2027-01-01");
  assert.equal(chicagoToday(new Date("2027-01-02T06:30:00Z")), "2027-01-02");
});

test("empty form prefills ticker and leaves scores blank", () => {
  const form = emptyCallForm("eton");
  assert.equal(form.ticker, "ETON");
  assert.equal(form.entry, "");
  assert.equal(form.date, chicagoToday());
  assert.equal(form.stop_tier, "");
  assert.equal(form.catalyst_type, "");
  assert.equal(form.questions.length, 4);
  assert.ok(form.questions.every((row) => row.score === "" && row.confidence === ""));
  assert.equal(formIsUntouched(form), true);
});

test("blank entry means next session open", () => {
  const payload = payloadFromCallForm(emptyCallForm("RSKD"));
  assert.equal(payload.entry, null);
  assert.equal(payload.ticker, "RSKD");
  assert.equal(payload.stop_tier, null);
  assert.equal(payload.catalyst_type, "");
});

test("form html does not prefill model scores", () => {
  const html = callFormHtml(emptyCallForm("ETON"));
  assert.match(html, /value="ETON"/);
  assert.match(html, /placeholder="Next open"/);
  assert.match(html, /Capital in/);
  assert.match(html, /Price confirms/);
  assert.match(html, /Catalyst/);
  assert.match(html, /Inflection/);
  assert.match(html, />Catalyst</);
  assert.doesNotMatch(html, /chip active" data-q=/);
  assert.doesNotMatch(html, /chip active" data-stop-tier=/);
  assert.doesNotMatch(html, /capital_flows confidence/);
  assert.doesNotMatch(html, /unknown/i);
  assert.doesNotMatch(html, /data-quality/i);
  assert.doesNotMatch(html, /selected>Earnings/);
});

test("plain errors never show snake_case", () => {
  assert.equal(plainCallError({ error: "HTTP 400", data: { detail: "Stop" } }), "Stop");
  assert.equal(plainCallError({ error: "stop_tier_must_be_1_to_4" }), "Could not log");
});

test("catalyst types render as short labels", () => {
  assert.equal(humanizeCatalystType("thesis_hold"), "Thesis");
  assert.equal(humanizeCatalystType("pdufa"), "PDUFA");
  assert.equal(humanizeCatalystType("earnings"), "Earnings");
  assert.equal(humanizeCatalystType("phase3"), "Phase 3");
  assert.equal(humanizeCatalystType("investor_day"), "Investor day");
  assert.equal(humanizeCatalystType("price_target"), "Price target");
  assert.equal(humanizeCatalystType("PDUFA"), "PDUFA");
  assert.equal(humanizeCatalystType("custom_event"), "Custom Event");
  assert.equal(humanizeCatalystType("unclassified"), "");
  const html = callFormHtml({ ...emptyCallForm("RSKD"), catalyst_type: "thesis_hold" });
  assert.match(html, /selected>Thesis/);
  assert.doesNotMatch(html, /thesis_hold/);
});

test("scorecard html stays empty until ready", () => {
  assert.equal(scorecardHtml({ ready: false, scorecard: null }), "");
  assert.equal(scorecardHtml(null), "");
  const html = scorecardHtml({
    ready: true,
    scorecard: {
      label: "Early",
      beat_all: true,
      beat: { spy: { mean_excess: 0.012 }, iwm: { mean_excess: -0.004 }, rsp: { mean_excess: 0.003 } },
      questions: [
        { label: "Capital in", rank_correlation: 0.41, enough: true },
        { label: "Inflection", rank_correlation: null, enough: false },
      ],
    },
  });
  assert.match(html, /Early/);
  assert.match(html, /SPY/);
  assert.match(html, /Beat SPY, IWM, RSP/);
  assert.match(html, />Yes</);
  assert.match(html, /Predictive value/);
  assert.match(html, /Capital in/);
  assert.doesNotMatch(html, /Inflection/);
});
