import test from "node:test";
import assert from "node:assert/strict";

import {
  TODAY_BOOT_TIMEOUT_MS,
  bootDeadlineReached,
  connectionSurface,
  queueSurface,
  scanSurface,
} from "../../webapp/static/modules/todayBoot.js";

test("boot deadline is 20 seconds and ignores a bad clock", () => {
  assert.equal(TODAY_BOOT_TIMEOUT_MS, 20_000);
  assert.equal(bootDeadlineReached(1_000, 20_999), false);
  assert.equal(bootDeadlineReached(1_000, 21_000), true);
  assert.equal(bootDeadlineReached("nope", 21_000), false);
});

test("connection stays checking until a real status or a timeout", () => {
  assert.equal(connectionSurface().label, "Checking connection");
  assert.equal(connectionSurface().retry, false);
  assert.equal(connectionSurface({ phase: "timed_out" }).label, "Connection check timed out");
  assert.equal(connectionSurface({ phase: "timed_out" }).retry, true);
  assert.equal(
    connectionSurface({ phase: "ready", authState: "connected" }).label,
    "Schwab connected",
  );
  assert.equal(
    connectionSurface({ phase: "ready", authState: "disconnected" }).label,
    "Schwab disconnected",
  );
  const failed = connectionSurface({ phase: "error", probeError: "Status check unavailable." });
  assert.equal(failed.label, "Health check failed");
  assert.equal(failed.retry, true);
  assert.match(failed.detail, /Status check unavailable/);
});

test("queue resolves to clear, a count, an error, or a timeout", () => {
  assert.equal(queueSurface().label, "Loading queue");
  assert.equal(queueSurface({ phase: "ready", pending: 0 }).label, "Queue clear");
  assert.equal(queueSurface({ phase: "ready", pending: 2 }).label, "2 pending");
  const failed = queueSurface({ pendingError: "Pending trades unavailable: network error" });
  assert.equal(failed.label, "Queue unavailable");
  assert.equal(failed.retry, true);
  const timedOut = queueSurface({ phase: "timed_out", pending: null });
  assert.equal(timedOut.label, "Queue check timed out");
  assert.equal(timedOut.retry, true);
});

test("scan table does not show a progress bar until a scan is running", () => {
  const checking = scanSurface();
  assert.equal(checking.headline, "Checking last scan");
  assert.equal(checking.showProgress, false);
  assert.equal(checking.retry, false);

  const empty = scanSurface({ phase: "ready" });
  assert.equal(empty.phase, "empty");
  assert.equal(empty.headline, "");
  assert.equal(empty.showProgress, false);

  const noneKept = scanSurface({ phase: "ready", scanAt: "2026-12-15T14:00:00Z", rowCount: 0 });
  assert.equal(noneKept.headline, "0 qualified");
  assert.equal(noneKept.showProgress, false);

  const blocked = scanSurface({
    phase: "ready",
    scanAt: "2026-12-15T14:00:00Z",
    rowCount: 0,
    blocked: true,
    blockedReason: "regime",
  });
  assert.equal(blocked.headline, "Cash — IWM below 200d");
  assert.equal(blocked.detail, "");
  const coded = scanSurface({
    phase: "ready",
    scanAt: "2026-12-15T14:00:00Z",
    rowCount: 0,
    blocked: true,
    blockedReason: "bear_regime_spy_below_200sma",
  });
  assert.equal(coded.headline, "Cash — IWM below 200d");
  assert.equal(coded.detail, "");
  assert.doesNotMatch(coded.headline, /bear regime/);
  assert.equal(coded.headline.includes("_"), false);

  const thin = scanSurface({
    phase: "ready",
    scanAt: "2026-12-15T14:00:00Z",
    rowCount: 0,
    dataQuality: "stale",
  });
  assert.equal(thin.headline, "Scan data thin");

  const incomplete = scanSurface({
    phase: "ready",
    scanAt: "2026-12-15T14:00:00Z",
    rowCount: 0,
    incomplete: true,
  });
  assert.equal(incomplete.headline, "Scan incomplete");

  const loaded = scanSurface({ phase: "ready", scanAt: "2026-12-15T14:00:00Z", rowCount: 3 });
  assert.equal(loaded.phase, "success");
  assert.equal(loaded.showProgress, false);
  assert.equal(loaded.tableMessage, "");

  const running = scanSurface({ phase: "ready", running: true });
  assert.equal(running.showProgress, true);
  assert.equal(running.headline, "Scan running");

  const timedOut = scanSurface({ phase: "timed_out", running: true });
  assert.equal(timedOut.headline, "Scan status timed out");
  assert.equal(timedOut.retry, true);
  assert.equal(timedOut.showProgress, false);

  const failed = scanSurface({ phase: "error", error: "Scan results failed: disk" });
  assert.equal(failed.retry, true);
  assert.match(failed.detail, /disk/);
  assert.equal(failed.showProgress, false);
});
