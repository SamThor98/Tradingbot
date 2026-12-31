# 79 - Market Terrain, Valuation Workbooks, and sector total-return audit

Date 2026-12-29 Central. Branch dot/cio-evidence-readiness-20261229, HEAD be82a48. Original research-only implementation from actual CIO Brain demo inspection. Existing Quick Check pricing model and scanner/trading functionality unchanged. **Local branch only, not deployed, no promotion.**

## Market Terrain

- Actual local price-cache 11 sector SPDR ETFs and seven theme ETF proxies, windows of 1, 5 and 20 matched SPY sessions, fixed comparable relative percentage-point scale. No claim of full subsector coverage, causal importance, total return or alpha. Unknown macro sources remain unavailable; VIX is separate measured context if available.
- Dec 29 cached price-close: all 11 sector and seven theme rows measured over each window. Sector breadth up/down 3/8 (1 session), 10/1 (5), 6/5 (20); XLE led the one- and five-session relative windows, XLC led 20. Cold first source assembly ~4.8sec, cached subsequent horizons ~0.05sec, JSON ~36KB. These are historical cache observations, not new live quotes.
- Accessible terrain, bars and comparator detail; hypothetical user-specified market plus residual pp scenario separated from measured baseline and not a forecast. No order logic. Rendered chart bounds, mobile bars, label collision suppression with all rows retained in accessible bars/table.
- Operator authenticated GET market-terrain, bounded fixed scope and cache; tenant fails closed. JSON export on explicit click, local Blob.

## Valuation Workbooks

- Original client-side revenue-driven FCFF reverse DCF, with market input and inside view columns, distinct end-period and mature margin, revenue CAGR/horizon, WACC, terminal g/ROIC, tax, incremental sales/capital; year-by-year operating profit, reinvestment, PV, explicit equity bridge, implied growth solution and sensitivity. Null stays unknown; no hidden analyst consensus. No buy/sell/order instructions.
- Blank default, fictional demo only on explicit click, local-only workbook import with confirm preview and JSON export. Up to eight companies. Existing Quick Check FCF-growth pricing panel unchanged.
- Operator authenticated SEC candidate GET uses fixed local compact CIK/price and single bounded companyfacts ZIP member. Prefill review never overwrites existing actuals, no automatic share basis/other claims/WACC/growth assumptions. Exact cutoff, ticker/CIK, filing period/tag/accession/date, raw and worksheet units, caveats persisted for accepted fields through local export/import; manual edit clears corresponding receipt. Company and request-generation identity pinned; unexpected/stale response cannot apply to another company. Imported money scales explicitly convert USD millions to worksheet scale.
- Independent actual data audit caught stale NVDA alias: old prioritized RevenueFromContractWithCustomerExcludingAssessedTax selected FY2022 USD 26,914m. Fixed latest comparable annual selection across aliases. Actual corrected FY ended 2026-01-25 filed 2026-02-25 accession 0001045810-26-000021 Revenues USD 215,938m, operating margin 60.3816836%. AAPL FY2026 revenue 478,834m filed 2026-11-03, debt incomplete; CVX latest annual 184,432m, operating margin/cash/debt gaps; share/price corporate-action equivalence not certified for all three. No valuation computed from these partial actuals.
- Independent actual export/import confirmed NVDA revenue 215.938 USD billions when imported worksheet scale is billions; raw SEC unit USD preserved separately; diluted shares and other claims remain null.

## Locked sector momentum diagnostic with official cash distributions

Isolated artifacts: D:/TradingBot_alpha_sector_total_return_20261229. Official State Street original historical distributions workbook SHA cda51ef2c83cf024abc960ef072cdb7e4b452598d762bc793a99bd1a7c50e663. 515 source rows, 506 retained and 9 quarantined; five 2025-12-05 2:1 splits XLB/XLE/XLK/XLU/XLY verified and pre-split cash divided by two because prices are split-adjusted. XLF 2016 in-kind XLRE event quarantined; XLRE early missing sessions quarantined. One strict annual XLY reconciliation difference $0.0062095 remains (no waiver). Candidate coverage is not independently certified executable total return. Underlying original price hashes unchanged.

Common price dates 2018-06-29 to 2026-11-30; 101 complete monthly returns x11 =1111 rows; 88 holding months 2019-08-31 to 2026-11-30. Incomplete Dec 2026 excluded. Locked 12-month momentum, one skip, 10bp trading, 50bp annual borrow. Matched exact same periods/coverage. All 11 eligible each month. No parameter retuning or fresh holdout.

| Matched diagnostic | Price-only | Cash reinvested |
| --- | ---: | ---: |
| Net cumulative return | +4.8518% | -8.7071% |
| Net CAGR | +0.6481% | -1.2345% |
| Max drawdown | 17.8134% | 26.0051% |
| Ending net equity | 1.0485176273 | 0.9129290555 |

34 of 88 monthly formations changed. Cash distributions reverse the positive price-only result. **Failed diagnostic, NOT new alpha, not promotion, no claim of executable profits.** All artifact hashes independently re-read, ending equity/CAGR/drawdown independently recomputed. No production cache replacement. Do not compare to the older 178-month price-only baseline without matching dates.

## Final verification

- Full offline Node suite 562 tests: 557 pass, 5 skipped, zero failures (browser fixture conditions are independently evaluated). Combined guarded Python source, direct-route and frozen navigation suite 62 passed; no live startup, dotenv reads or outbound network. Earlier independent focused math 26 passed, all three new renderer/math suites passed, and identity-lock regression passed. Browser visual QA: 70 measured terrain/fictional workbook states plus native callback/keyboard/import checks passed; 12 actual SEC prefill review cases passed. Targeted scale regression 20/20 workbook JS checks, real raw receipt export/import verified. Root mobile/desktop spot visual checks performed offline, not deployed.
- Protected hashes same as report72: ledger 3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be, phase gate 9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f, cycle4 prereg 3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27, prospective amendment 489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a. No branch change, no commit, stash preserved. No order, execution, Schwab OAuth or environment changes.

## Runtime boundary

Existing 8182 Python listening process started Dec 29 at 12:07:12 PM CT. Read-only live browser showed new Research static tabs present, Drivers returned Requested resource was not found (old runtime has not loaded new route). No restart was performed. After separately authorized dashboard-only restart, verify runtime identity, Research Terrain/Valuation/Drivers/Foundations/Source Coverage routes and auth behavior, then visually inspect actual live state. No automatic scheduler/strategy deployment. Plugin LIVE remains regime_v2_only.

Final independent spot acceptance: **16/16 passed** after label decluttering and unit receipt refinement. At actual 20-session desktop view, 17 labels displayed with XLB selected (1 suppressed), 16 with HACK selected (2 suppressed), all 18 keyboard options retained, selected label shown, zero rectangles overlap and zero internal clipping. Actual NVDA receipt preserved value 215.938 USD billions / original source units USD, CIK 0001045810, cutoff 2026-12-29, period 2025-01-27 to 2026-01-25, filed 2026-02-25, accession 0001045810-26-000021 through export and import; unsafe shares/claims remained null. No live-service interaction.
