/**
 * Loads the read-only four-pillar candidate screen into #fourPillarScreenerBody.
 */

import { api } from "../modules/api.js";
import {
  fourPillarPreviewHtml,
  fourPillarScreenerHtml,
  fourPillarScreenerView,
  mergeBenchOntoRows,
} from "../modules/fourPillarScreener.js";

const ui = {
  filter: "all",
  search: "",
  sortKey: "rank",
  selected: "",
  rows: [],
  pillar4Label: "P4",
  benchRows: [],
};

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

function zoneId(row) {
  const z = row?.zone_status;
  if (z && typeof z === "object") return String(z.id || "");
  return String(z || "");
}

function catalystDays(row) {
  const block = row?.days_to_trim;
  if (block && typeof block === "object") {
    const n = Number(block.calendar_days);
    return Number.isFinite(n) ? n : null;
  }
  return null;
}

function visibleRows() {
  let list = [...ui.rows];
  const q = ui.search.trim().toLowerCase();
  if (q) {
    list = list.filter((row) => {
      const hay = `${row?.ticker || ""} ${row?.sector || ""} ${row?.catalyst_tier_label || ""}`.toLowerCase();
      return hay.includes(q);
    });
  }
  if (ui.filter === "pass4") list = list.filter((row) => Number(row?.pillars_passed) === 4);
  else if (ui.filter === "flow") {
    list = list.filter((row) => {
      const vol = Number(row?.up_down_volume_ratio);
      return Number.isFinite(vol) && vol >= 1.5;
    });
  } else if (ui.filter === "tier1") list = list.filter((row) => Number(row?.catalyst_tier) === 1);
  else if (ui.filter === "buy") list = list.filter((row) => zoneId(row) === "in_starter_zone");
  else if (ui.filter === "catalyst") {
    list = list.filter((row) => {
      const days = catalystDays(row);
      return days !== null && days <= 45;
    });
  }
  const key = ui.sortKey;
  list.sort((a, b) => {
    if (key === "ticker") return String(a?.ticker || "").localeCompare(String(b?.ticker || ""));
    if (key === "flow") return (Number(b?.flow_score) || 0) - (Number(a?.flow_score) || 0);
    if (key === "pillars") return (Number(b?.pillars_passed) || 0) - (Number(a?.pillars_passed) || 0);
    return (Number(a?.rank) || 9999) - (Number(b?.rank) || 9999);
  });
  return list;
}

function paintPreview(row) {
  const tickerEl = document.getElementById("ideasPrevTicker");
  const body = document.getElementById("ideasPreviewBody");
  const openBtn = document.getElementById("ideasPreviewOpenBtn");
  if (tickerEl) tickerEl.textContent = row?.ticker ? String(row.ticker).toUpperCase() : "—";
  if (body) body.innerHTML = fourPillarPreviewHtml(row, ui.pillar4Label);
  if (openBtn) {
    const ticker = String(row?.ticker || "").trim().toUpperCase();
    openBtn.disabled = !ticker;
    openBtn.onclick = () => {
      if (!ticker) return;
      window.location.assign(`/?screen=ticker&symbol=${encodeURIComponent(ticker)}#tickerHubSection`);
    };
  }
}

function bindRows(host) {
  const nodes = host.querySelectorAll("[data-ticker]");
  const select = (ticker) => {
    ui.selected = ticker;
    host.querySelectorAll("[data-ticker]").forEach((el) => {
      el.classList.toggle("selected", el.getAttribute("data-ticker") === ticker);
    });
    const row = ui.rows.find((r) => String(r?.ticker || "").toUpperCase() === ticker) || null;
    paintPreview(row);
  };
  nodes.forEach((node) => {
    node.addEventListener("mouseenter", () => select(String(node.getAttribute("data-ticker") || "").toUpperCase()));
    node.addEventListener("click", (e) => {
      if (e.target.closest("a,button")) return;
      select(String(node.getAttribute("data-ticker") || "").toUpperCase());
    });
  });
  const first = visibleRows()[0];
  const selected = ui.rows.find((r) => String(r?.ticker || "").toUpperCase() === ui.selected) || first || null;
  if (selected) select(String(selected.ticker || "").toUpperCase());
  else paintPreview(null);
}

