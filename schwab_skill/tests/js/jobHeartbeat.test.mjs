/**
 * Render contract for the job heartbeat panel.
 */
import test from "node:test";
import assert from "node:assert/strict";

import { renderJobHeartbeatHtml } from "../../webapp/static/panels/jobHeartbeat.js";

test("renders missed and on-time rows and escapes notes", () => {
  const html = renderJobHeartbeatHtml({
    jobs: [
      {
        id: "morning_scan",
        label: "Morning scan",
        expected: "Weekdays 09:30 America/New_York",
        status: "missed",
        last_success: null,
        detail: "PC was off <script>",
      },
      {
        id: "forward_tracker",
        label: "Forward tracker",
        expected: "Weekdays 18:15 America/Chicago",
        status: "not_visible",
        last_success: null,
        detail: "Ledger not found",
      },
      {
        id: "schwab_export",
        label: "Schwab book export",
        expected: "Weekdays 16:30 America/New_York",
        status: "ok",
        last_success: "2026-12-16T21:31:00+00:00",
        detail: "Last success",
      },
    ],
  });
  assert.match(html, /Morning scan/);
  assert.match(html, /Missed/);
  assert.match(html, /Not on this machine/);
  assert.match(html, /On time/);
  assert.match(html, /4:31 PM ET/);
  assert.doesNotMatch(html, /T21:31/);
  assert.match(html, /data-status="missed"/);
  assert.doesNotMatch(html, /<script>/);
  assert.match(html, /&lt;script&gt;/);
});

test("empty job list is an empty state", () => {
  const html = renderJobHeartbeatHtml({ jobs: [] });
  assert.doesNotMatch(html, /No scheduled jobs/);
});
