# 50 — Offline synthetic viewport fixture wave 5

Date: 2026-12-29. Status: **MEASURED OFFLINE / SYNTHETIC / NOT DEPLOYED / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

## Overlap check

Owned files only:

- `tests/js/cioViewportWave5.test.mjs` (new)
- this report (new)
- screenshots written only under a unique temp directory, labeled SYNTHETIC / NOT DEPLOYED

Both owned files were absent before this pass. Production CSS/JS, `index.html`, trade controls, `threeMindsPaper.js`, `agentMonitor.js`, scanner, scoring, exits, quality gates, ledgers, preregistration, amendment, and the prospective evidence ledger were not edited.

Reports 26–37 were read. Later wave 3/4 reports 38–40, 44–47, and 49 were also read so the fixture used current renderer output.

## Method

The fixture imports the current pure renderers:

- `buildCioBriefing` / `cioBriefingHtml` / `summarizeCioProspectiveReadiness`
- `edgeDeskResult` / `guideHtml`
- `decisionInboxHtml`

It inlines the six dashboard stylesheets (`styles.css`, `overhaul.css`, `readability.css`, `government-news.css`, `job-heartbeat.css`, `os.css`) and omits Google Fonts, unpkg, and any live 8182 request. Chrome was launched headless with an isolated temp profile, `--offline`, blocked `http(s)`/`ws(s)` URLs, and CDP `Emulation.setDeviceMetricsOverride` at **390×844** and **1440×900**.

Synthetic states shown: known zero, missing/Unknown, partial source failure, missing clock, and evidenced stored counts. Every screenshot banner reads `SYNTHETIC FIXTURE — NOT DEPLOYED`.

No local dashboard reload, no separate HTTP server, no install/download, no Schwab call, no `.env` read.

## Verification

From `schwab_skill/`:

```powershell
& "C:\Users\Sam Thoresen\AppData\Local\Programs\cursor\resources\app\resources\helpers\node.exe" --test tests/js/cioViewportWave5.test.mjs
```

Result: **2 passed, 0 failed**.

Browser used: `C:\Program Files\Google\Chrome\Application\chrome.exe`.

Work directory:

`C:\Users\SAMTHO~1\AppData\Local\Temp\cio_wave5_visual_1798592255640_cf7c48e786ea78`

| Surface | Viewport | innerWidth | scrollWidth | Page overflow | Navigation |
|---|---:|---:|---:|---|---|
| Today | 390 | 390 | 390 | no | mobile dock visible; topbar tabs hidden by the 767px phone rule |
| Research | 390 | 390 | 390 | no | mobile dock visible; Edge and Guide rail tabs visible |
| Today | 1440 | 1440 | 1440 | no | topbar tabs visible; mobile dock hidden |
| Research | 1440 | 1440 | 1440 | no | topbar tabs visible; Edge and Guide rail tabs visible |

Screenshot pixel sizes matched the requested viewports: Today 390×7487 and 1440×3833; Research 390×9644 and 1440×5681.

Sampled production text contrast met WCAG AA 4.5:1 on the measured fixtures. Examples: CIO headline 16.87, CIO body 6.84, muted 6.12, Edge KPI value 14.70, Edge KPI label 5.34, mobile dock tab 5.74, 1440 topbar tab 12.28 / 5.69.

Protected SHA-256 unchanged:

- preregistration `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- amendment `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- evidence ledger `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`

Owned test hash after this pass: `tests/js/cioViewportWave5.test.mjs` `eb33e1314510e6d0fe8d573b15f6c59fc20939eee3aecef93949e62c204e33ac`

## Reproduced visual defect

**Research 390px rail overlaps the Edge heading.**

Measured boxes at innerWidth 390:

- `.research-desk-rail`: top 124, bottom 209, left 20, right 370, width 350, height 85
- `#researchEdgeBody h3` text `Prospective E1 / M1 evidence`: top 154, bottom 179, left 39, right 351, width 313, height 25

The screenshot shows `Edge` and `Guide` painted on top of that heading. The same rail does **not** overlap the heading at 1440 (rail left 32–252; heading left 285–1389).

Likely source, not patched here: `readability.css` sets

`html body[data-theme="editorial"].ui-screen-research #mainContent > .research-desk-shell { height: 0; overflow: visible; }`

for the desktop sticky rail. The `@media (max-width: 860px)` block sets that shell to `position: static` and wraps the rail, but it does not restore `height: auto`. At 390px the zero-height shell still paints the rail over the following Edge panel.

**Fix proposal for a later CSS owner:** inside the existing 860px query, set

`html body[data-theme="editorial"].ui-screen-research #mainContent > .research-desk-shell { height: auto; overflow: visible; }`

and remeasure Research Edge/Guide at 390px on disk identity. Do not treat this fixture as a deployed 8182 result.

This pass did not edit production CSS/JS.

## Limitations

- Live `https://127.0.0.1:8182/` was not restarted, reloaded, or opened. These measurements are offline synthetic fixtures, not the running dashboard.
- Google Fonts were omitted on purpose. Layout used local fallback fonts.
- The fixture chrome is a read-only subset: brand, workspace tabs/dock, Research Edge/Guide rail, and renderer output. Run Scan, Refresh, approve, and other trade controls were omitted and not exercised.
- Decision inbox `Record decision` markup is renderer output only. The form was not submitted.
- Contrast sampling covered representative text nodes, not every glyph on the page.
- Full `validate_all` was not run. No promotion.

## Required next action

Keep these files uncommitted. A later CSS owner can restore Research shell height at `max-width: 860px` and remeasure 390px Edge/Guide. After an operator-controlled 8182 restart, repeat the same 390/1440 checks on the live process. Do not promote. `plugin_live` stays `regime_v2_only`.
