# Omega II 12 — Visual closure

Date: 2026-12-28. Dashboard: `https://127.0.0.1:8182/` (runtime `revision=39c02b8`, `tree=c854c6c6814d`). No live orders were placed.

Ledger quote: `plugin_live` is `regime_v2_only`. Phase-1 `control_legacy` PF mean 1.089 / worst era 0.903.

## Status

**FIXED, PENDING RESTART.** The 160-combination matrix runs reproducibly. The measured CSS defects and the listed JS and HTML defects are fixed. The import-map error remains until the dashboard restarts.

## Prior matrix

`validation_artifacts/wave5_viewport_matrix.json` (generated 2026-12-28T19:33:02Z) contains all 160 unique combinations, and every `measured_inner_width` matches its width. It measured only document overflow (`documentElement.scrollWidth > clientWidth + 1`), which was false in all 160. It did not record whether the theme, density, or screen was actually applied, and it captured no screenshots or other checks. `html` and `body` use `overflow-x: clip`, so that single check misses content clipped at the viewport edge.

## Automation

`scripts/omega2_visual_matrix.py` drives headless Chrome (falling back to Edge or bundled Chromium) with the Playwright already installed in `.venv`.

- Authentication uses `webapp.local_auth` to read the operator secret and mint an `olc_operator_session` cookie. The secret is redacted from all stored output.
- Every non-GET request is aborted. The only blocked request in both runs was `POST /api/auth/session`.
- Navigation is limited to `https://127.0.0.1:8182/`. GET requests for the page's font and chart CDN assets are allowed; `--block-cdn` disables them.
- The script only actuates workspace tabs, the theme and density selects, and, in the chart probe, the System lane tab and three chart disclosures.
- The feature guide, screen nudges, and auto-scan-on-load are suppressed through browser storage in the throwaway context.

Each combination records document overflow and offscreen elements, holdings visibility on Research, topbar behavior, provenance markers, WCAG AA contrast sampling, density application, charts, navigation consistency, loading and stale states, and console errors. Loading and stale states are also exercised in separate contexts at 1440 and 390: private API GETs are held to observe loading, and GET JSON provenance is rewritten as stale inside the browser. Each row carries the nearest probe result under `states.probe`.

### Rerun

From `schwab_skill/`:

```powershell
.venv\Scripts\python.exe scripts\omega2_visual_matrix.py --output validation_artifacts\omega2\visual_matrix_post.json --screenshot-prefix post_
```

Without arguments the script writes `validation_artifacts/omega2/visual_matrix_latest.json` and `latest_*.png` screenshots, so the baseline is kept. A full run takes about five minutes. Useful options:

- `--widths 1440,390 --themes dark --densities compact --screens research` for a subset
- `--skip-state-probe --no-screenshots` for a faster pass
- `--channel msedge` to choose the browser

If `.venv` lacks Playwright, install it with `.venv\Scripts\python.exe -m pip install playwright`.

## Evidence

- `validation_artifacts/omega2/visual_matrix_pre.json`: full 160-combination run before CSS fixes, including state and chart probes.
- `validation_artifacts/omega2/visual/pre_*.png`: eight baseline screenshots.
- `validation_artifacts/omega2/visual_matrix_post_css.json`: 160-combination run after CSS fixes, without probes.
- `validation_artifacts/omega2/visual_matrix_followup.json` and `validation_artifacts/omega2/visual/followup_*.png`: 80 combinations at 1440, 1280, 1024, and 390 after the follow-up fixes, with state and chart probes.

| Check | Before | After CSS fixes |
|---|---|---|
| Document overflow | 0 / 160 | 0 / 160 |
| Combinations with offscreen elements | 16 | 0 |
| `#mainContent` overflow | 16 | 0 |
| Dark combinations with WCAG AA failures | 80 / 80 (up to 123 failures) | 0 / 80 |
| Compact pairs with no reduction | 32 / 80 | 0 / 80 |
| Compact pairs taller than comfortable | 70 / 80 | 3 / 80 (see below) |
| Research first holding row fully visible | 26 / 32 | 26 / 32 |
| Navigation inconsistencies | 0 | 0 |
| Console errors during combinations | 0 | 0 |
| Scan triage columns | 9 | 9 |

The three remaining taller compact pairs are System measurements where `#jobHeartbeatBody` was still loading during the comfortable sample.

## Findings

