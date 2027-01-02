/**
 * Loads the Stage 2 v4 forward paper scorecard.
 */

import { api } from "../modules/api.js";
import { scorecardHtml, scorecardView } from "../modules/stage2ForwardScorecard.js";

export async function refreshStage2ForwardScorecard() {
  const host = document.getElementById("stage2ForwardScorecardBody");
  const section = document.getElementById("stage2ForwardScorecardSection");
  if (!host) return;
  host.innerHTML = `<p class="muted">Loading.</p>`;
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get("/api/stage2-forward-scorecard", { timeoutMs: 20000 });
  const view = scorecardView(envelope);
  host.innerHTML = scorecardHtml(view);
  if (section) {
    section.setAttribute("data-state", view.state);
    section.hidden = view.state === "empty" && view.data?.status === "unavailable" && !view.detail;
  }
  host.querySelector("[data-stage2-forward-retry]")?.addEventListener("click", () => {
    void refreshStage2ForwardScorecard();
  });
}
