/**
 * Loads the read-only capital-flow universe scan into #capitalFlowScannerBody.
 */

import { api } from "../modules/api.js";
import { capitalFlowScannerHtml, capitalFlowScannerView } from "../modules/capitalFlowScanner.js";

const ui = { search: "", filter: "all", rows: [], masterRows: [] };

function visibleRows() {
  let list = [...ui.rows];
  const q = ui.search.trim().toLowerCase();
  if (q) list = list.filter((row) => String(row?.ticker || "").toLowerCase().includes(q));
  if (ui.filter === "flow") {
    list = list.filter((row) => {
      const ratio = Number(row?.up_down_vol_ratio_20d);
      const score = Number(row?.pillar1_score);
      return (Number.isFinite(ratio) && ratio >= 1.5) || (Number.isFinite(score) && score >= 4);
    });
  }
  return list;
}

function bindRows(host) {
  host.querySelectorAll("[data-ticker]").forEach((node) => {
    node.addEventListener("click", (e) => {
      if (e.target.closest("a,button")) return;
      host.querySelectorAll("[data-ticker]").forEach((el) => el.classList.toggle("selected", el === node));
    });
  });
}

function paint(host, section, envelope) {
  const view = capitalFlowScannerView(envelope);
  if (Array.isArray(view.rows) && view.rows.length) ui.masterRows = view.rows;
  ui.rows = ui.masterRows.length ? ui.masterRows : Array.isArray(view.rows) ? view.rows : [];
  const filtered = { ...view, rows: visibleRows() };
  host.innerHTML = capitalFlowScannerHtml(filtered);
  if (section) section.setAttribute("data-state", view.state);
  host.querySelector("[data-capital-flow-retry]")?.addEventListener("click", () => {
    void refreshCapitalFlowScanner();
  });
  bindRows(host);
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
  if (button && !button.dataset.wired) {
    button.dataset.wired = "1";
    button.addEventListener("click", () => {
      void runCapitalFlowScanner();
    });
  }
  if (!document.body.dataset.ideasFlowWired) {
    document.body.dataset.ideasFlowWired = "1";
    window.addEventListener("ideas-search", (event) => {
      ui.search = String(event.detail?.q || "");
      const host = document.getElementById("capitalFlowScannerBody");
      const section = document.getElementById("capitalFlowScannerSection");
      if (!host || !ui.masterRows.length) return;
      paint(host, section, { ok: true, data: { status: "ok", rows: ui.masterRows } });
    });
    window.addEventListener("ideas-filter", (event) => {
      ui.filter = event.detail?.filter || "all";
      const host = document.getElementById("capitalFlowScannerBody");
      const section = document.getElementById("capitalFlowScannerSection");
      if (!host || !ui.masterRows.length) return;
      paint(host, section, { ok: true, data: { status: "ok", rows: ui.masterRows } });
    });
  }
}
