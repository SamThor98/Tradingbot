/**
 * Shared Terminal Pro shell: command palette, keyboard helpers, price flash.
 * Classic script so index.html can load it without the module graph.
 */
(function (global) {
  "use strict";

  var REDUCED_MOTION = false;
  try {
    REDUCED_MOTION = Boolean(global.matchMedia && global.matchMedia("(prefers-reduced-motion: reduce)").matches);
  } catch (e) {}

  var paletteOpen = false;
  var paletteIdx = 0;
  var searchTimer = null;
  var extraItems = [];
  var tickerNav = { list: [], current: "" };

  function $(id) {
    return document.getElementById(id);
  }

  function isTypingTarget(el) {
    if (!el) return false;
    var tag = String(el.tagName || "").toUpperCase();
    return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || el.isContentEditable;
  }

  function onTickerScreen() {
    return document.body && document.body.classList.contains("ui-screen-ticker");
  }

  function flashPrice(el, nextValue) {
    if (!el) return;
    var prev = Number(String(el.textContent || "").replace(/[^0-9.\-]/g, ""));
    var next = Number(nextValue);
    if (Number.isFinite(next)) {
      el.textContent = "$" + next.toFixed(2);
    }
    if (REDUCED_MOTION || !Number.isFinite(prev) || !Number.isFinite(next) || prev === next) return;
    el.classList.remove("tick-up", "tick-down");
    void el.offsetWidth;
    el.classList.add(next > prev ? "tick-up" : "tick-down");
  }

  function ensurePaletteDom() {
    if ($("termPaletteModal")) return;
    var wrap = document.createElement("div");
    wrap.id = "termPaletteModal";
    wrap.className = "term-palette-backdrop";
    wrap.setAttribute("aria-hidden", "true");
    wrap.innerHTML =
      '<div class="term-palette-box" role="dialog" aria-label="Command Palette">' +
      '<div class="term-palette-input-row">' +
      '<span class="palette-ico" style="color:var(--cyan)">⌘</span>' +
      '<input type="text" id="termPaletteInput" placeholder="Jump to ticker, page, or action…" autocomplete="off" />' +
      "<kbd>Esc</kbd></div>" +
      '<div class="term-palette-list" id="termPaletteList"></div></div>';
    document.body.appendChild(wrap);
    wrap.addEventListener("click", function (e) {
      if (e.target === wrap) closePalette();
    });
    $("termPaletteInput").addEventListener("input", function (e) {
      paletteIdx = 0;
      renderPalette(e.target.value);
      queueTickerSearch(e.target.value);
    });
  }

  function defaultItems() {
    var pages = [
      { label: "Home", sub: "Operations workflow", href: "/?screen=operations" },
      { label: "Ticker Hub", sub: "One name, every stream", href: "/?screen=ticker" },
      { label: "Research Desk", sub: "Evidence and history", href: "/?screen=research" },
      { label: "Intel", sub: "Position intelligence", href: "/?screen=intel" },
      { label: "System", sub: "Diagnostics and health", href: "/?screen=diagnostics" },
      { label: "Lab", sub: "Backtests", href: "/?screen=backtest" },
    ];
    var items = pages.map(function (p) {
      return {
        label: p.label,
        sub: p.sub,
        run: function () {
          global.location.assign(p.href);
        },
      };
    });
    items.push({
      label: "Refresh dashboard",
      sub: "Reload current view",
      run: function () {
        var btn = $("refreshBtn");
        if (btn) btn.click();
        else global.location.reload();
      },
    });
    if (tickerNav.list.length) {
      items.push({
        label: "Previous bench ticker",
        sub: "[  key",
        run: function () {
          stepTicker(-1);
        },
      });
      items.push({
        label: "Next bench ticker",
        sub: "]  key",
        run: function () {
          stepTicker(1);
        },
      });
    }
    return items.concat(extraItems);
  }

  function paletteItems(q) {
    var s = String(q || "").trim().toLowerCase();
    var base = defaultItems();
    var typed = String(q || "")
      .trim()
      .toUpperCase();
    if (/^[A-Z][A-Z0-9.\-]{0,9}$/.test(typed)) {
      base.unshift({
        label: typed + " — Open Ticker Hub",
        sub: "Jump to research page",
        run: function () {
          global.location.assign("/?screen=ticker&symbol=" + encodeURIComponent(typed) + "#tickerHubSection");
        },
      });
    }
    return s
      ? base.filter(function (x) {
          return (x.label + " " + x.sub).toLowerCase().indexOf(s) !== -1;
        })
      : base;
  }

  function renderPalette(q) {
    var list = $("termPaletteList");
    if (!list) return;
    var items = paletteItems(q);
    if (paletteIdx >= items.length) paletteIdx = 0;
    list.innerHTML = items
      .map(function (it, i) {
        return (
          '<div class="term-pal-item' +
          (i === paletteIdx ? " active" : "") +
          '" data-i="' +
          i +
          '"><strong>' +
          escapeHtml(it.label) +
          '</strong><span class="term-pal-sub">' +
          escapeHtml(it.sub || "") +
          "</span></div>"
        );
      })
      .join("");
    list.querySelectorAll(".term-pal-item").forEach(function (el) {
      el.addEventListener("click", function () {
        var idx = Number(el.getAttribute("data-i"));
        if (items[idx]) items[idx].run();
        closePalette();
      });
    });
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function apiHeaders() {
    var headers = { Accept: "application/json" };
    try {
      var key = global.localStorage && (localStorage.getItem("tradingbot.api_key") || localStorage.getItem("tb_operator_key"));
      if (key) headers["X-API-Key"] = key;
    } catch (e) {}
    return headers;
  }

  function queueTickerSearch(q) {
    global.clearTimeout(searchTimer);
    var query = String(q || "").trim();
    if (query.length < 1) return;
    searchTimer = global.setTimeout(function () {
      fetch("/api/ticker-hub/search?q=" + encodeURIComponent(query) + "&limit=8", {
        credentials: "same-origin",
        headers: apiHeaders(),
      })
        .then(function (res) {
          return res.json();
        })
        .then(function (json) {
          var rows = (json && json.data && json.data.results) || [];
          extraItems = rows.map(function (row) {
            var ticker = String(row.ticker || "").toUpperCase();
            return {
              label: ticker + (row.name ? " — " + row.name : ""),
              sub: "Ticker Hub",
              run: function () {
                global.location.assign("/?screen=ticker&symbol=" + encodeURIComponent(ticker) + "#tickerHubSection");
              },
            };
          });
          if (paletteOpen) renderPalette(($("termPaletteInput") || {}).value || "");
        })
        .catch(function () {});
    }, 140);
  }

  function openPalette() {
    ensurePaletteDom();
    paletteOpen = true;
    paletteIdx = 0;
    extraItems = [];
    var modal = $("termPaletteModal");
    modal.classList.add("open");
    modal.setAttribute("aria-hidden", "false");
    var input = $("termPaletteInput");
    input.value = "";
    renderPalette("");
    global.setTimeout(function () {
      input.focus();
    }, 20);
  }

  function closePalette() {
    paletteOpen = false;
    var modal = $("termPaletteModal");
    if (modal) {
      modal.classList.remove("open");
      modal.setAttribute("aria-hidden", "true");
    }
  }

  function closeModals() {
    closePalette();
    var cmd = $("cmdPaletteDialog");
    if (cmd) cmd.classList.remove("open");
    document.querySelectorAll("dialog[open]").forEach(function (dlg) {
      try {
        dlg.close();
      } catch (e) {}
    });
  }

  function visibleTableRows() {
    var root = document.querySelector("[data-term-kb-root]") || document.getElementById("tickerHubBody") || document;
    var tables = root.querySelectorAll("table.term-table, table.ticker-hub-table");
    var rows = [];
    tables.forEach(function (table) {
      if (table.offsetParent === null && table.closest("[hidden], .is-tab-hidden")) return;
      table.querySelectorAll("tbody tr").forEach(function (tr) {
        if (tr.offsetParent !== null || tr.getClientRects().length) rows.push(tr);
      });
    });
    return rows;
  }

  function moveRow(delta) {
    var rows = visibleTableRows();
    if (!rows.length) return;
    var idx = rows.findIndex(function (tr) {
      return tr.classList.contains("is-kb-selected") || tr.classList.contains("selected");
    });
    if (idx < 0) idx = delta > 0 ? -1 : 0;
    var next = Math.max(0, Math.min(rows.length - 1, idx + delta));
    rows.forEach(function (tr) {
      tr.classList.remove("is-kb-selected", "selected");
    });
    rows[next].classList.add("is-kb-selected");
    rows[next].scrollIntoView({ block: "nearest" });
  }

  function openSelectedRow() {
    var row = document.querySelector("tr.is-kb-selected, tr.selected");
    if (!row) return;
    var link = row.querySelector("a[href]");
    if (link) link.click();
    else row.click();
  }

  function setBenchNav(list, current) {
    tickerNav.list = Array.isArray(list) ? list.map(function (t) { return String(t).toUpperCase(); }) : [];
    tickerNav.current = String(current || "").toUpperCase();
  }

  function stepTicker(dir) {
    var list = tickerNav.list;
    if (!list.length) return;
    var i = list.indexOf(tickerNav.current);
    if (i < 0) i = 0;
    var next = list[(i + dir + list.length) % list.length];
    if (next) global.location.assign("/?screen=ticker&symbol=" + encodeURIComponent(next) + "#tickerHubSection");
  }

  function switchHubPanel(num) {
    var btn = document.querySelector('[data-hub-panel-btn="' + num + '"]');
    if (btn) btn.click();
  }

  function onKeyDown(e) {
    var key = e.key;
    if ((e.ctrlKey || e.metaKey) && String(key).toLowerCase() === "k") {
      e.preventDefault();
      e.stopImmediatePropagation();
      if (paletteOpen) closePalette();
      else openPalette();
      return;
    }
    if (paletteOpen) {
      var items = paletteItems(($("termPaletteInput") || {}).value || "");
      if (key === "Escape") {
        e.preventDefault();
        closePalette();
      } else if (key === "ArrowDown") {
        e.preventDefault();
        paletteIdx = (paletteIdx + 1) % Math.max(1, items.length);
        renderPalette(($("termPaletteInput") || {}).value || "");
      } else if (key === "ArrowUp") {
        e.preventDefault();
        paletteIdx = (paletteIdx - 1 + items.length) % Math.max(1, items.length);
        renderPalette(($("termPaletteInput") || {}).value || "");
      } else if (key === "Enter" && items[paletteIdx]) {
        e.preventDefault();
        items[paletteIdx].run();
        closePalette();
      }
      return;
    }
    if (key === "Escape") {
      closeModals();
      return;
    }
    if (isTypingTarget(e.target)) return;
    if (key === "/") {
      e.preventDefault();
      openPalette();
      return;
    }
    if (!onTickerScreen()) return;
    if (key >= "1" && key <= "6") {
      e.preventDefault();
      e.stopImmediatePropagation();
      switchHubPanel(key);
      return;
    }
    if (key === "j" || key === "ArrowDown") {
      e.preventDefault();
      moveRow(1);
    } else if (key === "k" || key === "ArrowUp") {
      e.preventDefault();
      moveRow(-1);
    } else if (key === "Enter") {
      openSelectedRow();
    } else if (key === "[") {
      e.preventDefault();
      stepTicker(-1);
    } else if (key === "]") {
      e.preventDefault();
      stepTicker(1);
    }
  }

  function init() {
    ensurePaletteDom();
    document.addEventListener("keydown", onKeyDown, true);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  global.TerminalShell = {
    flashPrice: flashPrice,
    openPalette: openPalette,
    closePalette: closePalette,
    setBenchNav: setBenchNav,
    stepTicker: stepTicker,
    reducedMotion: REDUCED_MOTION,
  };
})(window);
