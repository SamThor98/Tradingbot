/**
 * Loads read-only stock personality stats for one ticker.
 */

import { api } from "../modules/api.js";
import {
  BENCH_TICKERS,
  benchButtonsHtml,
  stockPersonalityHtml,
  stockPersonalityView,
} from "../modules/stockPersonality.js";

const TICKER_RE = /^[A-Za-z][A-Za-z0-9.-]{0,9}$/;
let wired = false;
let currentTicker = "PLAB";

function tickerInput() {
  return document.getElementById("stockPersonalityTicker");
}

function readTicker() {
  const raw = String(tickerInput()?.value || currentTicker || "").trim();
  return raw.toUpperCase();
}

export async function refreshStockPersonality(ticker) {
  const host = document.getElementById("stockPersonalityBody");
  const section = document.getElementById("stockPersonalitySection");
  if (!host) return;
  wireStockPersonality();
  const symbol = String(ticker || readTicker() || "").trim().toUpperCase();
  currentTicker = symbol;
  if (tickerInput() && symbol) tickerInput().value = symbol;
  if (!TICKER_RE.test(symbol)) {
    const view = stockPersonalityView({ ok: false, error: "invalid_ticker" });
    host.innerHTML = stockPersonalityHtml(view);
    if (section) section.setAttribute("data-state", "error");
    return;
  }
  host.replaceChildren();
  const loading = document.createElement("p");
  loading.className = "muted";
  loading.textContent = `Reading local daily bars for ${symbol}.`;
  host.appendChild(loading);
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get(`/api/stock-personality/${encodeURIComponent(symbol)}`);
  const view = stockPersonalityView(envelope);
  host.innerHTML = stockPersonalityHtml(view);
  if (section) section.setAttribute("data-state", view.state);
  host.querySelector("[data-stock-personality-retry]")?.addEventListener("click", () => {
    void refreshStockPersonality(symbol);
  });
}

export function wireStockPersonality() {
  if (wired) return;
  const section = document.getElementById("stockPersonalitySection");
  if (!section) return;
  wired = true;
  const bench = document.getElementById("stockPersonalityBench");
  if (bench && !bench.dataset.ready) {
    bench.innerHTML = benchButtonsHtml(BENCH_TICKERS);
    bench.dataset.ready = "1";
  }
  section.querySelector("#stockPersonalityForm")?.addEventListener("submit", (event) => {
    event.preventDefault();
    void refreshStockPersonality();
  });
  section.addEventListener("click", (event) => {
    const button = event.target.closest("[data-stock-personality-bench]");
    if (!button) return;
    const symbol = button.getAttribute("data-stock-personality-bench");
    if (tickerInput() && symbol) tickerInput().value = symbol;
    void refreshStockPersonality(symbol);
  });
  window.addEventListener("research_tab_change", (event) => {
    if (event?.detail?.tab === "company") void refreshStockPersonality();
  });
}
