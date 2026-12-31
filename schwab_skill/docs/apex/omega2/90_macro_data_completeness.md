# 90 — Macro data completeness from public FRED CSVs

Date: 2026-12-29 Central. Status: **HARDENED LOCALLY / FIXTURES UPDATED / NOT WIRED / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Backups: `C:\Users\Sam Thoresen\AppData\Local\Temp\macro_sources_backup_20261230T033900Z`, `C:\Users\Sam Thoresen\AppData\Local\Temp\macro_report90_redteam_backup_20261230T034448Z`, `C:\Users\Sam Thoresen\AppData\Local\Temp\macro_report90_fixture_backup_20261230T035202Z`. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted. No `.env` read, Schwab/OAuth/order/execution/scheduler call, paid API, plugin mode, ledger, phase-gate, scanner, scoring, backtest, exits, or quality-gate edit. Compact data cache was not edited. No new network.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Macro context is not alpha.

## Owned files

- `core/research_macro_sources.py` sha256 `d384722e8e1b9de03815aa03c69a8cf99a963dc3692e8dbd0613d401ccf5af76`
- `webapp/static/modules/researchMacroSources.js` sha256 `9eedb700c600c11835b78b9bdc37cd2b68b8eb59fb17e9123713f6a723b5e99e`
- `tests/test_research_macro_sources.py` sha256 `332fdb26b2ce504103e2bcee70f4a65901d530da2c917fb6aa3d948c04745921`
- `tests/js/researchMacroSources.test.mjs` sha256 `5a0e91be2804caca5a9adabeef239455a728abae90632e871d8955fde76aedfb`
- `tests/report90/test_macro_sources_redteam.py` sha256 `29a13d03fb09b05210008010c144b9edfc37d4a01c084a6e2b169045f1866e29`
- `tests/report90/researchMacroSources.redteam.test.mjs` sha256 `3062a52e34a5140f21739611c7faf9a9f5b5e04be4754ca97a6fd56b29c782c1`
- this report

Routes, panels, `index.html`, `marketTerrain.js`, `core/market_terrain.py`, scanner, scoring, backtest, exits, gates, config, modes, ledgers, `.env`, and Schwab/order paths were not edited. Root later integrates.

## Isolated evidence

Public, unauthenticated downloads only, host `fred.stlouisfed.org`:

- `https://fred.stlouisfed.org/series/{id}`
- `https://fred.stlouisfed.org/graph/fredgraph.csv?id={id}&cosd=2026-09-01&coed=2026-12-29`

Saved original bytes under `D:/TradingBot_macro_evidence_20261229` with SHA-256, source URL, and retrieval clock. Metadata sha256 `3138a78f0c034c40c6d36ace6526d676acf890c75047a3ed7cbb4fc5a73f9285`. No API key. No other network. ICE/CBOE copyrighted series were not requested.

| Series | CSV SHA-256 | Bytes | Latest CSV print | Root check |
|---|---|---:|---|---|
| DGS10 | `015e86dde480d11c47e969556da4707e626f0f81b47e75a96b80008bc17b6531` | 1363 | 5.04 on 2026-12-28 | match |
| DGS2 | `821b8e86cb4a40ae6f56c2febf0936bd6d34ff76f518370389c21bf398cba2f7` | 1362 | 4.85 on 2026-12-28 | match |
| DCOILWTICO | `1b4db0c0625f92c0de1962c032c6eb731e10eaf769d8448a936f136dbb9c77ff` | 1415 | 86.64 on 2026-12-22 | match |
| DTWEXBGS | `ad8ee2432a4d5b1c81def1b571d2d7707114e5469ac6ec082214f98d9067fff1` | 1654 | 125.3748 on 2026-12-24 | match |

Retrieval clock: `2026-12-30T03:36:56.907914Z`. No CSV date is after the 2026-12-29 cutoff or after the retrieval date. Blank cells remain missing: rates 5, WTI 2, dollar 4. They were not imputed.

All four series pages tag **Public Domain: Citation Requested** and license `https://fred.stlouisfed.org/legal/#copyright-public-domain`. License verification requires a matching HTML hash.

Citations:

