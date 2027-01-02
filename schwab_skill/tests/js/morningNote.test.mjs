import test from "node:test";
import assert from "node:assert/strict";

const { morningNoteCopy } = await import("../../webapp/static/modules/morningNote.js");

test("before status is checked the note stays neutral", () => {
  assert.deepEqual(morningNoteCopy({}), {
    allow: "",
    name: "",
    risk: "",
  });
  assert.equal(morningNoteCopy({ statusTimedOut: true }).allow, "Scan timed out");
  assert.equal(morningNoteCopy({ signedOut: true }).allow, "Sign in");
  assert.equal(morningNoteCopy({ statusFailed: true }).allow, "Scan status failed");
});

test("empty book is three sentences and does not invent a ticker", () => {
  const note = morningNoteCopy({ statusChecked: true });
  assert.deepEqual(note, {
    allow: "",
    name: "",
    risk: "",
  });
});

test("a running scan does not tell the operator to start another scan", () => {
  const note = morningNoteCopy({ statusChecked: true, scanRunning: true });
  assert.equal(note.risk, "Scan running");
  assert.equal(note.name, "");
});

test("blockers win in halt, then Schwab, then regime order", () => {
  assert.equal(
    morningNoteCopy({ statusChecked: true, killSwitch: true, schwabDisconnected: true, scanBlocked: true }).allow,
    "Trading halt",
  );
  assert.equal(
    morningNoteCopy({ statusChecked: true, schwabDisconnected: true, scanBlocked: true }).allow,
    "Schwab disconnected",
  );
  assert.equal(morningNoteCopy({ statusChecked: true, scanBlocked: true }).allow, "Cash — IWM below 200d");
  assert.equal(morningNoteCopy({ statusChecked: true, scanBlocked: true }).risk, "");
  assert.equal(morningNoteCopy({ statusChecked: true, scanBlocked: true }).name, "");
});

test("first skip-risk on the named row, one sentence", () => {
  const note = morningNoteCopy({
    statusChecked: true,
    row: {
      ticker: "nvda",
      sec_risk_tag: "high",
      advisory: { confidence_bucket: "low" },
      breakout_confirmed: false,
    },
    strategyLabel: "Stage 2 breakout",
  });
  assert.equal(note.name, "NVDA");
  assert.equal(note.risk, "high SEC risk");
  assert.equal(note.risk.includes("low"), false);
});

test("a clean name says why, including the stop rule", () => {
  const note = morningNoteCopy({
    statusChecked: true,
    row: {
      ticker: "AAPL",
      price: 100,
      sma_200: 90,
      _filter_status: "kept",
      sec_risk_tag: "low",
      breakout_confirmed: true,
      advisory: { confidence_bucket: "high" },
    },
    strategyLabel: "Stage 2 breakout",
  });
  assert.equal(note.risk, "Stage 2 breakout · Stop 3% under 200d");
});
