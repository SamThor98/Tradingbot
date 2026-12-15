/**
 * Loads the read-only theme and sector Stage 2 panel.
 */

import { api } from "../modules/api.js";
import { themeStage2Html, themeStage2View } from "../modules/themeStage2.js";

export async function refreshThemeStage2() {
  const host = document.getElementById("themeStage2Body");
  const section = document.getElementById("themeStage2Section");
  if (!host) return;
  host.innerHTML = `<p class="muted">Checking theme and sector Stage 2.</p>`;
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get("/api/theme-stage2", { timeoutMs: 120000 });
  const view = themeStage2View(envelope);
  host.innerHTML = themeStage2Html(view);
  if (section) section.setAttribute("data-state", view.state);
  host.querySelector("[data-theme-stage2-retry]")?.addEventListener("click", () => {
    void refreshThemeStage2();
  });
}