- Board of Governors of the Federal Reserve System (US), Market Yield on U.S. Treasury Securities at 10-Year Constant Maturity, Quoted on an Investment Basis [DGS10], retrieved from FRED, Federal Reserve Bank of St. Louis; https://fred.stlouisfed.org/series/DGS10
- Board of Governors of the Federal Reserve System (US), Market Yield on U.S. Treasury Securities at 2-Year Constant Maturity, Quoted on an Investment Basis [DGS2], retrieved from FRED, Federal Reserve Bank of St. Louis; https://fred.stlouisfed.org/series/DGS2
- U.S. Energy Information Administration, Crude Oil Prices: West Texas Intermediate (WTI) - Cushing, Oklahoma [DCOILWTICO], retrieved from FRED, Federal Reserve Bank of St. Louis; https://fred.stlouisfed.org/series/DCOILWTICO
- Board of Governors of the Federal Reserve System (US), Nominal Broad U.S. Dollar Index [DTWEXBGS], retrieved from FRED, Federal Reserve Bank of St. Louis; https://fred.stlouisfed.org/series/DTWEXBGS

## Measured result, as-of 2026-12-29

Operator payload from the isolated evidence directory. Vintage is latest FRED print at retrieval, not point-in-time. Every series is stale versus the 2026-12-29 cutoff because the latest dated observation is earlier. Observation date is not the retrieval date.

| Series | Level | Observation | 1 observed session | 5 observed sessions | 20 observed sessions |
|---|---:|---|---|---|---|
| DGS10 | 5.04% | 2026-12-28 | 0 bp (from 2026-12-24) | +6 bp (from 2026-12-18) | +10 bp (from 2026-11-27) |
| DGS2 | 4.85% | 2026-12-28 | 0 bp (from 2026-12-24) | +4 bp (from 2026-12-18) | +16 bp (from 2026-11-27) |
| DCOILWTICO | $86.64 | 2026-12-22 | +2.56895939% (from 2026-12-21) | +11.46275569% (from 2026-12-15) | +6.41120118% (from 2026-11-23) |
| DTWEXBGS | 125.3748 | 2026-12-24 | −0.26521738% (from 2026-12-23) | −0.3240517% (from 2026-12-17) | +1.02446831% (from 2026-11-25) |

Rate windows skip the blank 2026-12-25 cell. WTI is Cushing spot, not USO. DGS10 is not TLT. DTWEXBGS is not UUP.

Local smoke after hardening reproduced the same four prints, stale flags, and license verification. Tenant audience returned no series. `fixture_mode=True` on the reviewed live directory returned `fixture_mode_forbidden`.

## Contract

```text
build_research_macro_sources(as_of, evidence_scope=None, audience="tenant")
research_macro_sources_contract()
researchMacroSourcesHtml(payload, uiState)
bindResearchMacroSources(host, handlers)
```

Tenant audience fail-closes and does not read disk. Operator mode reads only allowlisted files under injected `evidence_dir`. Live/default operator reads require the reviewed metadata digest, exact timezone-aware retrieval clock, and eight FRED HTTPS receipts with matching host, query, status, bytes, and hash. Absolute receipt paths fail closed. Test-only `fixture_mode=True` is explicit, refused on the reviewed live directory, and still requires exact metadata schema, known receipts, and matching file hashes. Hash mismatch fails closed with no prints. CSV series-id mismatch leaves that series unmeasured. Missing numbers stay null. A stored zero stays zero.

Renderer requires `research_macro_sources_v1`, operator authorization, `promotion: false`, known series, real dates, and series basis (`basis_points` for yields, `percent` for oil/dollar). Malicious labels or URLs fail closed. Unknown basis is not treated as percent.

## Validation

- `python -m ruff format` and `python -m ruff check` on owned Python files: pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_macro_sources.py tests/report90/test_macro_sources_redteam.py`: **17 passed**
- `node --test tests/js/researchMacroSources.test.mjs tests/report90/researchMacroSources.redteam.test.mjs`: **11 passed**
- Local FRED smoke on `D:/TradingBot_macro_evidence_20261229`: status `ok`; DGS10 5.04 / DGS2 4.85 / WTI 86.64 / dollar 125.3748; all stale versus 2026-12-29

## Limitations

- Latest-vintage FRED CSVs are not ALFRED point-in-time vintages.
- Publication lag leaves WTI at 2026-12-22 and the dollar index at 2026-12-24 versus as-of 2026-12-29.
- Market Terrain and Research routes were not wired in this pass.
- No live 8182 visual check.
- `fixture_mode` is test-only and must not be passed by production callers.

## Required next action

Root may later inject this payload into Market Terrain / Research. Keep plugin LIVE at `regime_v2_only`. Do not restart 8182 from this pass. Do not relabel USO, TLT, or UUP as these FRED series. Do not pass `fixture_mode` outside tests.
