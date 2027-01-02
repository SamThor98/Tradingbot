/** Loads the read-only Catalyst Impact research panel. */

import { api } from "../modules/api.js";
import { catalystImpactHtml, catalystImpactView } from "../modules/catalystImpact.js";

function currentFilters() {
  const ticker = String(document.getElementById("catalystImpactTicker")?.value || "")
    .trim()
    .toUpperCase();
  const tier = String(document.getElementById("catalystImpactTier")?.value || "").trim();
  const materiality = String(document.getElementById("catalystImpactMateriality")?.value || "").trim();
  const onlyMeasured = Boolean(document.getElementById("catalystImpactMeasured")?.checked);
  return { ticker, tier, materiality, onlyMeasured };
}

function queryString() {
  const filters = currentFilters();
  const params = new URLSearchParams();
  if (filters.ticker) params.set("ticker", filters.ticker);
  if (filters.tier === "1" || filters.tier === "2") params.set("tier", filters.tier);
  if (filters.materiality) params.set("materiality", filters.materiality);
  if (filters.onlyMeasured) params.set("only_measured", "true");
  const raw = params.toString();
  return raw ? `?${raw}` : "";
}

export async function refreshCatalystImpact() {
  const host = document.getElementById("catalystImpactBody");
  const section = document.getElementById("catalystImpactSection");
  if (!host) return;
  host.innerHTML = "";
  if (section) section.setAttribute("data-async-state", "loading");
  const envelope = await api.get(`/api/catalyst-impact${queryString()}`, { timeoutMs: 30000 });
  const view = catalystImpactView(envelope);
  host.innerHTML = catalystImpactHtml(view);
  if (section) {
    section.setAttribute("data-async-state", view.state === "ready" ? "success" : view.state);
    section.hidden = view.state === "empty" && !view.pillar4Label;
  }
}

export function initCatalystImpactPanel() {
  const section = document.getElementById("catalystImpactSection");
  if (!section || section.dataset.wired === "1") return;
  section.dataset.wired = "1";
  document.getElementById("catalystImpactApplyBtn")?.addEventListener("click", () => {
    void refreshCatalystImpact();
  });
  ["catalystImpactTicker", "catalystImpactTier", "catalystImpactMateriality", "catalystImpactMeasured"].forEach((id) => {
    document.getElementById(id)?.addEventListener("change", () => {
      void refreshCatalystImpact();
    });
  });
  if (typeof window !== "undefined") {
    window.addEventListener("research_tab_change", (event) => {
      if (event.detail?.tab === "impact" || event.detail?.tab === "catalysts") void refreshCatalystImpact();
    });
  }
}
