/**
 * Loads the Ready-Bench desk into #readyBenchBody.
 */

import { api } from "../modules/api.js";
import { readyBenchHtml, readyBenchView } from "../modules/readyBench.js";

export async function refreshReadyBench() {
  const host = document.getElementById("readyBenchBody");
  const section = document.getElementById("readyBenchSection");
  if (!host) return;
  host.innerHTML = `<p class="muted">Loading.</p>`;
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get("/api/ready-bench", { timeoutMs: 20000 });
  const view = readyBenchView(envelope);
  host.innerHTML = readyBenchHtml(view);
  if (section) {
    section.setAttribute("data-state", view.state);
    const rows = Array.isArray(view.data?.rows) ? view.data.rows : [];
    const candidates = Array.isArray(view.data?.four_pillar_candidates) ? view.data.four_pillar_candidates : [];
    section.hidden = view.state === "empty" && !rows.length && !candidates.length;
  }
  host.querySelector("[data-ready-bench-retry]")?.addEventListener("click", () => {
    void refreshReadyBench();
  });
}