function paint(host, section, envelope) {
  const view = fourPillarScreenerView(envelope);
  ui.pillar4Label = view.pillar4Label || "P4";
  ui.rows = mergeBenchOntoRows(view.rows || [], ui.benchRows);
  const filteredView = { ...view, rows: visibleRows() };
  host.innerHTML = fourPillarScreenerHtml(filteredView);
  const legend = document.getElementById("fourPillarP4Legend");
  if (legend && view.pillar4Label) legend.textContent = `Pillar 4: ${view.pillar4Label}`;
  if (section) {
    section.setAttribute("data-state", view.state);
    if (view.pillar4Label) section.setAttribute("data-pillar4-label", view.pillar4Label);
  }
  host.querySelector("[data-four-pillar-retry]")?.addEventListener("click", () => {
    void refreshFourPillarScreener();
  });
  bindRows(host);
}

async function loadBench() {
  const envelope = await api.get("/api/ready-bench", { timeoutMs: 20000 });
  ui.benchRows = envelope?.ok && Array.isArray(envelope.data?.rows) ? envelope.data.rows : [];
}

export async function refreshFourPillarScreener() {
  const host = document.getElementById("fourPillarScreenerBody");
  const section = document.getElementById("fourPillarScreenerSection");
  if (!host) return;
  host.innerHTML = `<p class="muted">Checking for a four-pillar screen.</p>`;
  if (section) section.setAttribute("data-state", "loading");
  await loadBench();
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

function rerenderFromCache() {
  const host = document.getElementById("fourPillarScreenerBody");
  const section = document.getElementById("fourPillarScreenerSection");
  if (!host || !ui.rows.length) return;
  const view = {
    state: section?.getAttribute("data-state") || "success",
    headline: `${visibleRows().length} ranked names`,
    detail: "Filtered locally from the latest four-pillar snapshot.",
    retry: false,
    rows: ui.rows,
    discordEnabled: false,
    pillar4Label: ui.pillar4Label,
  };
  paint(host, section, { ok: true, data: { status: "ok", rows: ui.rows, pillar_4_label: ui.pillar4Label } });
  void view;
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
  if (!document.body.dataset.ideasFourPillarWired) {
    document.body.dataset.ideasFourPillarWired = "1";
    window.addEventListener("ideas-filter", (event) => {
      ui.filter = event.detail?.filter || "all";
      const min = document.getElementById("fourPillarMinPillars");
      const tier = document.getElementById("fourPillarTier");
      if (ui.filter === "pass4" && min) min.value = "4";
      else if (min && ui.filter === "all") min.value = "";
      if (ui.filter === "tier1" && tier) tier.value = "1";
      else if (tier && ui.filter !== "tier1" && ui.filter === "all") tier.value = "";
      if (ui.filter === "pass4" || ui.filter === "tier1" || ui.filter === "all") {
        void refreshFourPillarScreener();
      } else {
        rerenderFromCache();
      }
    });
    window.addEventListener("ideas-search", (event) => {
      ui.search = String(event.detail?.q || "");
      rerenderFromCache();
    });
    window.addEventListener("ideas-sort", (event) => {
      ui.sortKey = String(event.detail?.key || "rank");
      rerenderFromCache();
    });
    window.addEventListener("ideas-row-select", (event) => {
      const ticker = String(event.detail?.ticker || "").toUpperCase();
      if (!ticker) return;
      ui.selected = ticker;
      const host = document.getElementById("fourPillarScreenerBody");
      host?.querySelectorAll("[data-ticker]").forEach((el) => {
        el.classList.toggle("selected", el.getAttribute("data-ticker") === ticker);
      });
      const row = ui.rows.find((r) => String(r?.ticker || "").toUpperCase() === ticker) || null;
      paintPreview(row);
    });
  }
}
