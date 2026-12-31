/**
 * Operator keyboard-first command palette and ticker-context navigation.
 * Read-only. No fetch, no watchlist mutation, no orders, no ticker substitution.
 * Company history still requires an explicit Load after palette or URL arming.
 */

export const OPERATOR_NAV_SCHEMA_ID = "cio_operator_navigation_v1";
export const OPERATOR_NAV_CUTOFF = "2026-12-29";
export const OPERATOR_NAV_TABS = Object.freeze([
  "brief",
  "drivers",
  "foundations",
  "sources",
  "terrain",
  "valuation",
  "watchlists",
  "screener",
  "relationships",
  "company-history",
  "risk",
]);
export const OPERATOR_NAV_ORIGINAL_TICKERS = Object.freeze(["AAPL", "NVDA", "CVX"]);
export const OPERATOR_NAV_CANDIDATE_TICKERS = Object.freeze([
  "MSFT",
  "CAT",
  "AMZN",
  "AVGO",
  "AMD",
  "META",
  "GOOGL",
  "WMT",
]);
export const OPERATOR_NAV_SEMICAP_TICKERS = Object.freeze(["AMAT", "LRCX", "KLAC", "ACMR", "AEHR"]);
export const OPERATOR_NAV_TICKERS = Object.freeze([
  ...OPERATOR_NAV_ORIGINAL_TICKERS,
  ...OPERATOR_NAV_CANDIDATE_TICKERS,
  ...OPERATOR_NAV_SEMICAP_TICKERS,
]);
export const OPERATOR_NAV_ALIAS_FORBIDDEN = Object.freeze(["GOOG", "ASML"]);
export const OPERATOR_NAV_ALLOWED_QUERY_KEYS = Object.freeze(["tab", "ticker", "as_of"]);
export const OPERATOR_NAV_SHORTCUTS = Object.freeze([
  { keys: "Ctrl+K / Meta+K", action: "Open command palette" },
  { keys: "?", action: "Open shortcut help" },
  { keys: "Ctrl+/", action: "Open shortcut help" },
  { keys: "Escape", action: "Close palette or help; otherwise return from Earnings Calendar or carried ticker context" },
  { keys: "ArrowUp / ArrowDown", action: "Move palette selection" },
  { keys: "Enter", action: "Run the selected palette command" },
  { keys: "Tab / Shift+Tab", action: "Move focus inside the open palette" },
]);

const TAB_LABELS = Object.freeze({
  brief: "Brief",
  drivers: "Drivers",
  foundations: "Foundations",
  sources: "Data Sources",
  terrain: "Market Terrain",
  valuation: "Valuation",
  watchlists: "Watchlists",
  screener: "Screener",
  relationships: "Relationships",
  "company-history": "Company History",
  risk: "Risk",
});

export function operatorNavTickerLane(ticker) {
  const symbol = String(ticker || "").trim().toUpperCase();
  if (OPERATOR_NAV_ORIGINAL_TICKERS.includes(symbol)) return "original";
  if (OPERATOR_NAV_CANDIDATE_TICKERS.includes(symbol)) return "candidate";
  if (OPERATOR_NAV_SEMICAP_TICKERS.includes(symbol)) return "semicap";
  if (OPERATOR_NAV_ALIAS_FORBIDDEN.includes(symbol)) return "alias_forbidden";
  return "unavailable";
}

export const OPERATOR_NAV_SOURCE_PROFILES = Object.freeze({
  AAPL: "reviewed_live",
  NVDA: "reviewed_live",
  CVX: "reviewed_live",
  MSFT: "candidate_reviewed_quarantine",
  CAT: "candidate_reviewed_quarantine",
  AMZN: "candidate_reviewed_quarantine",
  AVGO: "candidate_reviewed_quarantine",
  AMD: "candidate_reviewed_quarantine",
  META: "shard_reviewed_quarantine",
  GOOGL: "shard_reviewed_quarantine",
  WMT: "shard_reviewed_quarantine",
  AMAT: "semicap_candidate_quarantine",
  LRCX: "semicap_candidate_quarantine",
  KLAC: "semicap_candidate_quarantine",
  ACMR: "semicap_candidate_quarantine",
  AEHR: "semicap_candidate_quarantine",
});

