/**
 * Loads Research desk panels from /api/research-desk/*.
 */

import { api } from "../modules/api.js";
import { getLightweightChartsProps } from "../modules/chartThemeAdapters.js";
import {
  briefHtml,
  companyHtml,
  earningsHtml,
  edgeHtml,
  financingHtml,
  followingHtml,
  guideHtml,
  deskLoadingHtml,
  libraryHtml,
  mapHtml,
  notesHtml,
  screenerHtml,
  sectorsDeskEtf,
  sectorsHtml,
  shouldMountCompanyChart,
} from "../modules/researchDesk.js";
import { applyResearchTab } from "../modules/researchTabs.js";

let _companyChart = null;
let _companyChartGen = 0;
let _pendingSectorsEtf = "";

function isCurrentCompanyChartGen(gen) {
  return shouldMountCompanyChart(gen, _companyChartGen);
}

function dropCompanyChart() {
  if (!_companyChart) return;
  try {
    _companyChart.remove();
  } catch {
    /* ignore */
  }
  _companyChart = null;
}

function host(id) {
  return document.getElementById(id);
}

function setState(sectionId, state) {
  const section = document.getElementById(sectionId);
  if (section) section.setAttribute("data-async-state", state);
}

async function loadInto(sectionId, bodyId, path, render) {
  const body = host(bodyId);
  if (!body) return null;
  const hadContent = Boolean(body.dataset.loaded);
  setState(sectionId, hadContent ? "success" : "loading");
  if (!hadContent) body.innerHTML = deskLoadingHtml();
  else body.insertAdjacentHTML("afterbegin", `<p class="muted research-desk-refresh">Refreshing measured rows…</p>`);
  const started = Date.now();
  const tick = window.setInterval(() => {
    const elapsed = Math.round((Date.now() - started) / 1000);
    const label = body.querySelector("[data-research-desk-loading], .research-desk-refresh");
    if (!label) return;
    label.textContent =
      elapsed >= 8
        ? `Still loading measured rows (${elapsed}s). A cold sector cache can take several seconds.`
        : `Loading measured rows (${elapsed}s)…`;
  }, 1000);
  const out = await api.get(path, { timeoutMs: 60000 });
  window.clearInterval(tick);
  body.querySelector(".research-desk-refresh")?.remove();
  if (!out.ok) {
    setState(sectionId, "error");
    body.innerHTML = `<p class="muted">${out.user_message || out.error || "Request failed."}</p>
      <button type="button" class="btn small secondary" data-research-desk-retry="${sectionId}">Retry</button>`;
    body.querySelector("[data-research-desk-retry]")?.addEventListener("click", () => {
      void refreshResearchDeskTab();
    });
    return null;
  }
  const data = out.data || {};
  const empty =
    (Array.isArray(data.rows) && data.rows.length === 0 && !data.headline) ||
    (Array.isArray(data.screens) && data.screens.every((screen) => !screen.available));
  setState(sectionId, empty ? "empty" : "success");
  body.dataset.loaded = "1";
  body.innerHTML = render(data);
  bindTickerButtons(body);
  return data;
}

function bindTickerButtons(root) {
  root.querySelectorAll("[data-research-ticker]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const ticker = btn.getAttribute("data-research-ticker") || "";
      const input = document.getElementById("researchCompanyTicker");
      const search = document.getElementById("researchDeskSearchInput");
      if (input) input.value = ticker;
      if (search) search.value = ticker;
      applyResearchTab("company");
    });
  });
  root.querySelectorAll("[data-research-sector]").forEach((btn) => {
    btn.addEventListener("click", () => {
      _pendingSectorsEtf = btn.getAttribute("data-research-sector") || "";
      applyResearchTab("sectors");
    });
  });
}

