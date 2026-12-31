/**
 * Loads the read-only four-pillar candidate screen into #fourPillarScreenerBody.
 */

import { api } from "../modules/api.js";
import { fourPillarScreenerHtml, fourPillarScreenerView } from "../modules/fourPillarScreener.js";

function currentFilters() {
  const minPillars = document.getElementById("fourPillarMinPillars")?.value;
  const tier = document.getElementById("fourPillarTier")?.value;
  const benchOnly = document.getElementById("fourPillarBenchOnly")?.checked;
  const hideInstant = document.getElementById("fourPillarHideInstant")?.checked;
  const params = new URLSearchParams();
  if (minPillars !== undefined && minPillars !== "") params.set("min_pillars", String(minPillars));
  if (tier) params.set("tier", String(tier));
  if (benchOnly) params.set("bench_only", "true");
  if (hideInstant) params.set("hide_instant_pass", "true");
  const query = params.toString();
  return query ? `?${query}` : "";
}

function paint(host, section, envelope) {
  const view = fourPillarScreenerView(envelope);
  host.innerHTML = fourPillarScreenerHtml(view);
  const legend = document.getElementById("fourPillarP4Legend");
  if (legend && view.pillar4Label) legend.textContent = `Pillar 4: ${view.pillar4Label}`;
  if (section) {
    section.setAttribute("data-state", view.state);
    if (view.pillar4Label) section.setAttribute("data-pillar4-label", view.pillar4Label);
  }
  host.querySelector("[data-four-pillar-retry]")?.addEventListener("click", () => {
    void refreshFourPillarScreener();
  });
}

export async function refreshFourPillarScreener() {
  const host = document.getElementById("fourPillarScreenerBody");
  const section = document.getElementById("fourPillarScreenerSection");
  if (!host) return;
  host.innerHTML = `<p class="muted">Checking for a four-pillar screen.</p>`;
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get(`/api/four-pillar-screener${currentFilters()}`, { timeoutMs: 20000 });
  paint(host, section, envelope);
}

export async function runFourPillarScreener() {
  const host = document.getElementById("fourPillarScreenerBody");
  const section = document.getElementById("fourPillarScreenerSection");
  const button = document.getElementById("fourPillarScreenRunBtn");
  if (!host) return;
  if (button) button.disabled = true;
  host.innerHTML = `<p class="muted">Running a read-only four-pillar screen of local evidence.</p>`;
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.post("/api/four-pillar-screener/run", {}, { timeoutMs: 120000 });
  if (envelope && envelope.ok !== false) {
    await refreshFourPillarScreener();
  } else {
    paint(host, section, envelope);
  }
  if (button) button.disabled = false;
}

export function bindFourPillarScreener() {
  const button = document.getElementById("fourPillarScreenRunBtn");
  if (button && !button.dataset.wired) {
    button.dataset.wired = "1";
    button.addEventListener("click", () => {
      void runFourPillarScreener();
    });
  }
  ["fourPillarMinPillars", "fourPillarTier", "fourPillarBenchOnly", "fourPillarHideInstant"].forEach((id) => {
    const el = document.getElementById(id);
    if (!el || el.dataset.wired) return;
    el.dataset.wired = "1";
    el.addEventListener("change", () => {
      void refreshFourPillarScreener();
    });
  });
}