export function operatorNavProvenance(ticker) {
  const symbol = String(ticker || "").trim().toUpperCase();
  const lane = operatorNavTickerLane(symbol);
  const profile = OPERATOR_NAV_SOURCE_PROFILES[symbol] || "";
  if (lane === "original" && profile) {
    return {
      ticker: symbol,
      lane,
      cutoff: OPERATOR_NAV_CUTOFF,
      path: `/api/research-desk/company-operating-history?ticker=${symbol}&as_of=${OPERATOR_NAV_CUTOFF}`,
      profile,
      load: "explicit",
    };
  }
  if ((lane === "candidate" || lane === "semicap") && profile) {
    return {
      ticker: symbol,
      lane,
      cutoff: OPERATOR_NAV_CUTOFF,
      path: `/api/research-desk/candidate-company-operating-history?ticker=${symbol}&as_of=${OPERATOR_NAV_CUTOFF}`,
      profile,
      load: "explicit",
    };
  }
  return {
    ticker: symbol,
    lane,
    cutoff: OPERATOR_NAV_CUTOFF,
    path: "",
    profile: "",
    load: "none",
  };
}

export function parseOperatorNavUrl(search) {
  const raw = String(search || "");
  const params = new URLSearchParams(raw.startsWith("?") ? raw.slice(1) : raw);
  const keys = [...params.keys()];
  const unique = new Set(keys);
  if (keys.length !== unique.size) {
    return { ok: false, reason: "duplicate_query_key", tab: "brief", ticker: "", asOf: "" };
  }
  for (const key of unique) {
    if (!OPERATOR_NAV_ALLOWED_QUERY_KEYS.includes(key)) {
      return { ok: false, reason: "unknown_query_key", tab: "brief", ticker: "", asOf: "" };
    }
  }
  const tabRaw = String(params.get("tab") || "").trim();
  const tickerRaw = String(params.get("ticker") || "").trim().toUpperCase();
  const asOfRaw = String(params.get("as_of") || "").trim();
  if (asOfRaw && asOfRaw !== OPERATOR_NAV_CUTOFF) {
    return { ok: false, reason: "fixed_cutoff_required", tab: "brief", ticker: "", asOf: asOfRaw };
  }
  if (tabRaw && !OPERATOR_NAV_TABS.includes(tabRaw)) {
    return { ok: false, reason: "unknown_tab", tab: "brief", ticker: "", asOf: asOfRaw };
  }
  if (tickerRaw) {
    const lane = operatorNavTickerLane(tickerRaw);
    if (lane === "alias_forbidden") {
      return { ok: false, reason: "alias_substitution_forbidden", tab: tabRaw || "company-history", ticker: tickerRaw, asOf: asOfRaw };
    }
    if (lane === "unavailable") {
      return { ok: false, reason: "ticker_not_reviewed", tab: tabRaw || "company-history", ticker: tickerRaw, asOf: asOfRaw };
    }
    if (tabRaw && tabRaw !== "company-history") {
      return { ok: false, reason: "ticker_requires_company_history", tab: tabRaw, ticker: tickerRaw, asOf: asOfRaw };
    }
  }
  const tab = tabRaw || (tickerRaw ? "company-history" : "brief");
  return {
    ok: true,
    reason: "",
    tab,
    ticker: tickerRaw,
    asOf: tickerRaw || tab === "company-history" ? OPERATOR_NAV_CUTOFF : asOfRaw,
    explicitLoad: Boolean(tickerRaw),
  };
}

export function serializeOperatorNavUrl({ tab = "brief", ticker = "", asOf = "" } = {}) {
  const params = new URLSearchParams();
  const nextTab = OPERATOR_NAV_TABS.includes(tab) ? tab : "brief";
  const symbol = String(ticker || "").trim().toUpperCase();
  if (nextTab !== "brief") params.set("tab", nextTab);
  if (
    nextTab === "company-history" &&
    symbol &&
    operatorNavTickerLane(symbol) !== "unavailable" &&
    operatorNavTickerLane(symbol) !== "alias_forbidden"
  ) {
    params.set("ticker", symbol);
    params.set("as_of", OPERATOR_NAV_CUTOFF);
  } else if (nextTab === "company-history" || asOf === OPERATOR_NAV_CUTOFF) {
    params.set("as_of", OPERATOR_NAV_CUTOFF);
  }
  const query = params.toString();
  return query ? `/?${query}` : "/";
}