async function renderCompanyChart(ticker) {
  const gen = ++_companyChartGen;
  const requested = String(ticker || "").trim().toUpperCase();
  dropCompanyChart();
  let container = document.getElementById("researchCompanyChart");
  if (!container) return;
  container.innerHTML = "";
  if (typeof LightweightCharts === "undefined") {
    container.innerHTML = `<p class="muted">Chart library is not loaded.</p>`;
    return;
  }
  const out = await api.get(`/api/chart/${encodeURIComponent(requested)}`);
  if (!isCurrentCompanyChartGen(gen)) return;
  container = document.getElementById("researchCompanyChart");
  if (!container) return;
  dropCompanyChart();
  container.innerHTML = "";
  if (!out.ok || !out.data?.candles?.length) {
    container.innerHTML = `<p class="muted">No chart data available for ${requested}.</p>`;
    return;
  }
  const chartTheme = getLightweightChartsProps();
  const chart = LightweightCharts.createChart(container, {
    width: container.clientWidth || 640,
    height: 260,
    layout: chartTheme.layout,
    grid: chartTheme.grid,
    crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
    rightPriceScale: chartTheme.rightPriceScale,
    timeScale: { ...chartTheme.timeScale, timeVisible: false },
  });
  const candleSeries = chart.addCandlestickSeries(chartTheme.candlestick);
  candleSeries.setData(out.data.candles);
  chart.timeScale().fitContent();
  _companyChart = chart;
}

export async function refreshBriefDesk() {
  await loadInto("researchBriefSection", "researchBriefBody", "/api/research-desk/brief", briefHtml);
}

export async function refreshSectorsDesk(etf = "") {
  const selected = sectorsDeskEtf(etf, _pendingSectorsEtf);
  _pendingSectorsEtf = "";
  const path = selected ? `/api/research-desk/sectors?etf=${encodeURIComponent(selected)}` : "/api/research-desk/sectors";
  await loadInto("researchSectorsSection", "researchSectorsBody", path, sectorsHtml);
}

export async function refreshMapDesk() {
  await loadInto("researchMapSection", "researchMapBody", "/api/research-desk/map", mapHtml);
}

export async function refreshScreenerDesk() {
  await loadInto("researchScreenerSection", "researchScreenerBody", "/api/research-desk/screener", screenerHtml);
}

function urlTicker() {
  try {
    return String(new URL(window.location.href).searchParams.get("ticker") || "")
      .trim()
      .toUpperCase();
  } catch {
    return "";
  }
}

export async function refreshCompanyDesk(ticker) {
  const fromUrl = urlTicker();
  const symbol = String(
    ticker || document.getElementById("researchCompanyTicker")?.value || fromUrl || "",
  )
    .trim()
    .toUpperCase();
  if (symbol) {
    const input = document.getElementById("researchCompanyTicker");
    const search = document.getElementById("researchDeskSearchInput");
    if (input && !input.value) input.value = symbol;
    if (search && !search.value) search.value = symbol;
  }
  if (!symbol) {
    const body = host("researchCompanyBody");
    if (body) body.innerHTML = companyHtml({});
    return;
  }
  const data = await loadInto(
    "researchCompanySection",
    "researchCompanyBody",
    `/api/research-desk/company/${encodeURIComponent(symbol)}`,
    companyHtml,
  );
  if (data?.ticker) await renderCompanyChart(data.ticker);
}

export async function refreshEarningsDesk() {
  await loadInto("researchEarningsSection", "researchEarningsBody", "/api/research-desk/earnings", earningsHtml);
}

export async function refreshFinancingDesk() {
  await loadInto("researchFinancingSection", "researchFinancingBody", "/api/research-desk/financing", financingHtml);
}

export async function refreshNotesDesk() {
  await loadInto("researchNotesSection", "researchNotesBody", "/api/research-desk/notes", notesHtml);
}

export async function refreshLibraryDesk() {
  const query = document.getElementById("researchLibraryQuery")?.value || "";
  const path = query ? `/api/research-desk/library?q=${encodeURIComponent(query)}` : "/api/research-desk/library";
  await loadInto("researchLibrarySection", "researchLibraryBody", path, libraryHtml);
}

export async function refreshFollowingDesk() {
  await loadInto("researchFollowingSection", "researchFollowingBody", "/api/research-desk/following", followingHtml);
}

