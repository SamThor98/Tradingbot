import { safeText, safeNum, formatCount } from "./format.js";
import { state } from "./state.js";
import { isScanSignalStageable } from "./signalProvenance.js";
import { clearToQueue, stageHoldReasons } from "./stageEvidence.js";

function setLaneSummary(id, text, laneState = "neutral") {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = safeText(text);
  el.dataset.state = laneState;
}

/** One-line lane headlines under kanban lane headers (Operations workflow). */
export function updateKanbanLaneSummaries(options = {}) {
  const selectedTicker = safeText(options.selectedTicker ?? state.selectedScanTicker ?? "").toUpperCase();
  const diag = state.lastScanDiagnostics || {};
  const dq = safeText(diag.data_quality || "ok").toLowerCase();
  const scanCount = Array.isArray(state.latestSignals) ? state.latestSignals.length : 0;
  const screened =
    safeNum(diag.watchlist_size, 0) ||
    (Array.isArray(state.latestShortlistSignals) ? state.latestShortlistSignals.length : scanCount);
  const hasScan = Boolean(state.lastScanAt);
  const pendingCount = state.lastPendingCount;
  const pendingKnown = Number.isFinite(pendingCount);
  const scanBlocked = safeNum(diag.scan_blocked, 0) > 0;

  if (!hasScan) {
    setLaneSummary("scanLaneSummary", "", "empty");
  } else if (scanBlocked || ["failed", "stale", "conflict", "blocked"].includes(dq)) {
    setLaneSummary(
      "scanLaneSummary",
      "Blocked",
      "error",
    );
  } else {
    setLaneSummary(
      "scanLaneSummary",
      `${scanCount} / ${screened}`,
      ["degraded", "partial", "unknown", "warning", "warn"].includes(dq) ? "partial" : "success",
    );
  }

  if (!selectedTicker) {
    setLaneSummary("scanDetailLaneSummary", "", "empty");
  } else {
    const sig =
      (state.latestShortlistSignals || []).find(
        (row) => safeText(row?.ticker || row?.symbol || "").toUpperCase() === selectedTicker,
      ) ||
      (state.latestSignals || []).find(
        (row) => safeText(row?.ticker || row?.symbol || "").toUpperCase() === selectedTicker,
      ) ||
      {};
    const stageable = isScanSignalStageable(sig);
    const holds = stageHoldReasons(sig);
    const clear = clearToQueue(sig);
    const line = !stageable
      ? `${selectedTicker} filtered`
      : holds.length
        ? `${selectedTicker} · ${holds[0]}`
        : selectedTicker;
    setLaneSummary("scanDetailLaneSummary", line, clear ? "success" : "partial");
  }

  if (options.pendingState === "loading") {
    setLaneSummary("pendingLaneSummary", "", "loading");
  } else if (options.pendingState === "error") {
    setLaneSummary(
      "pendingLaneSummary",
      safeText(options.pendingError || "Unavailable"),
      "error",
    );
  } else if (!pendingKnown) {
    setLaneSummary("pendingLaneSummary", "", "loading");
  } else if (pendingCount === 0) {
    setLaneSummary("pendingLaneSummary", "0", "empty");
  } else {
    setLaneSummary(
      "pendingLaneSummary",
      formatCount(pendingCount),
      "partial",
    );
  }
}