export function operatorNavCommands() {
  const tabs = OPERATOR_NAV_TABS.map((tab) => ({
    id: `tab:${tab}`,
    kind: "tab",
    tab,
    ticker: "",
    label: `Open ${TAB_LABELS[tab]}`,
    keywords: `${tab} ${TAB_LABELS[tab]} tab section`,
    write: false,
  }));
  const tickers = OPERATOR_NAV_TICKERS.map((ticker) => {
    const lane = operatorNavTickerLane(ticker);
    return {
      id: `ticker:${ticker}`,
      kind: "ticker",
      tab: "company-history",
      ticker,
      label: `Arm ${ticker} Company History`,
      keywords: `${ticker} company history ${lane} filings load`,
      write: false,
    };
  });
  return Object.freeze([
    ...tabs,
    ...tickers,
    {
      id: "load",
      kind: "load",
      tab: "company-history",
      ticker: "",
      label: "Load armed Company History",
      keywords: "load fetch provenance explicit",
      write: false,
    },
    {
      id: "earnings-calendar",
      kind: "earnings",
      tab: "",
      ticker: "",
      label: "Open Earnings Calendar",
      keywords: "earnings calendar estimated dates receipt verified",
      write: false,
    },
    {
      id: "company-financing",
      kind: "financing",
      tab: "",
      ticker: "",
      label: "Open Company Financing",
      keywords: "financing capital structure cash debt net cash receipts",
      write: false,
    },
    {
      id: "help",
      kind: "help",
      tab: "",
      ticker: "",
      label: "Show keyboard shortcuts",
      keywords: "help shortcuts keys ?",
      write: false,
    },
    {
      id: "reset",
      kind: "reset",
      tab: "brief",
      ticker: "",
      label: "Reset navigation",
      keywords: "reset clear url home brief",
      write: false,
    },
  ]);
}

export function filterOperatorNavCommands(query, commands = operatorNavCommands()) {
  const needle = String(query || "").trim().toLowerCase();
  const seen = new Set();
  const out = [];
  for (const command of commands) {
    if (command.write) continue;
    if (seen.has(command.id)) continue;
    seen.add(command.id);
    if (!needle) {
      out.push(command);
      continue;
    }
    const hay = `${command.label} ${command.keywords} ${command.ticker} ${command.tab}`.toLowerCase();
    if (hay.includes(needle)) out.push(command);
  }
  return out;
}

