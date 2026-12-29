/**
 * Loads the read-only 10-week holdings monitor.
 * Symbols follow the portfolio source already on screen: Schwab, or the manual book.
 */

import { api } from "../modules/api.js";
import { weeklyHoldingsHtml, weeklyHoldingsView } from "../modules/weeklyHoldings.js";
import { getManualPayload, getPortfolioSource } from "./portfolioManual.js";

let wired = false;

function requestPath() {
  if (getPortfolioSource() !== "manual") return "/api/weekly-holdings";
  const payload = getManualPayload();
  const symbols = (payload?.positions || []).map((row) => String(row?.ticker || "").trim()).filter(Boolean);
  return `/api/weekly-holdings?symbols=${encodeURIComponent(symbols.join(","))}`;
}

export async function refreshWeeklyHoldings() {
  const host = document.getElementById("weeklyHoldingsBody");
  const section = document.getElementById("weeklyHoldingsSection");
  if (!host) return;
  if (!wired) {
    wired = true;
    window.addEventListener("portfolio_source_change", () => {
      void refreshWeeklyHoldings();
    });
  }
  host.innerHTML = `<p class="muted">Checking weekly closes against the 10-week SMA.</p>`;
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get(requestPath(), { timeoutMs: 120000 });
  const view = weeklyHoldingsView(envelope);
  host.innerHTML = weeklyHoldingsHtml(view);
  if (section) section.setAttribute("data-state", view.state);
  window.dispatchEvent(new CustomEvent("weekly_holdings_ready", { detail: { holdings: view.holdings || [] } }));
  host.querySelector("[data-weekly-holdings-retry]")?.addEventListener("click", () => {
    void refreshWeeklyHoldings();
  });
}