export async function refreshGuideDesk() {
  await loadInto("researchGuideSection", "researchGuideBody", "/api/research-desk/guide", guideHtml);
}

export async function refreshEdgeDesk() {
  await loadInto("researchEdgeSection", "researchEdgeBody", "/api/research-desk/edge", edgeHtml);
}

export async function refreshResearchDeskTab(tab) {
  const key = tab || document.querySelector("[data-research-tab-btn].active")?.getAttribute("data-research-tab-btn");
  if (key === "brief") return refreshBriefDesk();
  if (key === "map") return refreshMapDesk();
  if (key === "sectors") return refreshSectorsDesk();
  if (key === "screener") return refreshScreenerDesk();
  if (key === "company" || key === "check") return refreshCompanyDesk();
  if (key === "earnings") return refreshEarningsDesk();
  if (key === "financing") return refreshFinancingDesk();
  if (key === "notes") return refreshNotesDesk();
  if (key === "library") return refreshLibraryDesk();
  if (key === "following") return refreshFollowingDesk();
  if (key === "guide") return refreshGuideDesk();
  if (key === "edge") return refreshEdgeDesk();
  return undefined;
}

export async function refreshResearchDeskStreams() {
  const tab = document.querySelector("[data-research-tab-btn].active")?.getAttribute("data-research-tab-btn");
  if (tab === "brief" || tab === "sectors" || tab === "screener" || tab === "following" || tab === "map") {
    await refreshResearchDeskTab(tab);
  }
}

export function bindResearchDesk() {
  const root = document.getElementById("researchTabNav");
  if (!root || root.dataset.deskWired) return;
  root.dataset.deskWired = "1";
  document.getElementById("researchDeskSearch")?.addEventListener("submit", (event) => {
    event.preventDefault();
    const ticker = String(document.getElementById("researchDeskSearchInput")?.value || "")
      .trim()
      .toUpperCase();
    const input = document.getElementById("researchCompanyTicker");
    const search = document.getElementById("researchDeskSearchInput");
    if (search) search.value = ticker;
    if (input) input.value = ticker;
    applyResearchTab("company");
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey) return;
    const target = event.target;
    if (target instanceof HTMLElement && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable)) {
      return;
    }
    if (!document.body.classList.contains("ui-screen-research")) return;
    event.preventDefault();
    document.getElementById("researchDeskSearchInput")?.focus();
  });
  document.getElementById("researchCompanyForm")?.addEventListener("submit", (event) => {
    event.preventDefault();
    void refreshCompanyDesk();
  });
  document.getElementById("researchNoteForm")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const body = {
      column: document.getElementById("researchNoteColumn")?.value || "inside",
      body: document.getElementById("researchNoteBody")?.value || "",
      ticker: document.getElementById("researchNoteTicker")?.value || "",
    };
    const out = await api.post("/api/research-desk/notes", body);
    if (!out.ok) {
      const status = document.getElementById("researchNoteStatus");
      if (status) status.textContent = out.error || "Note was not saved.";
      return;
    }
    const field = document.getElementById("researchNoteBody");
    if (field) field.value = "";
    await refreshNotesDesk();
  });
  document.getElementById("researchLibraryForm")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const file = document.getElementById("researchLibraryFile")?.files?.[0];
    if (!file) return;
    const bytes = await file.arrayBuffer();
    const out = await api.request(
      `/api/research-desk/library?filename=${encodeURIComponent(file.name)}`,
      {
        method: "POST",
        body: bytes,
        headers: { "Content-Type": "application/octet-stream" },
        timeoutMs: 60000,
      },
    );
    const status = document.getElementById("researchLibraryStatus");
    if (!out.ok) {
      if (status) status.textContent = out.error || "Upload failed.";
      return;
    }
    if (status) status.textContent = `Stored ${out.data?.name || file.name}.`;
    await refreshLibraryDesk();
  });
  document.getElementById("researchLibraryQuery")?.addEventListener("change", () => {
    void refreshLibraryDesk();
  });
  void refreshResearchDeskTab();
  void refreshBriefDesk();
}
