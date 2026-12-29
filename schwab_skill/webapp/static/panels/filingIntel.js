/** Loads the Filings research panel. */

import { api } from "../modules/api.js";
import { escapeHtml, filingIntelHtml, filingIntelView, filingsBlockHtml } from "../modules/filingIntel.js";

export async function refreshFilingIntel() {
  const host = document.getElementById("filingIntelBody");
  const status = document.getElementById("filingIntelStatus");
  if (!host) return;
  const [statusEnv, screenEnv, eventsEnv] = await Promise.all([
    api.get("/api/filing-intel/status", { timeoutMs: 20000 }),
    api.get("/api/filing-intel/floor-screen?include_fail=true", { timeoutMs: 20000 }),
    api.get("/api/filing-intel/events?min_severity=1", { timeoutMs: 20000 }),
  ]);
  const view = filingIntelView(statusEnv, screenEnv, eventsEnv);
  host.innerHTML = filingIntelHtml(view);
  if (status) status.setAttribute("data-state", view.state);
  const form = document.getElementById("filingIntelAskForm");
  form?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const question = document.getElementById("filingIntelAskInput")?.value || "";
    const result = await api.post("/api/filing-intel/ask", { body: { question } });
    const box = document.getElementById("filingIntelAskResult");
    if (!box) return;
    if (!result?.ok) {
      box.textContent = result?.error || "Ask failed.";
      return;
    }
    const citations = (result.data?.citations || [])
      .map((cite) => `<li>[${escapeHtml(cite.accession)}] ${escapeHtml(cite.quote || "")}</li>`)
      .join("");
    box.innerHTML = `<p>${escapeHtml(result.data?.answer || "LLM unavailable. Showing stored passages.")}</p><ul>${citations}</ul>`;
  });
}

export async function refreshScanDetailFilings(ticker) {
  const host = document.getElementById("scanDetailFilingChanges");
  if (!host || !ticker) return;
  const envelope = await api.get(`/api/filing-intel/ticker/${encodeURIComponent(ticker)}`, { timeoutMs: 15000 });
  if (!envelope?.ok) {
    host.innerHTML = filingsBlockHtml(null);
    return;
  }
  host.innerHTML = filingsBlockHtml(envelope.data);
}
