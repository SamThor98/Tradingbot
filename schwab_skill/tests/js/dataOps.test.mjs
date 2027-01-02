/**
 * Ops /data helpers: humanized enums and agent boards without raw dumps.
 */
import test from "node:test";
import assert from "node:assert/strict";

import {
  humanizeEnum,
  renderAgentMonitorOps,
  renderTabAgentsOps,
  stripDebugNoise,
} from "../../webapp/static/proto/terminal/data.js";

test("data.js humanizeEnum covers the required operator enums", () => {
  assert.equal(humanizeEnum("WAITING_FOR_YOU"), "Waiting");
  assert.equal(humanizeEnum("waiting_for_you"), "Waiting");
  assert.equal(humanizeEnum("HM_TASK"), "Task");
  assert.equal(humanizeEnum("PROMPT_MESSAGE_UNKNOWN"), "No message");
  assert.equal(humanizeEnum("TICKER_STILL_OPEN"), "Open");
  assert.equal(humanizeEnum("HOLD_OFF_OPEN"), "Hold off");
  assert.equal(humanizeEnum("HEALTHY"), "Healthy");
  assert.equal(stripDebugNoise("[SHADOW] - [DEBUG FAIL] DEBUG: keep"), "keep");
});

test("ops agent renderers hide raw enums and keep prompts collapsed", () => {
  const monitor = renderAgentMonitorOps({
    summary: { on_task: 1, waiting_for_you: 1, drifted: 0, stale: 0, off: 0, attention: ["today/scan: waiting_for_you"] },
    objective: { statement: "Score long or cash." },
    lab: { status: "idle", task: "Overnight lab", flags: [] },
    grok: { status: "off", mode: "off", task: "Advisory review" },
    workers: [
      {
        id: "today/scan",
        status: "waiting_for_you",
        task: "Line 1599: Review all symbols.",
        flags: ["HM_TASK"],
        live: { excerpt: "Line 1608: keep going." },
        candidates: [],
      },
    ],
  });
  assert.match(monitor, /Waiting/);
  assert.match(monitor, /<summary>Prompt<\/summary>/);
  assert.doesNotMatch(monitor, /waiting_for_you/);
  assert.doesNotMatch(monitor, /HM_TASK/);
  assert.doesNotMatch(monitor, /Line 1599:/);

  const board = renderTabAgentsOps({
    tabs: [
      {
        tab_id: "today",
        pending_reviews: [],
        prompts: [
          {
            prompt_key: "scan_prompt",
            live: { id: "v3", status: "live", text: "Line 1599: Review all symbols." },
            shadow: { id: "v4", status: "shadow" },
            pending: [],
            retired: [],
          },
        ],
      },
    ],
  });
  assert.match(board, /Scan Prompt/);
  assert.match(board, /Approve/);
  assert.doesNotMatch(board, /scan_prompt/);
});
