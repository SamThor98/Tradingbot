/**
 * Agent monitor copy: humanized enums, collapsed prompts, no order disclaimers.
 */
import test from "node:test";
import assert from "node:assert/strict";

import {
  humanizeEnum,
  renderAgentMonitorHtml,
  stripDebugNoise,
} from "../../webapp/static/panels/agentMonitor.js";

test("humanizeEnum maps operator enums and strips debug prefixes", () => {
  assert.equal(humanizeEnum("WAITING_FOR_YOU"), "Waiting");
  assert.equal(humanizeEnum("waiting_for_you"), "Waiting");
  assert.equal(humanizeEnum("HM_TASK"), "Task");
  assert.equal(humanizeEnum("PROMPT_MESSAGE_UNKNOWN"), "No message");
  assert.equal(humanizeEnum("TICKER_STILL_OPEN"), "Open");
  assert.equal(humanizeEnum("HOLD_OFF_OPEN"), "Hold off");
  assert.equal(humanizeEnum("[SHADOW] - [DEBUG FAIL] waiting_for_you"), "Waiting");
  assert.equal(humanizeEnum("DEBUG: ON_TASK"), "On task");
  assert.equal(stripDebugNoise("Line 1599: Review all symbols"), "Review all symbols");
});

test("renderAgentMonitorHtml hides raw enums, prompt dumps, and order disclaimers", () => {
  const html = renderAgentMonitorHtml({
    summary: {
      on_task: 1,
      waiting_for_you: 1,
      drifted: 0,
      stale: 0,
      off: 0,
      attention: ["today/scan: waiting_for_you"],
    },
    objective: { statement: "Score long or cash." },
    lab: { status: "idle", task: "Overnight lab", flags: [], report: { night_id: "2026-12-31" } },
    grok: { status: "off", mode: "off", task: "Advisory review" },
    workers: [
      {
        id: "today/scan",
        status: "waiting_for_you",
        task: "Line 1599: Review all symbols before ranking.",
        flags: ["waiting_for_you", "HM_TASK"],
        live: { id: "v3", excerpt: "Line 1608: DEBUG: keep the live prompt intact.", contract_ok: true },
        candidates: [],
        last_decisions: [{ ticker: "ETON", as_of: "2026-12-30", decision: "HOLD_OFF_OPEN", realized_return_pct: 1.25 }],
      },
    ],
    last_scan_votes: [],
    recent_packets: [{ created_at: "2026-12-31", ticker: "ETON", kind: "HM_TASK", verdict: "TICKER_STILL_OPEN", rationale: "ok" }],
    notes: ["Approve, reject, and rollback stay on the Tab agents panel. This monitor does not place orders."],
  });
  const visible = html.replace(/<[^>]+>/g, " ");
  assert.match(visible, /Waiting/);
  assert.match(visible, /Hold off/);
  assert.match(html, /<details class="agent-prompt-details"><summary>Prompt<\/summary>/);
  assert.doesNotMatch(visible, /waiting_for_you/);
  assert.doesNotMatch(visible, /HOLD_OFF_OPEN/);
  assert.doesNotMatch(visible, /HM_TASK/);
  assert.doesNotMatch(visible, /TICKER_STILL_OPEN/);
  assert.doesNotMatch(visible, /does not place orders/);
  assert.doesNotMatch(visible, /Line 1599:/);
  assert.match(visible, /Review all symbols before ranking/);
});
