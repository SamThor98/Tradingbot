/**
 * Signal Lab panel under Lab / Backtest. Research only. No orders.
 */

import { api } from "../modules/api.js";
import { escapeHtml } from "../modules/format.js";
import { DEFAULT_END, DEFAULT_START, registryHtml, signalLabHtml, signalLabView } from "../modules/signalLab.js";

const SESSION_KEY = "tradingbot.signalLab.session";

function sessionId() {
  try {
    const existing = sessionStorage.getItem(SESSION_KEY);
    if (existing) return existing;
    const created = `sl-${Date.now()}`;
    sessionStorage.setItem(SESSION_KEY, created);
    return created;
  } catch {
    return "signal-lab";
  }
}

function selectedSignals() {
  return Array.from(document.querySelectorAll("input[name='signalLabSignal']:checked")).map((el) => el.value);
}

export async function refreshSignalLabRegistry() {
  const host = document.getElementById("signalLabRegistry");
  if (!host) return;
  host.innerHTML = `<p class="muted">Loading signals…</p>`;
  const envelope = await api.get("/api/signal-lab/signals", { timeoutMs: 20000 });
  if (!envelope.ok) {
    host.innerHTML = `<p class="muted">No data yet. ${escapeHtml(envelope.error || "")}</p>`;
    return;
  }
  host.innerHTML = registryHtml(envelope.data?.signals || []);
}

export async function runSignalLab() {
  const body = document.getElementById("signalLabBody");
  const section = document.getElementById("signalLabSection");
  if (!body) return;
  const signalIds = selectedSignals();
  if (!signalIds.length) {
    body.innerHTML = signalLabHtml({
      state: "empty",
      headline: "Pick a signal.",
      detail: "Choose one signal, or AND two or more, then run the study.",
      retry: false,
    });
    return;
  }
  if (section) section.setAttribute("data-state", "loading");
  body.innerHTML = `<p class="muted">Running the event study from the local bar cache…</p>`;
  const universe = document.getElementById("signalLabUniverse")?.value || "cached";
  const start = document.getElementById("signalLabStart")?.value || DEFAULT_START;
  const end = document.getElementById("signalLabEnd")?.value || DEFAULT_END;
  const envelope = await api.post(
    "/api/signal-lab/run",
    { signal_ids: signalIds, universe, start, end, session_id: sessionId() },
    { timeoutMs: 90000 },
  );
  const view = signalLabView(envelope);
  body.innerHTML = signalLabHtml(view);
  if (section) section.setAttribute("data-state", view.state);
  const kpiHost = document.getElementById("signalLabKpiStrip");
  if (kpiHost) {
    const strip = body.querySelector(".signal-lab-kpis");
    kpiHost.innerHTML = strip ? strip.outerHTML : "";
  }
  body.querySelector("[data-signal-lab-retry]")?.addEventListener("click", () => {
    void runSignalLab();
  });
  body.querySelectorAll("[data-signal-lab-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const filter = btn.getAttribute("data-signal-lab-filter") || "all";
      body.querySelectorAll("[data-signal-lab-filter]").forEach((el) => {
        const active = el === btn;
        el.classList.toggle("active", active);
        el.setAttribute("aria-pressed", active ? "true" : "false");
      });
      body.querySelectorAll("[data-horizon]").forEach((row) => {
        row.hidden = filter !== "all" && row.getAttribute("data-horizon") !== filter;
      });
    });
  });
}

export function bindSignalLab() {
  const runBtn = document.getElementById("signalLabRunBtn");
  runBtn?.addEventListener("click", () => {
    void runSignalLab();
  });
  const start = document.getElementById("signalLabStart");
  const end = document.getElementById("signalLabEnd");
  if (start && !start.value) start.value = DEFAULT_START;
  if (end && !end.value) end.value = DEFAULT_END;
}
