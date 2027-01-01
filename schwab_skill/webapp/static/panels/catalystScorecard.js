/**
 * Loads the read-only catalyst scorecard into #catalystScorecardBody.
 * The rendered table uses a focusable horizontal scroll region.
 */

import { api } from "../modules/api.js";
import {
  countUpcomingWithinDays,
  catalystCalendarView,
  journalCalendarPaneHtml,
} from "../modules/catalystCalendar.js";
import {
  journalActiveTableHtml,
  journalMetricsFromView,
  journalResolvedTableHtml,
  journalTerminalKpiHtml,
  scorecardHtml,
  scorecardView,
} from "../modules/catalystScorecard.js";

async function refreshJournalCalendarKpis() {
  const host = document.getElementById("journalTerminalCalendarPane");
  const kpiEl = document.getElementById("journalKpiUpcoming");
  if (!host) return null;
  host.innerHTML = `<p class="muted">Loading catalyst timeline…</p>`;
  const envelope = await api.get("/api/catalyst-calendar?days_ahead=14", { timeoutMs: 30000 });
  const view = catalystCalendarView(envelope);
  host.innerHTML = journalCalendarPaneHtml(view);
  const count = countUpcomingWithinDays(view.events, 14);
  if (kpiEl) kpiEl.textContent = String(count);
  return count;
}

function paintJournalTerminal(view) {
  const ws = document.getElementById("journalTerminalWorkspace");
  if (!ws) return;
  const entries = view.entries?.length ? view.entries : view.calls || [];
  const kpiHost = document.getElementById("journalTerminalKpiHost");
  if (kpiHost) {
    kpiHost.innerHTML = journalTerminalKpiHtml(journalMetricsFromView(view, { upcoming14d: "…" }));
  }
  const activeHost = document.getElementById("journalTerminalActivePane");
  const resolvedHost = document.getElementById("journalTerminalResolvedPane");
  if (activeHost) activeHost.innerHTML = journalActiveTableHtml(entries);
  if (resolvedHost) {
    const resolvedBody = journalResolvedTableHtml(entries);
    const title = resolvedHost.querySelector(".journal-pane-title");
    resolvedHost.innerHTML = title ? title.outerHTML : "";
    resolvedHost.insertAdjacentHTML("beforeend", resolvedBody);
  }
  void refreshJournalCalendarKpis().then((upcoming14d) => {
    const metrics = journalMetricsFromView(view, {
      upcoming14d: upcoming14d ?? "—",
    });
    if (kpiHost) kpiHost.innerHTML = journalTerminalKpiHtml(metrics);
  });
  if (view.state === "error") {
    const activeHost = document.getElementById("journalTerminalActivePane");
    if (activeHost && !activeHost.innerHTML.trim()) {
      activeHost.innerHTML = `<p class="muted">${view.detail || "Scorecard unavailable."}</p>`;
    }
  }
}

export async function refreshCatalystScorecard() {
  const host = document.getElementById("catalystScorecardBody");
  const section = document.getElementById("catalystScorecardSection");
  if (!host) return;
  host.innerHTML = `<p class="muted">Checking for a catalyst journal.</p>`;
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get("/api/catalyst-journal", { timeoutMs: 20000 });
  const view = scorecardView(envelope);
  host.innerHTML = scorecardHtml(view);
  paintJournalTerminal(view);
  if (section) section.setAttribute("data-state", view.state);
  host.querySelector("[data-scorecard-retry]")?.addEventListener("click", () => {
    void refreshCatalystScorecard();
  });
}