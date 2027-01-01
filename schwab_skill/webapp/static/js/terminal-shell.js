/**
 * Terminal Pro shell: journal keyboard nav, command palette, price flash.
 * Respects prefers-reduced-motion.
 */

const REDUCED_MOTION =
  typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;

export function flashPrice(el, direction = "up") {
  if (!el || REDUCED_MOTION) return;
  const cls = direction === "down" ? "term-price-flash-down" : "term-price-flash-up";
  el.classList.remove("term-price-flash-up", "term-price-flash-down");
  void el.offsetWidth;
  el.classList.add(cls);
  el.addEventListener(
    "animationend",
    () => {
      el.classList.remove(cls);
    },
    { once: true },
  );
}

function journalWorkspace() {
  return document.getElementById("journalTerminalWorkspace");
}

function activeTable() {
  return document.querySelector("#journalTerminalActivePane .term-table tbody");
}

function selectedRowIndex(rows, selected) {
  return [...rows].findIndex((row) => row.classList.contains("term-row-selected"));
}

function selectRow(rows, index) {
  rows.forEach((row) => row.classList.remove("term-row-selected"));
  const row = rows[index];
  if (!row) return null;
  row.classList.add("term-row-selected");
  row.scrollIntoView({ block: "nearest", behavior: REDUCED_MOTION ? "auto" : "smooth" });
  return row;
}

function navigateRows(delta) {
  const tbody = activeTable();
  if (!tbody) return;
  const rows = tbody.querySelectorAll("tr[data-journal-row]");
  if (!rows.length) return;
  let idx = selectedRowIndex(rows, null);
  if (idx < 0) idx = delta > 0 ? -1 : 0;
  else idx += delta;
  if (idx < 0) idx = 0;
  if (idx >= rows.length) idx = rows.length - 1;
  selectRow(rows, idx);
}

function expandSelectedRow() {
  const tbody = activeTable();
  if (!tbody) return;
  const row = tbody.querySelector("tr.term-row-selected");
  if (!row) return;
  const detail = row.querySelector("[data-journal-detail]");
  if (detail) {
    const open = detail.hidden;
    detail.hidden = !open;
    row.setAttribute("aria-expanded", open ? "true" : "false");
  } else {
    const ticker = row.getAttribute("data-ticker") || "";
    if (ticker) {
      window.location.hash = "catalystScorecardSection";
      window.dispatchEvent(new CustomEvent("journal-terminal-focus-ticker", { detail: { ticker } }));
    }
  }
}

export function setJournalView(view) {
  const root = journalWorkspace();
  if (!root) return;
  const key = view === "resolved" || view === "calendar" ? view : "active";
  root.dataset.journalView = key;
  root.querySelectorAll("[data-journal-tab]").forEach((btn) => {
    const active = btn.getAttribute("data-journal-tab") === key;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", active ? "true" : "false");
  });
  root.querySelectorAll("[data-journal-pane]").forEach((pane) => {
    const show = pane.getAttribute("data-journal-pane") === key;
    pane.hidden = !show;
  });
  if (document.body?.dataset?.navGroup === "journal") {
    const settled = document.getElementById("settledLessonsSection");
    const retest = document.getElementById("retestStatusSection");
    if (settled) settled.hidden = key !== "resolved";
    if (retest) retest.hidden = key !== "resolved";
  }
  if (key === "calendar") {
    window.dispatchEvent(new CustomEvent("journal-terminal-calendar-tab"));
  }
}

function openEntryDrawer() {
  const drawer = document.getElementById("journalEntryDrawer");
  if (drawer) {
    drawer.open = true;
  }
  const ticker = document.getElementById("catalystJournalTicker");
  if (ticker) {
    ticker.focus();
    ticker.scrollIntoView({ behavior: REDUCED_MOTION ? "auto" : "smooth", block: "center" });
  } else {
    document.getElementById("catalystJournalEntrySection")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

function closeDrawers() {
  document.getElementById("journalEntryDrawer")?.removeAttribute("open");
  closeTermPalette();
  const sheet = document.getElementById("platformNavMore");
  if (sheet && !sheet.hidden) {
    sheet.hidden = true;
  }
}

const PALETTE_ITEMS = [
  { id: "new-entry", label: "New journal entry", sub: "Focus log-call form", run: () => openEntryDrawer() },
  { id: "scorecard", label: "Catalyst scorecard", sub: "Active & resolved calls", run: () => document.getElementById("catalystScorecardSection")?.scrollIntoView({ behavior: "smooth" }) },
  { id: "calendar", label: "Catalyst calendar", sub: "14-day timeline", run: () => setJournalView("calendar") },
  { id: "lessons", label: "Settled lessons", sub: "Keep / Sharpen / Revert", run: () => document.getElementById("settledLessonsSection")?.scrollIntoView({ behavior: "smooth" }) },
  { id: "retest", label: "Retest status", sub: "Bounce vs failed retest", run: () => document.getElementById("retestStatusSection")?.scrollIntoView({ behavior: "smooth" }) },
  { id: "log-call", label: "Log catalyst call (research)", sub: "?section=log-call", run: () => document.getElementById("catalystJournalEntrySection")?.scrollIntoView({ behavior: "smooth" }) },
];

function paletteActionsFromDom() {
  const tickers = new Set();
  document.querySelectorAll("#journalTerminalActivePane [data-ticker], #journalTerminalResolvedPane [data-ticker]").forEach((el) => {
    const t = String(el.getAttribute("data-ticker") || "").trim().toUpperCase();
    if (t) tickers.add(t);
  });
  return [
    ...PALETTE_ITEMS,
    ...[...tickers].slice(0, 24).map((ticker) => ({
      id: `ticker-${ticker}`,
      label: ticker,
      sub: "Journal row · scroll scorecard",
      run: () => {
        window.dispatchEvent(new CustomEvent("journal-terminal-focus-ticker", { detail: { ticker } }));
        document.getElementById("catalystScorecardSection")?.scrollIntoView({ behavior: "smooth" });
      },
    })),
  ];
}

function renderPaletteList(filter = "") {
  const list = document.getElementById("termPaletteList");
  if (!list) return;
  const q = filter.trim().toLowerCase();
  const actions = paletteActionsFromDom().filter(
    (item) => !q || item.label.toLowerCase().includes(q) || item.sub.toLowerCase().includes(q),
  );
  list.innerHTML = actions
    .map(
      (item, i) =>
        `<button type="button" class="term-pal-item${i === 0 ? " active" : ""}" data-pal-id="${item.id}">
          <span>${item.label}</span>
          <span class="term-pal-sub">${item.sub}</span>
        </button>`,
    )
    .join("");
  list.querySelectorAll(".term-pal-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.getAttribute("data-pal-id");
      const action = paletteActionsFromDom().find((row) => row.id === id);
      action?.run?.();
      closeTermPalette();
    });
  });
}

