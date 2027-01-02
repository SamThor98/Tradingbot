/**
 * Loads the read-only Ready Bench health panel into #benchHealthBody.
 */

import { api } from "../modules/api.js";
import { benchHealthHtml, benchHealthView } from "../modules/benchHealth.js";

function currentFilters() {
  const flippedOnly = document.getElementById("benchHealthFlippedOnly")?.checked;
  const params = new URLSearchParams();
  if (flippedOnly) params.set("flipped_only", "true");
  const query = params.toString();
  return query ? `?${query}` : "";
}

function paint(host, section, envelope) {
  const view = benchHealthView(envelope);
  host.innerHTML = benchHealthHtml(view);
  if (section) {
    section.setAttribute("data-state", view.state);
    section.hidden = view.state === "empty";
  }
  host.querySelector("[data-bench-health-retry]")?.addEventListener("click", () => {
    void refreshBenchHealth();
  });
}

export async function refreshBenchHealth() {
  const host = document.getElementById("benchHealthBody");
  const section = document.getElementById("benchHealthSection");
  if (!host) return;
  host.innerHTML = "";
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get(`/api/bench-health${currentFilters()}`, { timeoutMs: 30000 });
  paint(host, section, envelope);
}

export function bindBenchHealth() {
  const button = document.getElementById("benchHealthRefreshBtn");
  if (button && !button.dataset.wired) {
    button.dataset.wired = "1";
    button.addEventListener("click", () => {
      void refreshBenchHealth();
    });
  }
  const flipped = document.getElementById("benchHealthFlippedOnly");
  if (flipped && !flipped.dataset.wired) {
    flipped.dataset.wired = "1";
    flipped.addEventListener("change", () => {
      void refreshBenchHealth();
    });
  }
}
