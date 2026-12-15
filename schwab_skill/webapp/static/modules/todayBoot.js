/**
 * Today tab boot surfaces.
 *
 * Checking connection, the queue line, and the scan table each start neutral
 * and must land on success, empty, or error. Error and timeout offer a retry.
 * A scan progress bar is only for a scan that is actually running.
 */

export const TODAY_BOOT_TIMEOUT_MS = 20_000;

export function bootDeadlineReached(startedAt, now, timeoutMs = TODAY_BOOT_TIMEOUT_MS) {
  const start = Number(startedAt);
  const clock = Number(now);
  if (!Number.isFinite(start) || !Number.isFinite(clock)) return false;
  return clock - start >= timeoutMs;
}

export function connectionSurface({
  phase = "checking",
  authState = "unknown",
  probeFailed = false,
  probeError = "",
} = {}) {
  if (probeFailed || phase === "error") {
    return {
      phase: "error",
      label: "Health check failed",
      tone: "blocked",
      detail: probeError || "Connection status did not load. Press Retry.",
      retry: true,
    };
  }
  if (phase === "timed_out") {
    return {
      phase: "error",
      label: "Connection check timed out",
      tone: "blocked",
      detail: "Status did not answer in time. Press Retry.",
      retry: true,
    };
  }
  const auth = String(authState || "").toLowerCase();
  if (phase === "ready" && auth === "connected") {
    return {
      phase: "success",
      label: "Schwab connected",
      tone: "healthy",
      detail: "Schwab market data and account APIs responded.",
      retry: false,
    };
  }
  if (phase === "ready" && auth === "disconnected") {
    return {
      phase: "success",
      label: "Schwab disconnected",
      tone: "blocked",
      detail: "No usable Schwab session. Reconnect before staging.",
      retry: false,
    };
  }
  if (phase === "ready" && auth === "unverified") {
    return {
      phase: "success",
      label: "Schwab verifying",
      tone: "attention",
      detail: "Tokens saved but the live API has not confirmed yet.",
      retry: false,
    };
  }
  return {
    phase: "loading",
    label: "Checking connection",
    tone: "neutral",
    detail: "Waiting for the health probe.",
    retry: false,
  };
}

export function queueSurface({ phase = "checking", pending = null, pendingError = "" } = {}) {
  const errorText = String(pendingError || "").trim();
  if (errorText || phase === "error") {
    return {
      phase: "error",
      label: "Queue unavailable",
      tone: "blocked",
      detail: errorText || "Pending trades did not load. Press Retry.",
      retry: true,
    };
  }
  if (phase === "timed_out" && (pending === null || pending === undefined)) {
    return {
      phase: "error",
      label: "Queue check timed out",
      tone: "blocked",
      detail: "The approval queue did not answer in time. Press Retry.",
      retry: true,
    };
  }
  if (phase !== "ready" || pending === null || pending === undefined) {
    return {
      phase: "loading",
      label: "Loading queue",
      tone: "neutral",
      detail: "Waiting for pending trades.",
      retry: false,
    };
  }
  const count = Number(pending) || 0;
  if (count <= 0) {
    return {
      phase: "empty",
      label: "Queue clear",
      tone: "healthy",
      detail: "Nothing staged.",
      retry: false,
    };
  }
  return {
    phase: "success",
    label: `${count} pending`,
    tone: "attention",
    detail: "Approve or reject on Today.",
    retry: false,
  };
}

export function scanSurface({
  phase = "checking",
  scanAt = "",
  rowCount = 0,
  error = "",
  running = false,
} = {}) {
  const err = String(error || "").trim();
  if (running && phase !== "timed_out" && phase !== "error" && !err) {
    return {
      phase: "loading",
      headline: "Scan running.",
      detail: "Results replace this row when the scan finishes.",
      retry: false,
      showProgress: true,
      tableMessage: "Scan running.",
    };
  }
  if (err || phase === "error") {
    return {
      phase: "error",
      headline: "Scan status failed.",
      detail: err || "The last scan could not be loaded. Press Retry.",
      retry: true,
      showProgress: false,
      tableMessage: err || "Scan status failed.",
    };
  }
  if (phase === "timed_out") {
    return {
      phase: "error",
      headline: "Scan status timed out.",
      detail: "Scan status did not answer in time. Press Retry.",
      retry: true,
      showProgress: false,
      tableMessage: "Scan status timed out.",
    };
  }
  if (phase !== "ready") {
    return {
      phase: "loading",
      headline: "Checking the last scan.",
      detail: "Waiting for scan status.",
      retry: false,
      showProgress: false,
      tableMessage: "Checking the last scan.",
    };
  }
  if (!scanAt) {
    return {
      phase: "empty",
      headline: "No scan yet.",
      detail: "Run a scan to load candidates.",
      retry: false,
      showProgress: false,
      tableMessage: "No scan yet. Run a scan to load candidates.",
    };
  }
  const rows = Number(rowCount) || 0;
  if (rows <= 0) {
    return {
      phase: "empty",
      headline: "Scan finished with no qualified names.",
      detail: "The last scan completed and kept nothing.",
      retry: false,
      showProgress: false,
      tableMessage: "Scan finished with no qualified names.",
    };
  }
  const noun = rows === 1 ? "name" : "names";
  return {
    phase: "success",
    headline: `${rows} qualified ${noun}.`,
    detail: "The last scan loaded.",
    retry: false,
    showProgress: false,
    tableMessage: "",
  };
}
