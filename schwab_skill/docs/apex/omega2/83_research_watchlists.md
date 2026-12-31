# 83 — Local research watchlist collection

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NOT WIRED / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. The first write created new owned files. A later test-only assertion fix was backed up first.

This pass created only:

- `webapp/static/modules/researchWatchlists.js`
- `webapp/static/researchWatchlists.css`
- `tests/js/researchWatchlists.test.mjs`
- `docs/apex/omega2/83_research_watchlists.md`

Backup before the test assertion edit:

`C:\Users\Sam Thoresen\AppData\Local\Temp\omega2_research_watchlists_backup_20261230T032948Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `researchWatchlists.js` | `EFB4E480B8C42A93D888D1D303190E06E2BD29B0222A6E83BE3F1BB6F0F37AA1` | 44494 |
| `researchWatchlists.css` | `2AC507F4987611FD5FB1E627EDA0B20FE202616A43A8839E072CA294186CDDCF` | 3482 |
| `researchWatchlists.test.mjs` | `609FA59A4884D4EE43C6EDD022BDE9ABCECEB257FE74A173AC71F3B4B625C97F` | 10872 |

`app.js`, routes, panels, `index.html`, `readability.css`, Following/Notes/Library/Company/Screener consumers, scanner, scoring, backtest, exits, quality gates, config, plugin modes, ledgers, `.env`, and Schwab/order paths were not edited. The dashboard at `https://127.0.0.1:8182/` and preview `8183` were not restarted. No paid API, notification, or live portfolio read was made. External CIO Brain sites and private holdings/notes were not opened.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a new return. A watchlist is not alpha.

## Repo inspection (disk only)

Inspected Research Following, Notes, Library, Company, Screener, `wiki/cio-brain-evidence.md`, and `wiki/research-desk.md`. `wiki/cio-brain-evidence.md` records desk contracts, tenant fail-closed watchlist rows, and company `?ticker=` deep links. It does not describe user-defined watchlist groups.

| Surface | What disk actually does | Concrete gap |
|---|---|---|
| Following | `GET /api/research-desk/following` unions filing-intel `bench`/`watch` seeds, holdings, and last-scan names. UI is a read-only table of ticker, last close, 1-session return, roles, and the stored watchlist note. Tenant following stays empty with `filing_scope`. | Roles are fixed (`bench`, `watch`, `holding`, `scan`). No user-defined groups, no add/rename/remove, no evidence clocks. Seed tickers are `NTCT`, `KLIC`, `PLAB`, `STAA`, `PEGA`, `USLM` and `ATEX`, `NPK`, `COLM`, `UFPI`, `BOOT`. |
| Notes | Three persisted columns: published, observation, inside. POST writes local JSON. Optional ticker. Company file links to the Notes tab. | Notes are a journal, not a watchlist workflow. No user-entered evidence clock field beyond `created_at`. No grouping. No side-by-side note comparison. |
| Library | Local vault of PDF/TXT/MD/CSV with filename, bytes, and a text preview. Search is filename/preview. | Files are not tagged to tickers, groups, or evidence clocks. |
| Company | One ticker file: identity, cached close, returns, Sharadar vs sector median when ≥3 peers exist, same-sector tagged peers, filings, financials. | Comparison is one company versus a cached sector median. Tagged peers are not measured correlations. No multi-name research-note comparison. |
| Screener | Local last-scan / Sharadar preset screens with measured counts. | This is the existing US scan screen. A second scanner was not built. |
| Valuation workbook (unwired) | Up to 8 companies, comparative multiples and growth hurdles from user-entered workbook fields. | That comparison is valuation math, not watchlist grouping or evidence notes. |

Honest remaining gaps after this module, until root integration:

1. User-defined watchlist grouping is still absent from the live Following tab.
2. Cross-company comparison of research notes and evidence clocks is still absent from Company/Following.
3. Evidence-linked notes with user-entered as-of clocks are still absent from the Notes journal.
4. Library files still cannot be attached to a watchlist name.
5. Paid consensus, global catalogs, and proprietary CIO Brain datasets remain out of scope and were not invented.

## What the micro-module does

`researchWatchlists.js` is a pure client module.

- In-memory collection only. No `localStorage`, `sessionStorage`, IndexedDB, or fetch.
- Explicit JSON export, and import only after a preview plus confirm.
- Caps: 8 groups, 24 names per group, 64 names total, 8 evidence rows per name, 4 names in comparison.
- Company identity, research notes, evidence labels, and evidence clocks are user-entered. Empty clocks stay `Unknown`. The module does not stamp `Date.now()`.
- Cross-company comparison shows only those user-entered fields. It does not load prices, peer medians, or consensus.
- Import rejects URLs, oversized text, and payloads that include `portfolio`, `holdings`, `positions`, `quotes`, `prices`, `consensus`, or `orders`.
- Renderer is keyboard-usable, labeled, `aria-live`, and horizontally scrollable. CSS is scoped and responsive at 768px.
- Company links stay on the local Research route `/?screen=research&section=company&ticker=...`.

Root integration contract, not applied here:

```javascript
import {
  createWatchlistSession,
  researchWatchlistsHtml,
  bindResearchWatchlists,
} from "./modules/researchWatchlists.js";
```

Load `/static/researchWatchlists.css` after `readability.css`. Do not auto-seed Following holdings or scan names into this collection.

## Verification

```text
node --test tests/js/researchWatchlists.test.mjs
```

Result: **9 passed**, 0 failed.

Covered: empty state invents no tickers; user-entered identity/notes/clocks; blank clocks stay null; invalid tickers and naive timestamps fail closed; group/name/compare caps; comparison uses user-entered fields only; export/import requires confirm; URL/portfolio imports rejected; HTML escaping; binder events; source has no fetch or web storage; CSS has focus and 768px rules.

Not run: full Node suite, pytest, `validate_all`, live 8182 visual check. The module is unwired, so the operator dashboard cannot show it yet.

Post-edit hashes:

- `researchWatchlists.js` `EFB4E480B8C42A93D888D1D303190E06E2BD29B0222A6E83BE3F1BB6F0F37AA1`
- `researchWatchlists.css` `2AC507F4987611FD5FB1E627EDA0B20FE202616A43A8839E072CA294186CDDCF`
- `researchWatchlists.test.mjs` `9C674358862DE8CBD08B842A969DFCED2E30283B1FF5FCE467FD539ECAAD7ACF`

## Limitations

- Not mounted on Research. Root owns nav, route, panel, and `index.html` wiring.
- No persistence unless the operator exports JSON.
- No library-file attachment, no filing fetch, no holdings sync.
- Live 8182 identity and visuals remain unverified.

## Required next action

Root decides whether to mount this collection on Research without replacing Following, Notes, Library, Company, or Screener. After an authorized dashboard restart, verify the new static assets and keep plugin LIVE at `regime_v2_only`.
