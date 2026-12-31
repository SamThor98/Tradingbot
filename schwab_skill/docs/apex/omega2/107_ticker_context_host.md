# 107 — Research desk ticker-context host

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **PRODUCTION HOST MOUNT / OFFLINE FIXTURE / DESCRIPTIVE / FAIL-CLOSED**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted and were not requested. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, scanner, scoring, route, `index.html`, or `app.js` edit. Preview siblings and serving files were left to the separate stage owner. Frozen `researchTickerContext.js` was not edited.

This pass does not score a return. Cached closes, filings, and workbook sources stay descriptive. Plugin LIVE was not changed.

Quoted from disk:

- `signal_edge_ledger.json` SHA-256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA-256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean `1.089` / worst era `0.903`

## Scope

Independent production Research desk host integration of the approved report 105 module:

- Frozen module `webapp/static/modules/researchTickerContext.js` SHA-256 `b0bcfa63739fc1ae8a28c716dc685949658fdd0b499e71e589fcccc67296a19e`
- Start only from the rendered authorized screener row or watchlist member plus the real loaded envelope
- Exact selected ticker, never a forged `originAuthorized` flag and never a default AAPL
- Destinations carry exact ticker and cutoff `2026-12-29`
- Company History for AAPL/NVDA/CVX waits for explicit Load; other tickers stay unavailable with no fallback
- Watchlists and Valuation carry the ticker without changing membership or workbook, and without automatic prefill/apply
- Return and Escape restore origin focus and invalidate stale responses
- Existing normal tabs and direct company controls stay in place
- Missing live route fail-closes with the existing 404 upgrade notice

Owned `researchDesk.js` was copied before the first host edit to:

`C:\Users\Sam Thoresen\AppData\Local\Temp\omega2_ticker_context_host_backup_20261230T052800Z`

| Backup file | SHA-256 | Bytes |
|---|---|---:|
| `researchDesk.js` | `fc168873973e480361783ca95d99760e6507469241b59cb0d5d7c3f833fa3938` | 123334 |

Risk, benchmark, relationship, and company-history frozen modules were not changed.

## Host behavior

Screener carry uses `_cachedScreenerState.selectedTicker` and `_cachedScreenerPayload`. Watchlist carry uses the selected member key and `session.getUi().marketPayload`. Both call `beginFromScreener` / `beginFromWatchlist`. Missing envelope, wrong cutoff, or absent row stay unauthorized.

Company History from context writes the exact carried ticker into the company inputs, holds operating history, and shows Load only for AAPL/NVDA/CVX. Direct search, ticker buttons, and company form submit invalidate the context session and keep the existing auto-load path.

Watchlists and Valuation open with a carried-ticker banner. Membership is not added. Workbook fields are not prefilled or applied.

Each origin/destination host keeps its own binder. A later Following remount no longer unbinds Screener destination buttons. Return/Escape restore the screener ticker button or watchlist member after the tab refresh remount.

## Independent redteam (P0)

An independent review of the first host mount found three material defects. Owned files were copied before overwrite to:

`C:\Users\Sam Thoresen\AppData\Local\Temp\omega2_ticker_context_host_redteam_backup_20261230T054608Z`

| Backup file | SHA-256 | Bytes |
|---|---|---:|
| `researchDesk.js` | `016e37d491b89761aa88ac17575c9f382bd967ec863aa3a1fbb55e2480a89ae3` | 137199 |
| `researchTickerContextHost.css` | `2583cbf5bad79dfa3e1f08cd7bbb471f8a1d24bf57c1da86d07b14e0b2348882` | 2700 |
| `researchTickerContextHost.test.mjs` | `66779b30fb05393747747eeda51865dd088fbfde2da71de57f503f8ee5a31843` | 16001 |
| `107_ticker_context_host.md` | `1aa32e1ae89388e48388a1cf5853400a41aaed5333448676898b93f2421e1758` | 7716 |

1. Carried Company History called `refreshCompanyDesk(carried.ticker)`, which always requested `/api/research-desk/company/${symbol}` before Load. Carried mode now paints local pending chrome and issues no generic company GET and no history GET until Load.
2. Direct Company search, ticker buttons, and the company form cleared `_tickerContextHoldHistory` without invalidating the session token or `_tickerContextHistoryGen`. A delayed carried AAPL Load could overwrite a direct NVDA file. Direct navigation now bumps the history generation, clears hold and destination acceptance, and returns the session to origin. History Load checks durable `originAuthorized`, hold, accepted destination, current token, and exact active company identity before the GET and after the await.
3. `navigateTickerContextDestination` ignored `moved.ok` whenever origin stayed authorized. Frozen `navigate` can still write `destination` on `preserved_state_changed`. The host now accepts a destination only when origin is authorized and (`moved.ok` or `reason === "ticker_not_reviewed"`). `origin_unauthorized` and `preserved_state_changed` do not tab, fetch, or carry.

## Measured tests

`node --test tests/js/researchTickerContextHost.test.mjs` — **14 passed**.

Focused coverage:

