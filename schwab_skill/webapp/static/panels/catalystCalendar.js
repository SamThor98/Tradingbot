/** Loads the read-only Catalysts research panel. */

import { api } from "../modules/api.js";
import { catalystCalendarHtml, catalystCalendarView } from "../modules/catalystCalendar.js";

function currentFilters() {
  const ticker = String(document.getElementById("catalystCalendarTicker")?.value || "")
    .trim()
    .toUpperCase();
  const tier = String(document.getElementById("catalystCalendarTier")?.value || "").trim();
  const days = String(document.getElementById("catalystCalendarDays")?.value || "90").trim();
  const universe = String(document.getElementById("catalystCalendarUniverse")?.value || "").trim();
  return { ticker, tier, days, universe };
}

function queryString({ refresh = false } = {}) {
  const filters = currentFilters();
  const params = new URLSearchParams();
  if (filters.ticker) params.set("ticker", filters.ticker);
  if (filters.tier === "1" || filters.tier === "2") params.set("tier", filters.tier);
  if (filters.days) params.set("days_ahead", filters.days);
  if (filters.universe) params.set("universe", filters.universe);
  if (refresh) params.set("refresh", "true");
  const raw = params.toString();
  return raw ? `?${raw}` : "";
}

export async function refreshCatalystCalendar({ refresh = false } = {}) {
  const host = document.getElementById("catalystCalendarBody");
  const section = document.getElementById("catalystCalendarSection");
  if (!host) return;
  host.innerHTML = `<p class="muted">Loading Tier 1 and Tier 2 catalysts.</p>`;
  if (section) section.setAttribute("data-async-state", "loading");
  const envelope = await api.get(`/api/catalyst-calendar${queryString({ refresh })}`, { timeoutMs: 30000 });
  const view = catalystCalendarView(envelope);
  host.innerHTML = catalystCalendarHtml(view);
  if (section) section.setAttribute("data-async-state", view.state === "ready" ? "success" : view.state);
}

export function initCatalystCalendarPanel() {
  const section = document.getElementById("catalystCalendarSection");
  if (!section || section.dataset.wired === "1") return;
  section.dataset.wired = "1";
  document.getElementById("catalystCalendarRefreshBtn")?.addEventListener("click", () => {
    void refreshCatalystCalendar({ refresh: true });
  });
  document.getElementById("catalystCalendarApplyBtn")?.addEventListener("click", () => {
    void refreshCatalystCalendar({ refresh: false });
  });
  ["catalystCalendarTicker", "catalystCalendarTier", "catalystCalendarDays", "catalystCalendarUniverse"].forEach((id) => {
    document.getElementById(id)?.addEventListener("change", () => {
      void refreshCatalystCalendar({ refresh: false });
    });
  });
  if (typeof window !== "undefined") {
    window.addEventListener("research_tab_change", (event) => {
      if (event.detail?.tab === "catalysts") void refreshCatalystCalendar({ refresh: false });
    });
    window.addEventListener("journal-terminal-calendar-tab", () => {
      const pane = document.getElementById("journalTerminalCalendarPane");
      if (pane && !pane.querySelector(".term-timeline-rail")) {
        void refreshCatalystCalendar({ refresh: false });
      }
    });
  }
}
