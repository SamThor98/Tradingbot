/**
 * Ticker Hub screen controller: search, load, and independent section render.
 */

import { api } from "../modules/api.js";
import { installHelpPopovers } from "../modules/platformHelp.js";
import {
  attachTickerDeepLinks,
  buildTickerHubUrl,
  drawTickerHubChart,
  escapeHtml,
  normalizeTicker,
  renderTickerHub,
  renderTickerHubSection,
  renderTickerHubSkeleton,
  TICKER_HUB_SECTION_ORDER,
} from "../modules/tickerHub.js";

function symbolFromUrl() {
  try {
    return normalizeTicker(new URL(window.location.href).searchParams.get("symbol"));
  } catch {
    return "";
  }
}

// Section errors reach the page through emptyState(), which renders escapeHtml(message).
function setStatus(text) {
  const status = document.getElementById("tickerHubStatus");
  if (status) status.textContent = text;
}

export function createTickerHubController() {
  let wired = false;
  let searchTimer = null;
  let activeIndex = -1;
  let results = [];
  let activeListId = "tickerHubSearchList";
  let activeInputId = "tickerHubSearchInput";

  function host() {
    return document.getElementById("tickerHubBody");
  }

  function input() {
    return document.getElementById(activeInputId) || document.getElementById("tickerHubSearchInput");
  }

  function listbox() {
    return document.getElementById(activeListId) || document.getElementById("tickerHubSearchList");
  }

  function closeList() {
    const box = listbox();
    const field = input();
    if (box) {
      box.hidden = true;
      box.innerHTML = "";
    }
    if (field) {
      field.setAttribute("aria-expanded", "false");
      field.removeAttribute("aria-activedescendant");
    }
    activeIndex = -1;
  }

  function renderResults(rows) {
    const box = listbox();
    const field = input();
    results = rows;
    if (!box || !field) return;
    if (!rows.length) {
      closeList();
      return;
    }
    box.hidden = false;
    field.setAttribute("aria-expanded", "true");
    const prefix = activeListId || "tickerHubSearchList";
    box.innerHTML = rows
      .map((row, idx) => {
        const ticker = escapeHtml(row.ticker);
        const name = row.name ? ` · ${escapeHtml(row.name)}` : "";
        return `<li role="option" id="${escapeHtml(prefix)}Option${idx}" data-ticker="${ticker}" aria-selected="${idx === activeIndex ? "true" : "false"}">${ticker}${name}</li>`;
      })
      .join("");
    if (activeIndex >= 0) field.setAttribute("aria-activedescendant", `${prefix}Option${activeIndex}`);
    else field.removeAttribute("aria-activedescendant");
  }

  async function runSearch(query) {
    const envelope = await api.get(`/api/ticker-hub/search?q=${encodeURIComponent(query)}&limit=12`);
    const rows = envelope?.ok ? envelope.data?.results || [] : [];
    renderResults(rows);
  }

  async function loadSymbol(symbol, { updateUrl = true } = {}) {
    const ticker = normalizeTicker(symbol);
    const body = host();
    if (!body) return;
    if (!ticker) {
      body.innerHTML = renderTickerHub(null);
      setStatus("Enter a ticker to open its hub.");
      return;
    }
    setStatus(`Loading ${ticker}…`);
    body.setAttribute("aria-busy", "true");
    body.innerHTML = renderTickerHubSkeleton(ticker);
    const loaded = {};
    await Promise.all(
      TICKER_HUB_SECTION_ORDER.map(async (sectionId) => {
        const envelope = await api.get(
          `/api/ticker-hub/${encodeURIComponent(ticker)}/section/${encodeURIComponent(sectionId)}`,
          { timeoutMs: 30000 },
        );
        const section = envelope?.ok
          ? envelope.data
          : {
              id: sectionId,
              title: sectionId,
              why: "",
              status: "no_data",
              as_of: null,
              source: null,
              message: envelope?.error || "No data yet",
              data: null,
            };
        loaded[sectionId] = section;
        const card = body.querySelector(`[data-ticker-hub-section="${sectionId}"]`);
        if (card) card.outerHTML = renderTickerHubSection(section);
        if (sectionId === "price_action") {
          drawTickerHubChart({ sections: { price_action: section } });
        }
      }),
    );
    body.setAttribute("aria-busy", "false");
    const measured = TICKER_HUB_SECTION_ORDER.filter((id) => ["ok", "partial"].includes(loaded[id]?.status)).length;
    const summary = body.querySelector(".ticker-hub-hero .muted");
    if (summary) {
      summary.textContent = `Read-only research hub. ${measured} of ${TICKER_HUB_SECTION_ORDER.length} streams have stored data.`;
    }
    attachTickerDeepLinks(body);
    installHelpPopovers(body);
    setStatus(`${ticker} hub loaded.`);
    const field = input();
    if (field) field.value = ticker;
    if (updateUrl) {
      window.history.replaceState({}, "", buildTickerHubUrl(ticker));
    }
  }

  function openTicker(symbol) {
    const ticker = normalizeTicker(symbol);
    if (!ticker) return;
    closeList();
    window.location.assign(buildTickerHubUrl(ticker));
  }

  function initSearch(fieldId, listId) {
    const field = document.getElementById(fieldId);
    const box = document.getElementById(listId);
    if (!field || field.dataset.tickerHubWired === "1") return;
    field.dataset.tickerHubWired = "1";
    field.addEventListener("input", () => {
      activeInputId = fieldId;
      activeListId = listId;
      const query = field.value.trim();
      window.clearTimeout(searchTimer);
      if (query.length < 1) {
        closeList();
        return;
      }
      searchTimer = window.setTimeout(() => {
        void runSearch(query);
      }, 150);
    });
    field.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown") {
        event.preventDefault();
        activeIndex = Math.min(results.length - 1, activeIndex + 1);
        renderResults(results);
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        activeIndex = Math.max(0, activeIndex - 1);
        renderResults(results);
      } else if (event.key === "Enter") {
        event.preventDefault();
        const picked = results[activeIndex] || { ticker: field.value };
        openTicker(picked.ticker);
      } else if (event.key === "Escape") {
        closeList();
      }
    });
    box?.addEventListener("mousedown", (event) => {
      const option = event.target.closest("[data-ticker]");
      if (!option) return;
      event.preventDefault();
      openTicker(option.getAttribute("data-ticker"));
    });
  }

  function init() {
    if (wired) return;
    wired = true;
    initSearch("tickerHubSearchInput", "tickerHubSearchList");
    initSearch("navTickerSearchInput", "navTickerSearchList");
    initSearch("platformTickerInput", "navTickerSearchList");
    document.getElementById("tickerHubSearchForm")?.addEventListener("submit", (event) => {
      event.preventDefault();
      activeInputId = "tickerHubSearchInput";
      activeListId = "tickerHubSearchList";
      openTicker(document.getElementById("tickerHubSearchInput")?.value);
    });
    document.getElementById("navTickerSearchForm")?.addEventListener("submit", (event) => {
      event.preventDefault();
      activeInputId = "navTickerSearchInput";
      activeListId = "navTickerSearchList";
      openTicker(document.getElementById("navTickerSearchInput")?.value);
    });
    document.getElementById("platformTickerSearch")?.addEventListener("submit", (event) => {
      event.preventDefault();
      activeInputId = "platformTickerInput";
      activeListId = "navTickerSearchList";
      openTicker(document.getElementById("platformTickerInput")?.value);
    });
    attachTickerDeepLinks(document);
    window.addEventListener("ticker-hub-open", (event) => {
      const ticker = normalizeTicker(event?.detail?.ticker);
      if (ticker) void loadSymbol(ticker, { updateUrl: false });
    });
  }

  function prime() {
    const ticker = symbolFromUrl();
    if (ticker) void loadSymbol(ticker, { updateUrl: false });
    else {
      const body = host();
      if (body) body.innerHTML = renderTickerHub(null);
      setStatus("Enter a ticker to open its hub.");
    }
  }

  return { id: "ticker", init, prime, loadSymbol };
}