- Missing, forged, wrong-cutoff, empty, and absent-row screener starts stay unauthorized
- Watchlist start requires the selected member and a real loaded envelope
- MSFT Company History stays unavailable; AAPL is not substituted
- Explicit Load accepts the actual AAPL envelope; 404 fail-closes
- Rapid AAPL then NVDA selection drops the delayed AAPL history response
- Watchlist membership and blank workbook stay unchanged after destination carry
- Carried Company History issues no generic `/api/research-desk/company/` GET and no history GET before Load
- Direct NVDA search invalidates a delayed carried AAPL history response and then loads the NVDA company file
- `origin_unauthorized` and `preserved_state_changed` navigation do not fetch or change destination carry

Related regressions, all passed:

- `tests/js/researchTickerContext.test.mjs` — **17 passed**, frozen module hash unchanged
- Prior report 104 combined set — **85 passed**

Prior combined 112 still passed. Combined re-run with the new host tests: **116 passed**, 0 failed.

Offline fixture on `127.0.0.1:8767`, not 8182/8183:

- Screener AAPL carry used the actual cached screener envelope; Company History waited for Load with **0** generic company GETs, then showed Apple Inc. / 12 quarters / Q4 2026 revenue `114477m` after the exact history GET
- Escape returned to Screener and restored focus to the AAPL ticker button
- MSFT Company History showed unavailable coverage copy and no AAPL fallback; `ticker_not_reviewed` still opened the carried destination
- Valuation carried MSFT and left the blank workbook Unknown
- Watchlists carried MSFT without adding the name
- Watchlist carry without a loaded market envelope stayed `authorized_envelope_required`
- Direct NVDA search cleared carry and requested `/api/research-desk/company/NVDA`
- Forced history 404 showed the older-deployment notice and no fallback filings
- 1440 light/dark and 390 light/dark: page overflow false; destination buttons `44px` tall; dark panel background `rgb(27, 33, 43)` and text `rgb(236, 231, 220)`

Port 8767 was closed after capture.

## Frozen files, unchanged

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/modules/researchTickerContext.js` | `b0bcfa63739fc1ae8a28c716dc685949658fdd0b499e71e589fcccc67296a19e` | 35574 |
| `tests/js/researchTickerContext.test.mjs` | `be74db0bad1e4fa6115cac11f00cafac3be809ae6d851f98fd1a5bf283cee255` | 24443 |
| `webapp/static/modules/researchTailRiskEvidence.js` | `e8e0208b07d4f67b66e6c954778a722c109bb161a0065aa4c7560f125df0019b` | 29752 |
| `webapp/static/researchTailRiskEvidence.css` | `b1aa673d34db90ceac253159a023ca6bf321c4aa342cc2b79c3cdaa18044d81d` | 2275 |
| `webapp/static/modules/researchBenchmarkQualificationEvidence.js` | `de2fbb3dd472179dfe043863094bd065db1e4ce1f6fa4705f72568caabedfa07` | 20007 |
| `webapp/static/researchBenchmarkQualificationEvidence.css` | `483ed00cc93ed1b7e5f9691847f472381c1147b2a6df50010a227ee6fd1b994f` | 3886 |
| `webapp/static/modules/researchRelationshipStudy.js` | `dbae958c643f13e96f06b1f886fd795cb55624c1348a3d1714a1f2d088f0834f` | 31644 |
| `webapp/static/modules/researchCompanyOperatingHistory.js` | `fcbc88c8818d6c0d1f0aeb9e7ed747c6a1575f35c20ed09872810a64effb6b9d` | 36718 |
| `webapp/static/app.js` | `755b4e518ef8feb129bbe1f826a23879bc49937419a4d85830433814a57e6e50` | 261711 |
| `webapp/static/index.html` | `e525bfe6f5852b525e236c1353309297ba2a8dd152bebfdd27d2f837bf5c5de3` | 222514 |
| `webapp/routes/research_desk.py` | `a4812c79ced391731bce3f1b0c9c079e9ee206facce0014583ada10b8acb7505` | 119782 |
| `webapp/routes/tenant_research_desk.py` | `7821a39a95a2fe8d4e147c19ef03b9c6616a19064284168ddfe72d84af2c96ba` | 59475 |
| `webapp/static/researchRiskBenchmarkPanel.css` | `96d61ff0def64779b665bf673aa8e271fd47e06a1f3f242cb819f67d23fe0f18` | 1560 |
| `tests/js/researchRiskBenchmarkIntegration.test.mjs` | `da559794cf5cd3bbbb0264c916a92e09f73585bf872058314918f3351aac81e2` | 18286 |

## Owned files after this pass

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/static/panels/researchDesk.js` | `71dce0e0afb525665381b3975f1348b2c0342afdf53b2f5ea1a6961d53dec1dc` | 140468 |
| `webapp/static/researchTickerContextHost.css` | `524744a64734f27dbfb54aa7eeeed8abd7729d80eb7a9dfc57a9c71ebdd5c28f` | 2765 |
| `tests/js/researchTickerContextHost.test.mjs` | `99889adc748ea15326bcd8c2b2e09a16e425ab8af66d9a64dcccecfe0468a84a` | 23232 |

## Remaining gap

Production `https://127.0.0.1:8182/` was not requested, so this pass does not confirm whether the current live dashboard process already serves the new host files or the company-operating-history route. Preview mount remains with the separate stage owner. Watchlist carry stays fail-closed until the selected group has a loaded market envelope whose ticker list matches that group. Plugin LIVE stays `regime_v2_only`.
