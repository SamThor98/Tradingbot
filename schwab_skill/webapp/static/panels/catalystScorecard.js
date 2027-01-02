/**
 * Loads the catalyst scorecard into #catalystScorecardBody.
 * The rendered table uses a focusable horizontal scroll region.
 */

import { api } from "../modules/api.js";
import { scorecardHtml, scorecardView } from "../modules/catalystScorecard.js";

export async function refreshCatalystScorecard() {
  const host = document.getElementById("catalystScorecardBody");
  const section = document.getElementById("catalystScorecardSection");
  if (!host) return;
  host.innerHTML = `<p class="muted">Loading.</p>`;
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get("/api/catalyst-journal", { timeoutMs: 20000 });
  const view = scorecardView(envelope);
  host.innerHTML = scorecardHtml(view);
  if (section) {
    section.setAttribute("data-state", view.state);
    section.hidden = view.state === "empty";
  }
  host.querySelector("[data-scorecard-retry]")?.addEventListener("click", () => {
    void refreshCatalystScorecard();
  });
}
