import test from "node:test";
import assert from "node:assert/strict";

import {
  callFormHtml,
  chicagoToday,
  emptyCallForm,
  payloadFromCallForm,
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
  assert.equal(form.questions.length, 4);
  assert.ok(form.questions.every((row) => row.score === "" && row.confidence === ""));
});

test("blank entry means next session open", () => {
  const payload = payloadFromCallForm(emptyCallForm("RSKD"));
  assert.equal(payload.entry, null);
  assert.equal(payload.ticker, "RSKD");
});

test("form html does not prefill model scores", () => {
  const html = callFormHtml(emptyCallForm("ETON"));
  assert.match(html, /value="ETON"/);
  assert.match(html, /placeholder="Next open"/);
  assert.match(html, /Capital in/);
  assert.match(html, /Price confirms/);
  assert.match(html, /Catalyst/);
  assert.match(html, /Inflection/);
  assert.doesNotMatch(html, /chip active" data-q=/);
  assert.doesNotMatch(html, /capital_flows confidence/);
  assert.doesNotMatch(html, /unknown/i);
  assert.doesNotMatch(html, /data-quality/i);
});

test("scorecard html stays empty until ready", () => {
  assert.equal(scorecardHtml({ ready: false, scorecard: null }), "");
  assert.equal(scorecardHtml(null), "");
  const html = scorecardHtml({
    ready: true,
    scorecard: {
      label: "Early",
      beat: { spy: { mean_excess: 0.012 }, iwm: { mean_excess: -0.004 }, rsp: { mean_excess: 0.003 } },
      questions: [{ label: "Capital in", rank_correlation: 0.41 }],
    },
  });
  assert.match(html, /Early/);
  assert.match(html, /SPY/);
  assert.match(html, /Capital in/);
});
