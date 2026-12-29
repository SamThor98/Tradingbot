import test from "node:test";
import assert from "node:assert/strict";

const { morningNoteCopy } = await import("../../webapp/static/modules/morningNote.js");

test("before status is checked the note stays neutral", () => {
  assert.deepEqual(morningNoteCopy({}), {
    allow: "Checking whether scans are allowed.",
    name: "No name to open yet.",
    risk: "Waiting for connection status.",
  });
  assert.equal(morningNoteCopy({ statusTimedOut: true }).allow, "Scan status timed out.");
  assert.equal(morningNoteCopy({ signedOut: true }).allow, "Scans are blocked: sign in first.");
  assert.equal(morningNoteCopy({ statusFailed: true }).allow, "Scan status failed.");
});

test("empty book is three sentences and does not invent a ticker", () => {
  const note = morningNoteCopy({ statusChecked: true });
  assert.deepEqual(note, {
    allow: "Scans are allowed.",
    name: "No name to open yet.",
    risk: "Run a scan.",
  });
});

test("a running scan does not tell the operator to start another scan", () => {
  const note = morningNoteCopy({ statusChecked: true, scanRunning: true });
  assert.equal(note.risk, "Scan running. Results appear when it finishes.");
  assert.equal(note.name, "No name to open yet.");
});

test("blockers win in halt, then Schwab, then regime order", () => {
  assert.equal(
    morningNoteCopy({ statusChecked: true, killSwitch: true, schwabDisconnected: true, scanBlocked: true }).allow,
    "Scans are blocked: trading halt.",
  );
  assert.equal(
    morningNoteCopy({ statusChecked: true, schwabDisconnected: true, scanBlocked: true }).allow,
    "Scans are blocked: Schwab is not connected.",
  );
  assert.equal(morningNoteCopy({ statusChecked: true, scanBlocked: true }).allow, "Scans are blocked: regime.");
  assert.equal(
    morningNoteCopy({ statusChecked: true, scanBlocked: true }).risk,
    "No candidate while entries are blocked.",
  );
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
  assert.equal(note.name, "Open NVDA first.");
  assert.equal(note.risk, "Skip it if you will not hold through a high SEC-risk tag.");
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
  assert.equal(note.risk, "Clean: Stage 2 breakout, stop is 3% under the 200-day.");
});