export function openTermPalette() {
  const backdrop = document.getElementById("termPaletteBackdrop");
  const input = document.getElementById("termPaletteInput");
  if (!backdrop) return;
  backdrop.classList.add("open");
  backdrop.setAttribute("aria-hidden", "false");
  renderPaletteList("");
  if (input) {
    input.value = "";
    input.focus();
  }
}

export function closeTermPalette() {
  const backdrop = document.getElementById("termPaletteBackdrop");
  if (!backdrop) return;
  backdrop.classList.remove("open");
  backdrop.setAttribute("aria-hidden", "true");
}

function onGlobalKeydown(event) {
  const tag = (event.target?.tagName || "").toLowerCase();
  const typing = tag === "input" || tag === "textarea" || tag === "select" || event.target?.isContentEditable;
  const journalActive = document.body?.dataset?.navGroup === "journal" || journalWorkspace();

  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    openTermPalette();
    return;
  }

  if (event.key === "/" && !typing && journalActive) {
    event.preventDefault();
    openTermPalette();
    return;
  }

  if (event.key === "Escape") {
    closeDrawers();
    return;
  }

  if (!journalActive || typing) return;

  if (event.key === "n") {
    event.preventDefault();
    openEntryDrawer();
    return;
  }

  if (event.key === "j") {
    event.preventDefault();
    navigateRows(1);
    return;
  }

  if (event.key === "k") {
    event.preventDefault();
    navigateRows(-1);
    return;
  }

  if (event.key === "Enter") {
    const row = activeTable()?.querySelector("tr.term-row-selected");
    if (row) {
      event.preventDefault();
      expandSelectedRow();
    }
    return;
  }

  if (event.key === "1") {
    event.preventDefault();
    setJournalView("active");
    return;
  }
  if (event.key === "2") {
    event.preventDefault();
    setJournalView("resolved");
    return;
  }
  if (event.key === "3") {
    event.preventDefault();
    setJournalView("calendar");
    return;
  }
}

function wirePaletteUi() {
  const backdrop = document.getElementById("termPaletteBackdrop");
  const input = document.getElementById("termPaletteInput");
  backdrop?.addEventListener("click", (event) => {
    if (event.target === backdrop) closeTermPalette();
  });
  input?.addEventListener("input", () => renderPaletteList(input.value));
  input?.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      closeTermPalette();
    }
  });
  document.getElementById("journalPaletteTrigger")?.addEventListener("click", () => openTermPalette());
}

function wireJournalTabs() {
  journalWorkspace()?.querySelectorAll("[data-journal-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      setJournalView(btn.getAttribute("data-journal-tab") || "active");
    });
  });
  document.getElementById("journalEntryDrawerToggle")?.addEventListener("click", () => {
    const drawer = document.getElementById("journalEntryDrawer");
    if (drawer) drawer.open = !drawer.open;
  });
}

function syncJournalPanelsForNavGroup() {
  if (document.body?.dataset?.navGroup !== "journal") {
    document.getElementById("settledLessonsSection")?.removeAttribute("hidden");
    document.getElementById("retestStatusSection")?.removeAttribute("hidden");
    return;
  }
  setJournalView(journalWorkspace()?.dataset?.journalView || "active");
}

export function initTerminalShell() {
  if (typeof document === "undefined" || document.documentElement.dataset.termShellWired === "1") return;
  document.documentElement.dataset.termShellWired = "1";
  document.addEventListener("keydown", onGlobalKeydown);
  wirePaletteUi();
  wireJournalTabs();
  setJournalView("active");
  syncJournalPanelsForNavGroup();
  const navObserver = new MutationObserver(syncJournalPanelsForNavGroup);
  navObserver.observe(document.body, { attributes: true, attributeFilter: ["data-nav-group"] });
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initTerminalShell);
  } else {
    initTerminalShell();
  }
}