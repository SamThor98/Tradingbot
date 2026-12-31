/** Loads the SEC research data panel from /api/data/*. */

import { api } from "../modules/api.js";
import { getResearchRailTicker } from "../modules/researchTickerFlow.js";
import { secDataHtml } from "../modules/secData.js";

export async function refreshSecData(ticker) {
  const host = document.getElementById("secDataBody");
  const status = document.getElementById("secDataStatus");
  if (!host) return;
  const symbol = String(ticker || document.getElementById("secDataTicker")?.value || getResearchRailTicker() || "")
    .trim()
    .toUpperCase();
  if (status) {
    status.setAttribute("data-state", "loading");
    const strong = status.querySelector("strong");
    if (strong) strong.textContent = symbol ? `Loading ${symbol} SEC streams.` : "Loading cluster buys.";
  }
  const clusterEnv = await api.get("/api/data/insiders/cluster-buys", { timeoutMs: 20000 });
  let profileEnv = { ok: true, data: { status: "no_data_yet", message: "Enter a ticker." } };
  let fundamentalsEnv = profileEnv;
  let insidersEnv = profileEnv;
  let institutionsEnv = profileEnv;
  if (symbol) {
    [profileEnv, fundamentalsEnv, insidersEnv, institutionsEnv] = await Promise.all([
      api.get(`/api/data/profile/${encodeURIComponent(symbol)}`, { timeoutMs: 30000 }),
      api.get(`/api/data/fundamentals/${encodeURIComponent(symbol)}`, { timeoutMs: 30000 }),
      api.get(`/api/data/insiders/${encodeURIComponent(symbol)}`, { timeoutMs: 30000 }),
      api.get(`/api/data/institutions/${encodeURIComponent(symbol)}`, { timeoutMs: 30000 }),
    ]);
  }
  const view = {
    profile: profileEnv?.ok ? profileEnv.data : { status: "no_data_yet", message: profileEnv?.error || "No data yet" },
    fundamentals: fundamentalsEnv?.ok
      ? fundamentalsEnv.data
      : { status: "no_data_yet", message: fundamentalsEnv?.error || "No data yet" },
    insiders: insidersEnv?.ok ? insidersEnv.data : { status: "no_data_yet", message: insidersEnv?.error || "No data yet" },
    institutions: institutionsEnv?.ok
      ? institutionsEnv.data
      : { status: "no_data_yet", message: institutionsEnv?.error || "No data yet" },
    clusters: clusterEnv?.ok ? clusterEnv.data : { status: "no_data_yet", message: clusterEnv?.error || "No data yet" },
  };
  host.innerHTML = secDataHtml(view);
  if (status) {
    const ready = [view.profile, view.fundamentals, view.insiders, view.institutions].some((row) => row?.status === "ok");
    status.setAttribute("data-state", ready || view.clusters?.status === "ok" ? "ready" : "empty");
    const strong = status.querySelector("strong");
    if (strong) strong.textContent = ready ? `${symbol} SEC streams loaded.` : "No data yet";
  }
}

export function initSecDataPanel() {
  const form = document.getElementById("secDataForm");
  if (!form || form.dataset.wired) return;
  form.dataset.wired = "1";
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    void refreshSecData();
  });
}
