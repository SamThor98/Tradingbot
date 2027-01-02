/**
 * Tab agents board copy: humanized statuses and collapsed prompt text.
 */
import test from "node:test";
import assert from "node:assert/strict";

import { renderTabAgentsHtml } from "../../webapp/static/panels/tabAgents.js";

test("renderTabAgentsHtml humanizes statuses and keeps prompt text collapsed", () => {
  const html = renderTabAgentsHtml({
    digest: {
      day: "2026-12-31",
      tabs: [{ tab_id: "today", live: [{ prompt_key: "scan_prompt", version_id: "v3", n: 4 }], events: [{ action: "waiting_for_you" }] }],
      errors: [],
    },
    tabs: [
      {
        tab_id: "today",
        pending_reviews: [{ prompt_key: "scan_prompt", id: "v4", n: 2 }],
        prompts: [
          {
            prompt_key: "scan_prompt",
            live: { id: "v3", status: "live", n: 4, text: "Line 1599: Review all symbols." },
            shadow: { id: "v4", status: "shadow", n: 2, text: "DEBUG: candidate prompt" },
            pending: [],
            retired: [{ id: "v2", status: "retired" }],
          },
        ],
      },
    ],
  });
  assert.match(html, /Scan Prompt/);
  assert.match(html, /Live/);
  assert.match(html, /Shadow/);
  assert.match(html, /Waiting/);
  assert.match(html, /<summary>Prompt<\/summary>/);
  assert.match(html, /n=\d/);
  assert.doesNotMatch(html, /scan_prompt/);
  assert.doesNotMatch(html, /waiting_for_you/);
  assert.doesNotMatch(html, />shadow</);
});
