/**
 * Loads the read-only retest panel for holdings and the latest scan.
 */

import { api } from "../modules/api.js";
import { retestStatusHtml, retestStatusView } from "../modules/retestStatus.js";
import { getManualPayload, getPortfolioSource } from "./portfolioManual.js";

let wired = false;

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
  host.innerHTML = `<p class="muted">Checking retest status.</p>`;
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get(requestPath(), { timeoutMs: 120000 });
  const view = retestStatusView(envelope);
  host.innerHTML = retestStatusHtml(view);
  if (section) section.setAttribute("data-state", view.state);
  host.querySelector("[data-retest-retry]")?.addEventListener("click", () => {
    void refreshRetestStatus();
  });
}
