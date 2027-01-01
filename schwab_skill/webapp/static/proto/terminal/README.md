# Terminal Pro shared kit (`static/proto/terminal/`)

One shared component kit for the Terminal Pro + Conviction pages. Land changes here once;
do not fork `kit.js` / `kit.css` / `tokens.css` per page.

## Files

| File | Purpose |
|---|---|
| `tokens.css` | Design tokens (colors, fonts, radii, glows, `--header-h`, `--cmd-h`) plus the base reset and `.mono` |
| `kit.css` | Shared chrome and components: `.cmd-bar` header, `.mode-tabs` nav, KPI strip, chips, terminal table, zone bar, pillar chips/LEDs, radar, timeline rail, command palette, toasts, skeletons, mobile rules, and compatibility rules for pages moved off Home's `styles.css` |
| `kit.js` | ES module with the shared API below |
| `<page>.html/.js/.css` | One standalone page each: `ticker`, `research`, `ideas`, `journal`, `data`, `intel`, `lab`, `system` |

Pages load kit assets with absolute paths (`/static/proto/terminal/...`) so they work from app routes.
A page stylesheet may add page-specific layout, but shared chrome belongs in `kit.css`.

## App routes

| Route | Serves |
|---|---|
| `/` | Terminal Pro Home (ready bench), `static/terminal/index.html` |
| `/ticker`, `/ticker/{SYMBOL}` | `ticker.html` (the page reads the symbol from the path, or `?ticker=`) |
| `/research` | `research.html` |
| `/ideas` | `ideas.html` |
| `/journal` | `journal.html` (supports `?ticker=` to prefill the quick-entry form) |
| `/data` | `data.html` |
| `/intel` | `intel.html` |
| `/lab` | `lab.html` |
| `/system` | `system.html` |
| `/classic`, `/?screen=...` | Previous classic dashboard |

Use `tickerHref(symbol)` to build per-ticker links (`/ticker/ETON`).

## Header

Each page has an empty mount point; `mountHeader` fills it with the brand, the nav for every page
(Home, Ticker, Research, Ideas, Journal, Data, Intel, Lab, System, Classic), the palette trigger,
the IWM regime pill and the sync pill. Supported mount points:
`<div id="kitHeader">`, `<div id="headerMount">`, `<header class="cmd-bar" id="cmdBar">`, or none
(the header is prepended to `<body>`). The sync pill is `#liveStatus`; pages that look up `#syncPill`
can fall back to `#liveStatus`.

```js
mountHeader({
  activePage: "ideas",      // home | ticker | research | ideas | journal | data | intel | lab | system
  onTicker: null,           // optional (ticker) => void, used by the ticker page to switch in place
  extraActions: [],         // optional palette actions [{ label, sub, run }]
  getTickers: null,         // optional () => [{ ticker, sub }] added to the palette
  actions: [],              // optional palette actions (alias of extraActions)
  bindPalette: true,        // false: render the header and palette shell, but leave palette
                            // trigger/input/keyboard handling to the page (research, intel, lab, system).
                            // Number keys 1-9 still jump between pages.
});
```

Keyboard: `Ctrl+K` or `/` opens the palette, `1`-`9` jump between the pages in nav order.

## JS API (keep stable; add, don't rename)

Data access
- `apiFetch(url, { timeoutMs = 6000, cache = true, signal, method = "GET", body })` -> `{ ok, status, data, error }`. Unwraps the `{ ok, data }` envelope, sends `X-API-Key` from localStorage when present, falls back to the last cached GET on failure.
- `readCache(path)`, `readApiCache(path)`, `peekCache(url)` -> cached `{ ok, data }` or `null`
- `unwrapEnvelope(json, status)`

Formatting
- `escapeHtml`, `formatMoney(v, digits)`, `formatPrice`, `formatPct(v, digits)`, `formatDate`, `formatAge`, `formatInt`, `daysUntil(dateStr)`, `barDay(t)`

Components (return HTML strings unless noted)
- `renderZoneBar(row)` with `row = { last, stop, buyLow, buyHigh, trim, zoneStatus }`; falls back to an RS/Stage bar when only `rsRank`/`stage2` exist
- `renderPillarChips(rowOrArray)`, `renderPillarRadar(rowOrArray, size)` — accept a row with `pillars`/`pillarStates`/`pillarScores`, or an array of 4 pillar infos `{ score, passed, state }`
- `pillarInfo(row, key)`, `pillarsFromBrief(brief, row)`, `applyBriefAndSec(row, brief, sec)`
- `renderCandleChart(container, candles, row, { height, onCrosshair })` — lightweight-charts candles with stop/buy/trim price lines
- `renderTimeline(items)` -> HTML string, or `renderTimeline(container, items, { selectedId, onSelect })` which writes into the container
- `renderSparkline(values, opts)`, `renderSvgSparkline(values, opts)`
- `tickPrice(el, value, formatter)` — price flash on change
- `zoneMeta`, `zonePositionPct`, `classifyZone`

Status, palette, toasts
- `setSyncState(mode)`, `setStreamStatus(mode)` — `cached` | `syncing` | `live` (case-insensitive)
- `showToast(message, tone)`
- `openPalette()`, `closePalette()`, `isPaletteOpen()`, `setPaletteTickers(rows)`, `registerPaletteTickers(tickers)`, `setPaletteActions(actions)`
- `tickerHref(symbol)`

Constants: `PAGES`, `BENCH_TICKERS`, `PILLAR_KEYS`, `PILLAR_META`, `PILLAR_IDS`, `BRIEF_ID_TO_KEY`, `IWM_SEED`.

## Rules
- Read-only research UI. The only write used by these pages is the Journal quick-entry `POST /api/catalyst-journal/entries`.
- First paint from cached seeds/snapshots; never leave a panel on "Loading" when the API has answered.
- Adding a page: add it to `PAGES` in `kit.js`, add its route in `webapp/main.py` via `_terminal_page`, and link it from the Home nav. Do not copy the kit.