- **Overflow.** At 390, the `#todayTools` grid was 435px wide and `.theme-stage2-table` extended to x=526. At 1024 and 1280, agent-monitor text spilled past the viewport. `body.scrollWidth` still exceeds the viewport at 768 and 390 because of the hidden `#notifBellBtn` tooltip.
- **Holdings.** The first holding row is fully visible at most widths. At 1280×800 comfortable it starts at y=709 and ends just below the fold. At 1024×768 it starts at y=831 comfortable and y=703 compact.
- **Topbar.** No controls were clipped or overlapping. At 390 the sticky topbar is 188px tall (22% of the viewport) and the dock adds 61px. Theme and density selects stay visible at every width.
- **Provenance.** The portfolio provenance badge and stale warning were clipped inside `#portfolioMeta`. Badge details are exposed only through `title` in 128 of 160 combinations. `#scanFresh` reports `scan 3h ago · stale` but is hidden by CSS.
- **Contrast.** Dark mode left light-theme colors on summaries, muted text, the scan section frame, mobile scan cards, primary buttons, and the active dock tab. `#screenContextCta` was invisible in light mode (1.04:1).
- **Density.** Compact mode added padding and margin to cards that had none, while its table-cell and topbar reductions were overridden by `!important` rules.
- **Charts.** The chart library loaded. The only chart visible on the default screens was the empty `#tradingChart`. Opening disclosures rendered the SPY chart, the live-monitor bars, and the decision PF charts. At 390 the live-monitor charts were 450px wide.
- **States.** Every screen showed a loading indicator while requests were held, and it cleared after release. The stale probe produced warnings on Research, Intel, System, and Backtest. Today showed no stale marker.
- **Console.** Each page load logs `Failed to parse import map: invalid JSON` because the running process serves the literal `__ASSET_IMPORT_MAP__` placeholder.

## CSS fixes

`webapp/static/readability.css`:

- Made `#screenContextCta` text use the accent color in both themes.
- Mapped the legacy `--ui-*` tokens to the dark palette and corrected dark colors for summaries, labels, inactive tabs, primary-button text, the activity badge, the action center, the workflow frame, the near-miss panel, code, scan chips, and mobile scan cards.
- Limited the dark mobile refresh icon to widths of 767px and below and restored its size.
- Removed the compact card padding and margin that enlarged cards, and made compact table-cell and topbar reductions apply. The scan triage table is excluded from the cell change.
- Kept the portfolio provenance badge and stale warning visible, and kept the Research freshness hint in compact mode.
- Constrained `#todayTools`, wrapped agent-monitor text, and let `#themeStage2Body` and `#retestStatusBody` scroll horizontally.

`webapp/static/styles.css`: constrained the mobile `.bt-live-charts` and `.bt-tape` grid columns.

## Follow-up fixes

| Item | Change |
|---|---|
| Holdings at 1024 and 1280 | `readability.css` tightens Research spacing, KPI padding, and holding-row padding between 769 and 1439px. The first row now ends at y=652 of 768 at 1024 and y=613 of 800 at 1280 in comfortable density. |
| Accessible provenance | `modules/freshness.js` makes each badge a focusable disclosure. Enter or Space opens the details, Escape closes them, and `aria-describedby` exposes them to screen readers. `panels/cockpit.js` uses the same control. |
| Stale wording | The warning cites the freshness budget only when the data is older than that budget. |
| Portfolio provenance | `index.html` mounts `#portfolioProvenance` beside `#portfolioMeta`. `screens/research.js` hides it when the portfolio is unavailable. `panels/portfolio.js` was not edited. |
| Today stale scan | The Today context chip shows the scan age and `stale`, and `#scanFresh` is visible while the scan is stale. |
| System status | Failed validation or a failed health probe now shows `HEALTH DEGRADED` in the verdict, the context chip, and the next-decision card. The Validation KPI reads `Fail`. |
| Job heartbeat | Refreshing keeps the previous rows. |
| Backtest stale note | The stale snapshot note is merged into an existing stale warning. |
| Chart labels | The SPY chart canvas has `role="img"` and a descriptive label. `#tradingChart` no longer carries an `aria-label` on a generic `div`; the drawn SVG is labelled. |
| Research density | `modules/researchTabs.js` no longer writes the global `body.dataset.density`. |
| Import map | The placeholders in `index.html` are preserved. The running process still serves them literally. |

## Verification

- `node --test tests/js/*.test.mjs`: 231 passed, including the new `tests/js/omega2Visual.test.mjs`.
- `python -m pytest -q` on 22 frontend-related test modules, including `tests/test_scan_triage_table_width_contract.py`: 290 passed, 2 skipped.
- `python -m ruff check scripts/omega2_visual_matrix.py` and `ruff format --check` passed.
- Follow-up visual check: no overflow, no dark contrast failures, no navigation inconsistencies, no console errors during combinations, and the first holding row fully visible in 16 of 16 Research views. No provenance badge relies on `title` alone. The portfolio stale warning is no longer clipped, Backtest shows one stale warning, and Today reports the stale scan.
- Keyboard check in the browser: Enter opened the portfolio provenance details and Escape closed them.

## Limitations

- Other agents were editing JS and HTML during these runs, so data-dependent measurements can shift between runs.
- The pre run predates a few detector additions. The follow-up file lists `#portfolioProvenance` as a hidden stale marker because that host uses `display: contents`; the detector was corrected afterward.
- Contrast sampling ignores pseudo-elements, hover and focus states, and content inside closed disclosures. Light-theme failures of up to 7 per combination remain.
- In compact density the portfolio freshness sentence and the Research freshness hint stay on one line. The provenance disclosure carries the full details.
- The follow-up check covered four of the eight widths.

## Next action

After the orchestrator restarts the dashboard, rerun the full matrix with the command above and confirm the import-map error is gone.
