# 92 — Research watchlist, macro sources, and evidence-card authorization enum

Date: 2026-12-29. Status: **UI INTEGRATION / FAIL-CLOSED / NOT QUALIFICATION / NOT PROMOTION / NOT ALPHA**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted and were not requested. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, route, `index.html`, or `app.js` edit.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor.

## Backup before edits

| File | Backup | Pre-edit SHA-256 | Bytes |
|---|---|---|---|
| `webapp/static/panels/researchDesk.js` | `%TEMP%\omega2_research_watchlist_macro_backup_20261230T034427Z` | `39695b762e8207111a6b61b4ed27d215a203e12afaa614eb70854c6fa1fddad4` | 74878 |
| `webapp/static/modules/researchEvidenceAuditCards.js` | `%TEMP%\omega2_research_evidence_auth_enum_backup_20261230T034725Z` | `55015e9ca59d5bae8d445d7eb0eadc111870b25e232ffc8e0fcf7dd126f6c147` | 24138 |
| `tests/js/researchEvidenceAuditCards.test.mjs` | same auth-enum backup | `ef6ad079769a92bfb90aaf0e190cea5b9ea8631437f7f6ea518ed3554a3e9999` | 12722 |

Watchlist module hashes at mount time, after the report 87 correction:

- `researchWatchlists.js` `5834427da7e623052a1983ad482524352475fd91e72ed4469fc2ff84e9f0b176`
- `research_watchlist_market_data.py` `b34809031bae54a9bcbdd474d8d178e9e327e9d233b09cb3b722ae46e9297a24`

Macro hashes still match report 90. No report 90 red-team file was present. The mount uses the current `researchMacroSourcesHtml` / `bindResearchMacroSources` contract.

## Evidence-card authorization enum

Actual report 88 `ApiResponse.data` envelopes include root `authorization: "operator"` or `"not_authorized"`. The previous `FORBIDDEN_KEYS` scan treated that enum as a secret, so all three cards rendered `forbidden_raw_estimate_or_secret_field`.

`containsForbidden` now permits only that exact root enum when `audience` / `authorized` match:

- `authorization=operator` requires `audience=operator` and `authorized=true`
- `authorization=not_authorized` requires `authorized=false` and audience `tenant` or `operator`
- nested `authorization`, token strings, and every other forbidden estimate/credential key still reject

Metric display also requires operator success: `audience=operator`, `authorized=true`, `authorization=operator`. Tenant and invalid envelopes fail closed.

Complete envelopes were captured by calling the guarded route functions directly, with dotenv and sockets blocked. No live HTTP.

Artifact: `validation_artifacts/omega2/report89_research_evidence_audit/report88_complete_api_envelopes.json` sha256 `8de6e2cede11be42b4072bcfcaaf491c4a776c18f71a143308e5bb722a0908d9`.

Pure renderer recheck on those envelopes:

- Industry: **34** ranked-book list changes, **29** membership/weight changes, **5** order-only months
- Data repair: frozen blank starts **1087**, candidate V2 blank starts **1086**, candidate V2 rows **3705**
- Prospective: **56** snapshots / **0** receipt-verified / **0** events

A static-module reload is enough for the current preview to pick up `researchEvidenceAuditCards.js`. This pass did not restart 8182/8183.

## Watchlist and macro mounts

Stored Following still loads `/api/research-desk/following` through `followingHtml`. After that render, the panel appends an in-memory `createWatchlistSession` collection. The collection starts empty. Holdings, scan, and stored Following rows are not copied in.

The host cache loader sends only:

`GET /api/research-desk/watchlist-market-data?tickers=AAPL,NVDA&as_of=YYYY-MM-DD`

User notes stay in the member editor and are not query parameters.

Market Terrain still loads `/api/research-desk/market-terrain`. After that render, the panel appends `researchMacroSourcesHtml` for government-source delayed FRED levels. Terrain `as_of` must be an exact `YYYY-MM-DD`. The macro GET is:

`GET /api/research-desk/macro-sources?as_of=YYYY-MM-DD`

USO, TLT, and UUP are not substituted. Missing values stay Unknown.

Those two routes were still absent from `research_desk.py` at verification time. A 404 shows: `Dashboard backend awaits approved safe upgrade.` plus an explicit `http://127.0.0.1:8183/` research-only preview link. The panel does not auto-navigate, fetch 8183, or bypass auth.

Actual offline payloads:

| Artifact | Measured |
|---|---|
| `watchlist_market_data_actual.json` | AAPL **343.40**, NVDA **140.11**, both **2026-12-29** |
| `macro_sources_actual.json` | DGS10 **5.04** on 2026-12-28; DGS2 **4.85** on 2026-12-28; DCOILWTICO **86.64** on 2026-12-22; DTWEXBGS **125.3748** on 2026-12-24 |
| missing watchlist | ZZZZ / BRK.B `price_file_missing`, close `null` |
| tenant watchlist / macro | `tenant_local_reads_forbidden`, no rows |

## Validation

From `schwab_skill/`, offline Node only. No 8182/8183 request.

```text
node --test tests/js/researchEvidenceAuditCards.test.mjs tests/js/researchWatchlistMacroIntegration.test.mjs tests/js/researchDesk.test.mjs tests/js/researchTerrainValuationIntegration.test.mjs tests/js/cioEvidenceReadinessWave3.test.mjs
```

**90 passed**. `python -m ruff` was not required: this pass edited no Python. `validate_all.py` was not run.

## Limitations

- Live 8182/8183 visual QA was not performed.
- Watchlist and macro routes were not present, so the host currently fail-closes on 404 until the backend colleague lands them.
- Report 90 red-team corrections had not landed; macro hashes still match report 90.
- Compact closes and FRED prints are delayed diagnostics, not alpha.

## Required next action

Serve the two new authenticated GETs, then reload the static modules. Keep plugin LIVE at `regime_v2_only`. Do not treat 34 list changes as membership changes, 56 snapshots as measured E1/M1, or FRED/compact prints as trade instructions.
