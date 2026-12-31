/**
 * Loads the read-only capital-flow universe scan into #capitalFlowScannerBody.
 */

import { api } from "../modules/api.js";
import { capitalFlowScannerHtml, capitalFlowScannerView } from "../modules/capitalFlowScanner.js";

function paint(host, section, envelope) {
  const view = capitalFlowScannerView(envelope);
  host.innerHTML = capitalFlowScannerHtml(view);
  if (section) section.setAttribute("data-state", view.state);
  host.querySelector("[data-capital-flow-retry]")?.addEventListener("click", () => {
    void refreshCapitalFlowScanner();
  });
}

export async function refreshCapitalFlowScanner() {
  const host = document.getElementById("capitalFlowScannerBody");
  const section = document.getElementById("capitalFlowScannerSection");
  if (!host) return;
  host.innerHTML = `<p class="muted">Checking for a capital-flow scan.</p>`;
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get("/api/capital-flow-scanner?limit=50", { timeoutMs: 20000 });
  paint(host, section, envelope);
}

export async function runCapitalFlowScanner() {
  const host = document.getElementById("capitalFlowScannerBody");
  const section = document.getElementById("capitalFlowScannerSection");
  const button = document.getElementById("capitalFlowScanRunBtn");
  if (!host) return;
  if (button) button.disabled = true;
  host.innerHTML = `<p class="muted">Running a read-only scan of the local daily-bar cache.</p>`;
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.post("/api/capital-flow-scanner/run", { workers: 1, limit: 50 }, { timeoutMs: 120000 });
  paint(host, section, envelope);
  if (button) button.disabled = false;
}

export function bindCapitalFlowScanner() {
  const button = document.getElementById("capitalFlowScanRunBtn");
  if (!button || button.dataset.wired) return;
  button.dataset.wired = "1";
  button.addEventListener("click", () => {
    void runCapitalFlowScanner();
  });
}
