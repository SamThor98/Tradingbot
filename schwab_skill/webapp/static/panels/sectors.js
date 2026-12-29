/**
 * Sector-strength panel — draws one card per sector ETF with its
 * SPY-relative bar. Pure DOM render driven by `/api/sectors`.
 *
 * Uses `setAsyncState` so the panel container always carries an explicit
 * loading/empty/error/success state — no silent "we look fine because we
 * have stale rows" rendering after a failed refetch.
 */

import { api } from "../modules/api.js";
import { htmlText, safeText, safeNum, formatDecimal } from "../modules/format.js";
import { applyProvenance } from "../modules/freshness.js";
import { logEvent } from "../modules/logger.js";
import { setResearchStatusStrip } from "../modules/researchStatus.js";
import {
  setAsyncState,
  ASYNC_LOADING,
  ASYNC_EMPTY,
  ASYNC_ERROR,
  ASYNC_SUCCESS,
  ASYNC_SIGNED_OUT,
} from "../modules/asyncState.js";

export async function refreshSectors() {
  const grid = document.getElementById("sectorGrid");
  if (!grid) return;
  const summaryMeta = document.getElementById("sectorSummaryMeta");
  if (summaryMeta) {
    summaryMeta.textContent = "";
    summaryMeta.classList.add("hidden");
  }
  setAsyncState(grid, ASYNC_LOADING, { message: "Loading sectors…" });
  setResearchStatusStrip(
    "sectorsStatusStrip",
    "loading",
    "Loading sector strength.",
    "Fetching 21-day relative performance vs SPY.",
  );
  const out = await api.get("/api/sectors");
  if (!out.ok) {
    const msg = out.user_message || out.error;
    logEvent({ kind: "system", severity: "warn", message: `Sector load failed: ${msg}` });
    if (out.status === 401) {
      setAsyncState(grid, ASYNC_SIGNED_OUT, {
        message: "Sign in to load sector strength data.",
      });
      setResearchStatusStrip(
        "sectorsStatusStrip",
        "error",
        "Sign in required.",
        "Sign in to load sector strength data.",
      );
      return;
    }
    const hintHtml = out.hint ? `<div class="muted small">${htmlText(out.hint)}</div>` : "";
    setAsyncState(grid, ASYNC_ERROR, {
      html: `<div class="async-state async-state--error" role="alert">
        <div>
          <div>Sectors unavailable: ${htmlText(msg)}</div>
          ${hintHtml}
        </div>
        <button class="btn small secondary" type="button" data-async-retry>Retry</button>
      </div>`,
      onRetry: () => void refreshSectors(),
    });
    setResearchStatusStrip(
      "sectorsStatusStrip",
      "error",
      "Sectors unavailable.",
      safeText(msg || "Request failed."),
    );
    return;
  }
  const rows = out.data?.rows || [];
  if (!rows.length) {
    setAsyncState(grid, ASYNC_EMPTY, { message: "No sector data returned." });
    setResearchStatusStrip(
      "sectorsStatusStrip",
      "empty",
      "No sector data returned.",
      "Check market-data token or retry later.",
    );
    return;
  }
  // Switch to success-with-content. We render markup first, then stamp the
  // attribute so CSS can outline the panel as "fresh data".
  grid.innerHTML = "";
  grid.setAttribute("data-async-state", ASYNC_SUCCESS);
  const maxAbsVs = Math.max(1, ...rows.map((r) => Math.abs(safeNum(r.vs_spy, 0))));
  const sortedRows = [...rows].sort((a, b) => safeNum(b.vs_spy, 0) - safeNum(a.vs_spy, 0));
  const spyMissing = out.data?.spy_available === false || out.data?.provenance?.kind === "missing";
  const winningCount = sortedRows.filter((row) => row.winning === true).length;
  const unknownCount = sortedRows.filter((row) => row.winning == null).length;
  if (summaryMeta) {
    summaryMeta.textContent = spyMissing
      ? `SPY return missing · ${sortedRows.length} sector returns · winning flags omitted`
      : `${winningCount} winning / ${sortedRows.length - winningCount - unknownCount} lagging`;
    summaryMeta.classList.remove("hidden");
  }
  let provenanceHost = document.getElementById("sectorProvenance");
  if (!provenanceHost && summaryMeta?.parentElement) {
    provenanceHost = document.createElement("div");
    provenanceHost.id = "sectorProvenance";
    provenanceHost.className = "provenance-host";
    summaryMeta.insertAdjacentElement("afterend", provenanceHost);
  }
  applyProvenance(provenanceHost, out.data?.provenance);
  setResearchStatusStrip(
    "sectorsStatusStrip",
    spyMissing ? "empty" : "success",
    spyMissing ? "SPY return missing." : `${winningCount} winning sector${winningCount === 1 ? "" : "s"}.`,
    spyMissing
      ? "Winning flags are omitted. Sector returns are still the last computed daily series."
      : `${sortedRows.length - winningCount} lagging vs SPY across ${sortedRows.length} tracked sectors.`,
  );
  sortedRows.forEach((row) => {
    const card = document.createElement("div");
    const winClass = row.winning === true ? "win" : row.winning === false ? "loss" : "";
    card.className = `sector-card ${winClass}`.trim();
    const vsRaw = row.vs_spy;
    const vsKnown = vsRaw !== null && vsRaw !== undefined && vsRaw !== "";
    const vs = vsKnown ? safeNum(vsRaw, 0) : 0;
    const barPct = vsKnown ? Math.round((Math.abs(vs) / maxAbsVs) * 100) : 0;
    const tone = row.winning === true ? "sector-winning" : row.winning === false ? "sector-lagging" : "";
    const vsText = vsKnown ? `vs SPY ${formatDecimal(vs, 2, "—")}%` : "vs SPY —";
    card.innerHTML = `
      <div class="${tone} sector-card-title"><strong>${htmlText(row.etf)}</strong> <span>${htmlText(row.name || "")}</span></div>
      <div class="${tone} sector-card-metric mono-nums">${formatDecimal(row.return_pct, 2, "—")}% ${vsText}</div>
      <div class="sector-bar-track" aria-hidden="true" title="Relative strength vs SPY (within this grid)">
        <div class="sector-bar-fill ${row.winning === true ? "sector-bar-fill--win" : "sector-bar-fill--loss"}" style="width:${barPct}%"></div>
      </div>
      <div class="${row.winning === true ? "pill good" : row.winning === false ? "pill bad" : "pill"}">${row.winning === true ? "Winning" : row.winning === false ? "Lagging" : "SPY missing"}</div>
    `;
    grid.appendChild(card);
  });
}