function escapeHtml(value) {
  return String(value || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function operatorNavHelpHtml() {
  const rows = OPERATOR_NAV_SHORTCUTS.map(
    (row) => `<tr><th scope="row">${escapeHtml(row.keys)}</th><td>${escapeHtml(row.action)}</td></tr>`,
  ).join("");
  return `<div class="cio-operator-help" data-operator-help="true"><h2 id="cioOperatorHelpTitle">Keyboard shortcuts</h2><p>Read-only research navigation. No orders, notes, holdings, or broker session.</p><table><tbody>${rows}</tbody></table></div>`;
}

export function operatorNavPaletteHtml({ query = "", commands = [], activeIndex = 0, provenance = null } = {}) {
  const items = commands
    .map((command, index) => {
      const selected = index === activeIndex ? "true" : "false";
      return `<li role="option" id="cioOperatorOption${index}" data-operator-command="${escapeHtml(command.id)}" aria-selected="${selected}" class="${index === activeIndex ? "cio-operator-active" : ""}"><span>${escapeHtml(command.label)}</span><small>${escapeHtml(command.kind)}</small></li>`;
    })
    .join("");
  const prov = provenance
    ? `<p class="cio-operator-provenance" data-operator-provenance="${escapeHtml(provenance.ticker)}" data-operator-lane="${escapeHtml(provenance.lane)}" data-operator-profile="${escapeHtml(provenance.profile)}">Cutoff ${escapeHtml(provenance.cutoff)} · lane ${escapeHtml(provenance.lane)} · source_profile ${escapeHtml(provenance.profile)} · ${escapeHtml(provenance.load)} Load · ${escapeHtml(provenance.path || "no path")}</p>`
    : `<p class="cio-operator-provenance">Fixed cutoff ${OPERATOR_NAV_CUTOFF}. Palette arming does not fetch. Explicit Load is required.</p>`;
  const activeId = commands.length ? `cioOperatorOption${Math.max(0, Math.min(activeIndex, commands.length - 1))}` : "";
  return `<div class="cio-operator-palette-panel"><label for="cioOperatorPaletteQuery">Search commands and tickers</label><input id="cioOperatorPaletteQuery" type="search" role="combobox" autocomplete="off" spellcheck="false" value="${escapeHtml(query)}" aria-expanded="true" aria-controls="cioOperatorPaletteList" aria-autocomplete="list" aria-activedescendant="${escapeHtml(activeId)}" /><ul id="cioOperatorPaletteList" role="listbox" aria-label="Operator commands">${items || "<li class='muted'>No matching read-only command.</li>"}</ul>${prov}</div>`;
}

export function bindOperatorNavigation(hostApi) {
  const root = document.getElementById("cioOperatorNavHost");
  const palette = document.getElementById("cioOperatorPalette");
  const help = document.getElementById("cioOperatorHelp");
  if (!root || !palette || !help || root.dataset.operatorBound === "1") return null;
  root.dataset.operatorBound = "1";
  let query = "";
  let activeIndex = 0;
  let lastFocus = null;
  let openMode = "";

  function commands() {
    return filterOperatorNavCommands(query);
  }

  function provenance() {
    const ticker = hostApi.getArmedTicker?.() || "";
    return ticker ? operatorNavProvenance(ticker) : null;
  }

  function renderChrome() {
    const status = document.getElementById("cioOperatorStatus");
    if (!status) return;
    const rejection = hostApi.getUrlRejection?.() || "";
    if (rejection) {
      status.textContent = `URL rejected: ${rejection}. Reset to Brief. No ticker substituted.`;
      return;
    }
    const tab = hostApi.getActiveTab?.() || "brief";
    const ticker = hostApi.getArmedTicker?.() || "";
    const loaded = hostApi.getLoadedTicker?.() || "";
    const awaiting = hostApi.isAwaitingLoad?.() === true;
    const url = `${window.location.pathname}${window.location.search}` || "/";
    status.textContent = ticker
      ? `Tab ${tab} · ticker ${ticker} · ${awaiting ? "explicit Load required" : loaded === ticker ? "loaded" : "armed"} · ${url}`
      : `Tab ${tab} · no ticker · ${url}`;
  }

  function renderPalette() {
    const list = commands();
    if (activeIndex >= list.length) activeIndex = Math.max(0, list.length - 1);
    palette.innerHTML = operatorNavPaletteHtml({
      query,
      commands: list,
      activeIndex,
      provenance: provenance(),
    });
    const input = document.getElementById("cioOperatorPaletteQuery");
    input?.addEventListener("input", () => {
      query = input.value;
      activeIndex = 0;
      renderPalette();
      document.getElementById("cioOperatorPaletteQuery")?.focus();
      const next = document.getElementById("cioOperatorPaletteQuery");
      if (next) next.setSelectionRange(next.value.length, next.value.length);
    });
    palette.querySelectorAll("[data-operator-command]").forEach((item) => {
      item.addEventListener("click", () => {
        runCommand(item.getAttribute("data-operator-command") || "");
      });
    });
    palette.querySelector(".cio-operator-active")?.scrollIntoView?.({ block: "nearest" });
  }

  function rememberInvoker() {
    if (!openMode) lastFocus = document.activeElement;
  }

  function trapTab(event, container) {
    const focusable = [...container.querySelectorAll("input,button,[href],select,textarea,[tabindex]:not([tabindex='-1'])")].filter(
      (node) => !node.hasAttribute("disabled") && !node.closest("[hidden]"),
    );
    if (!focusable.length) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    } else if (!container.contains(document.activeElement)) {
      event.preventDefault();
      first.focus();
    }
  }

  function setDialog(mode) {
    openMode = mode;
    palette.hidden = mode !== "palette";
    help.hidden = mode !== "help";
    palette.setAttribute("aria-hidden", mode === "palette" ? "false" : "true");
    help.setAttribute("aria-hidden", mode === "help" ? "false" : "true");
    document.body.dataset.operatorOverlay = mode || "";
    if (mode === "palette") {
      renderPalette();
      document.getElementById("cioOperatorPaletteQuery")?.focus();
    } else if (mode === "help") {
      help.innerHTML = `${operatorNavHelpHtml()}<p><button type="button" id="cioOperatorHelpClose">Close shortcut help</button></p>`;
      document.getElementById("cioOperatorHelpClose")?.addEventListener("click", closeOverlay);
      document.getElementById("cioOperatorHelpClose")?.focus();
    } else if (lastFocus && typeof lastFocus.focus === "function" && document.contains(lastFocus) && !lastFocus.closest("[hidden]")) {
      lastFocus.focus();
    }
    renderChrome();
  }

  function openPalette() {
    rememberInvoker();
    query = "";
    activeIndex = 0;
    setDialog("palette");
  }

  function openHelp() {
    rememberInvoker();
    setDialog("help");
  }

  function closeOverlay() {
    setDialog("");
  }

  function runCommand(id) {
    const command = operatorNavCommands().find((row) => row.id === id);
    if (!command || command.write) return;
    if (command.kind === "help") {
      openHelp();
      return;
    }
    closeOverlay();
    if (command.kind === "reset") {
      hostApi.resetNavigation?.();
      renderChrome();
      return;
    }
    if (command.kind === "load") {
      hostApi.loadArmedCompanyHistory?.();
      renderChrome();
      return;
    }
    if (command.kind === "earnings") {
      hostApi.openEarningsCalendar?.();
      renderChrome();
      return;
    }
    if (command.kind === "financing") {
      hostApi.openCompanyFinancing?.();
      renderChrome();
      return;
    }
    if (command.kind === "tab") {
      hostApi.selectTab?.(command.tab);
      renderChrome();
      return;
    }
    if (command.kind === "ticker") {
      hostApi.armCompanyTicker?.(command.ticker);
      renderChrome();
    }
  }

  document.getElementById("cioOperatorPaletteOpen")?.addEventListener("click", openPalette);
  document.getElementById("cioOperatorHelpOpen")?.addEventListener("click", openHelp);
  document.getElementById("cioOperatorReset")?.addEventListener("click", () => {
    hostApi.resetNavigation?.();
    renderChrome();
  });

  document.addEventListener(
    "keydown",
    (event) => {
      const typing = event.target instanceof HTMLElement && ["INPUT", "TEXTAREA", "SELECT"].includes(event.target.tagName);
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        openPalette();
        return;
      }
      if (((event.ctrlKey || event.metaKey) && event.key === "/") || (event.key === "?" && !typing && !event.ctrlKey && !event.metaKey)) {
        event.preventDefault();
        openHelp();
        return;
      }
      if (!openMode) return;
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopImmediatePropagation();
        closeOverlay();
        return;
      }
      if (event.key === "Tab") {
        trapTab(event, openMode === "help" ? help : palette);
        return;
      }
      if (openMode !== "palette") return;
      const list = commands();
      if (event.key === "ArrowDown") {
        event.preventDefault();
        activeIndex = list.length ? (activeIndex + 1) % list.length : 0;
        renderPalette();
        document.getElementById("cioOperatorPaletteQuery")?.focus();
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        activeIndex = list.length ? (activeIndex - 1 + list.length) % list.length : 0;
        renderPalette();
        document.getElementById("cioOperatorPaletteQuery")?.focus();
      } else if (event.key === "Enter") {
        event.preventDefault();
        const command = list[activeIndex];
        if (command) runCommand(command.id);
      }
    },
    true,
  );

  window.addEventListener("popstate", () => {
    hostApi.applyUrl?.(window.location.search);
    renderChrome();
  });

  hostApi.applyUrl?.(window.location.search);
  renderChrome();
  return { openPalette, openHelp, closeOverlay, renderChrome };
}
