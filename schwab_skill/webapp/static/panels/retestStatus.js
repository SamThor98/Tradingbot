/**
 * Loads the read-only retest panel for holdings and the latest scan.
 */

import { api } from "../modules/api.js";
import { retestStatusHtml, retestStatusView } from "../modules/retestStatus.js";
import { getManualPayload, getPortfolioSource } from "./portfolioManual.js";

let wired = false;
let retestPolls = 0;
const RETEST_POLL_MAX = 8;

function requestPath() {
  if (getPortfolioSource() !== "manual") return "/api/retest-status";
  const payload = getManualPayload();
  const symbols = (payload?.positions || []).map((row) => String(row?.ticker || "").trim()).filter(Boolean);
  return `/api/retest-status?symbols=${encodeURIComponent(symbols.join(","))}`;
}

export async function refreshRetestStatus() {
  const host = document.getElementById("retestStatusBody");
  const section = document.getElementById("retestStatusSection");
  if (!host) return;
  if (!wired) {
    wired = true;
    window.addEventListener("portfolio_source_change", () => {
      void refreshRetestStatus();
    });
  }
  if (!host.dataset.readyShell) {
    host.innerHTML = `<p class="muted">Loading.</p>`;
  }
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get(requestPath(), { timeoutMs: 15000 });
  const freshness = envelope?.data?.freshness;
  const view = retestStatusView(envelope);
  host.innerHTML = retestStatusHtml(view);
  host.dataset.readyShell = "1";
  if (section) {
    section.setAttribute("data-state", view.state);
    section.hidden = view.state === "empty";
  }
  host.querySelector("[data-retest-retry]")?.addEventListener("click", () => {
    void refreshRetestStatus();
  });
  if (freshness === "pending" || freshness === "stale" || freshness === "cached") {
    if (retestPolls < RETEST_POLL_MAX) {
      retestPolls += 1;
      window.setTimeout(() => {
        void refreshRetestStatus();
      }, freshness === "pending" ? 1500 : 4000);
    }
  } else {
    retestPolls = 0;
  }
}
