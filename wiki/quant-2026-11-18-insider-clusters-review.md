---
source: n/a (quant agent independent review; experiments/backtester/insider_2026_11_18/ (insider.py sha256 66ca8a90...523a) and experiments/backtester/earnings_drift_2026_11_17/ (drift.py sha256 fed8de39...d690); read-only Python/PowerShell on DESKTOP-B7O4H9H; independent re-parse of the 51 SEC DERA Form 3/4/5 zips and independent event/sim/book rebuild on the quant box (/workspace/insider_audit/scripts: a1_parse_events.py, a2_holdout_rebuild.py, a3_handcheck.py, a4_book_on_theirs.py) from the clean_rerun_2026_11_17 price cache and the 11-17 Yahoo SPY dividend / BIL files; nothing written on the PC except this page and its index line)
created: 2026-11-18
updated: 2026-11-18
title: "Quant review 2026-11-18: insider buy clusters (SEC Form 4) holdout + earnings-drift stop rule"
type: review
tags: [quant, review, insider, form-4, sec, event-study, holdout, pre-registration, lookahead, multiple-testing, deflated-sharpe, bootstrap, sortino, survivorship, earnings-drift]
---

# Quant review: insider buy clusters + earnings drift (2026-11-18)

> **Insider clusters (V03): FAIL, confirmed. Freeze order and point-in-time timing are clean.** My own parse of the raw SEC zips and my own event, exit and book code reproduce all 195 holdout trades exactly (gross return diff < 1e-7). Holdout 2022-01-03..2026-11-16: PF 0.71 (bear_rates) / 1.12 (recent_current), mean 0.91, worst 0.71. Book CAGR +1.3%, Sortino 0.262 vs SPY TR 0.993, MDD -14.7% at 38% exposure. P(Sortino <= SPY) 0.87-0.88, Holm (1 finalist) the same. DSR 0.003 at N=326. The book did not beat T-bills either (Sharpe vs BIL -0.23). Pooled 20-day excess vs SPY is about -0.5% (CI about -1.6%..+0.7%). The finalist was never significant in-sample (raw p 0.44, Holm 1.0, DSR 0.002). **Earnings drift: stop rule verified.** The prereg hash matches, the stop rule written in the prereg is the one applied, and no holdout output exists. Nothing changes: SPY buy-and-hold TR stays the default ([[rulebook-2026-11-17]]).

Reviewed: [[bt-2026-11-18-insider-clusters]], [[bt-2026-11-18-insider-clusters-preregistration]], [[bt-2026-11-17-earnings-drift]], [[bt-2026-11-17-earnings-drift-preregistration]]. Context: [[quant-2026-11-17-alloc-search-review]], [[quant-2026-11-17-edge-search-review]], [[scan-confidence]].

## 1. Freeze order: PASS
- SHA-256 values match the claims: `preregistration.json` b63714fa...2380, `frozen_V03_C2_100_T200_SO.json` f9a32863...09aa. The frozen file records prereg b63714fa...2380, script 66ca8a90...523a and results_IS dfde242a...fc8a. All three match the files on disk. The holdout JSON (f12cd574...9ca6) records the same frozen, prereg and script hashes.
- Order by file mtimes (D: is exFAT, 2 s rounding; all CST): insider.py and preregistration.json 00:12:36; smoke 00:12:48; prereg wiki page 00:13:52; IS run 00:13:57-00:15:00; frozen 00:15:28 (frozen_at says 00:15:26); holdout 00:15:33-00:16:34; results page 00:18:18. The "prereg 00:13:52" in the write-up is the wiki page time. The JSON itself was written about 76 s earlier, which only strengthens the order.
- Each log has exactly one run (one "tickers with prices" line each), so there were no re-runs. insider.py refuses a holdout run if the result file exists or the frozen hash differs.
- Nothing written before the freeze touches 2022+ returns. The smoke run covers 2013-2014 only (its last trade exits 2014-12-31). trades_IS ends 2021-12-31. data_stats.json counts insider rows by year through 2026, but those are filing counts, not returns.
- The prereg names the variants, selection rule (IS legs, max 2 finalists ranked by IS book Sortino), holdout legs, costs and trial count (316 -> 326) before any result. One gap: the holdout legs omit an explicit "bootstrap 2.5% bound > 0" leg (the earnings-drift prereg has it). It is moot here: the 5d and 20d Sortino-edge CIs are about [-2.0, +0.5].

## 2. Filing-date lookahead: PASS (no lookahead found)
- **Signal date:** events are dated by SUBMISSION.tsv FILING_DATE. TRANS_DATE is used only to drop rows more than 60 days before filing or dated after it. No row has a weekend filing date.
- **After-hours:** acceptance time is not in the DERA data sets. Under EDGAR rules, Forms 3/4/5 submitted up to 10 p.m. ET carry that day's filing date. So a filing dated F is public by 10 p.m. ET on F at the latest. The signal is read at the close of the first session strictly after F (`DATES.searchsorted(F, side="right")`), and entry is the open of the session after that. That leaves a full session of margin.
- **Session counting** uses the SPY trading calendar, not calendar days. Hand sample: in 20 of 20 trades there are exactly 2 sessions from F to entry. Of 35 Friday filings, 29 entered Tuesday and 6 Wednesday (holiday weeks).
- **30-day window and $100k:** only filings with filing_date in (F-30d, F] count, so nothing later than F is used. In the hand sample of 20 trades against raw SEC rows, every triggering accession had FILING_DATE <= F, the distinct-filer and dollar totals match, and every one is an original Form 4.
- **Amendments and quarter assignment:** 4/A (9,638 P rows) and Form 5 are excluded. A late original is dated by its own filing date in the quarter it was filed, so quarter assignment cannot leak.
- **SMA200, ATR14 and 20-day median dollar volume** are rolling values on closes through the signal session.
- **Minor, not return lookahead:** two data-cleaning steps use later information. The price guard uses the ticker-quarter median transaction price (33 rows dropped). The ticker-reuse guard keeps the CIK that last used the symbol (973 rows dropped). Both are tiny and neither uses returns.

## 3. Is it really a FAIL? Yes, on every leg
Independent rebuild (my parse -> my C2_100 clusters -> my filters -> my scale-out sim -> my 10-slot BIL book):
- My parse matches theirs: 260,795 qualified rows, the same filters and the same 13.0% mapped. Their 34,025 final rows include mine (0 rows only in mine). The 39 rows only in theirs are all NOG, which is missing from my box price pull. NOG has no holdout trade.
- **Trades:** all 195 of theirs match mine on ticker and entry date. The max E diff is 2e-5 and the max gross diff 8e-8. I have 4 extra trades (KDP 2022-05-06, SLVM 2023-03-15, TPL 2024-04-10, TPL 2025-02-28). Their price-quality screen drops those tickers (non_positive_price in the cache). With the 4 extras included the result gets worse: PF 0.68/1.10 (mean 0.89), Sortino 0.21, CAGR 0.9%.

| holdout leg (their 195 trades, rebuilt by me) | mine | claimed | gate |
|---|---|---|---|
| PF bear_rates 2022-23 (n 61) | 0.707 | 0.71 | |
| PF recent_current 2024+ (n 134) | 1.117 | 1.12 | |
| PF mean / worst | 0.912 / 0.707 | 0.91 / 0.71 | >= 1.20 / >= 1.00: FAIL |
| P(PF gate) week-block bootstrap, 1w / 4w | 0.036 / 0.059 | 0.035 / 0.064 | |
| book CAGR / Sortino / MDD | +1.31% / 0.262 / -14.66% | 1.3% / 0.26 / -14.7% | |
| SPY TR CAGR / Sortino / MDD | +11.01% / 0.993 / -24.50% | 11.0% / 0.99 / -24.5% | Sortino > SPY: FAIL |
| P(Sortino <= SPY), circular 5d / 20d blocks | 0.875 / 0.878 | 0.873 / 0.880 | Holm < .05: FAIL |
| Sortino-edge 95% CI (20d blocks) | -1.99..+0.52 | -1.98..+0.51 | LB > 0: FAIL |
| DSR (daily edge vs SPY TR, N=326) | 0.0028 (SR -0.67 vs SR0 0.57) | 0.003 | FAIL |
| book Sharpe vs BIL | -0.23 | n/a | below T-bills |

- **Pooled 20-day excess vs SPY** (open at entry -> close 19 sessions later, clustered by entry week): on my 201-event panel (theirs is 197 events; the difference is the 4 quality-screened names) the mean is -0.51%, median -1.49%, hit rate 42%. The 1-week cluster CI is -1.66%..+0.71% (P <= 0: 0.81); with 4-week blocks it is -1.74%..+0.73%. Theirs is -0.44% (-1.57%..+0.74%). Same answer.
- **Sector-relative** +1.95% (CI +0.18%..+3.81%) is n=35, one of 6 holdout pooled cells, and covers only the ~18% of events with a sector map. It is not a gate leg. I agree it is noise.
- **In-sample (2015-21):** V03 Sortino 1.322 vs SPY TR 1.209. The raw bootstrap p is 0.442 (5d) / 0.470 (20d), Holm over 10 variants is 1.0, and DSR is 0.002. The Sortino edge CI is -1.05..+1.24. **The finalist was not significant in-sample.** It qualified only because the prereg did not require IS significance. The edge came from 36% exposure plus T-bill cash, not stock picking (7.0% CAGR vs 14.8%).
- **Universe coverage is a scope limit, not a reason to overturn.** C2_100 clusters across all issuers: 14,823 (IS 2015-21: 8,571; 2022+: 5,092). Mapped to the cache: 2,810 (1,561 / 1,104). So **about 81% of clusters were dropped.** The mapped slice is clearly bigger-cap. The median issuer transaction price is $41.50 mapped vs $9.98 unmapped, and 2% of mapped rows trade under $5 vs 34% unmapped. The result covers large/mid-cap survivors only. A small-cap test needs delisted-inclusive prices, which are not on disk.

## 4. Earnings drift side check: PASS
- `preregistration.json` sha256 6fb9de35...b13b matches the claim and PREREG_HASH.txt (written 00:05:42 CST). drift.py sha256 fed8de39...d690 matches the prereg's script_sha256 and the hash in results_IS.json.
- **The stop rule in the prereg is the one applied.** The prereg says that if no variant has 2015-21 book Sortino above SPY TR (1.21) and fold PF >= 1.20 / 1.00 plus the other legs, there are no finalists and no holdout. In is.log, book_sortino > spy_tr is false for all 10 variants and Holm is 1.0 for all 10, so FINALISTS is [] and the log reads "STOP RULE: no finalist; holdout NOT run".
- The best book is GV, Sortino 0.934 vs 1.209. Its random-admission p95 is 1.184 and its actual rank is the 43rd percentile, which matches the claimed 0.93 / 1.18. DSR is at most 0.013.
- **No holdout output exists.** The folder has no holdout_results.json or holdout_trades.parquet, results_IS.json says holdout_run false, and the IS data ends 2021-12-31. The smoke log (00:04:48, before the prereg) shows only data and SPY-TR sanity lines, with no variant returns.
- Trial count is consistent: earnings drift 306 -> 316, insider 316 -> 326.

## 5. Backtester numbers and wording
1. "prereg at 00:13:52" is the prereg wiki page time. preregistration.json is from 00:12:36. The order holds either way.
2. "in-sample p = 0.44" should read "raw p 0.44, Holm 1.0, DSR 0.002: not significant in-sample". The results page has this, but the message drops the Holm.
3. The holdout gate in the prereg omits the bootstrap-LB > 0 leg. This is moot here but should be standard in future preregs.
4. The 4 holdout events dropped by the price-quality screen (KDP, SLVM, TPL x2) should be listed. Including them makes the result worse.
5. data_stats.json reports value_total_usd $517 trillion for all tickers. That comes from unit errors in the unmapped rows. Use row and issuer counts, not dollar share, for coverage.
6. Correct as stated: hashes, timeline order, the 13% mapping, entry at F+2 sessions open, holdout PF 0.91 / 0.71, Sortino 0.26 vs 0.99, CAGR 1.3% vs 11.0%, n 195, pooled -0.44% (-1.57..+0.74), N=326, and the earnings-drift 0.93 / 1.18 stop.

## Related Pages
- [[bt-2026-11-18-insider-clusters]] - reviewed results page
- [[bt-2026-11-18-insider-clusters-preregistration]] - frozen plan, verified by hash
- [[bt-2026-11-17-earnings-drift]] - earnings-drift results (stop rule)
- [[bt-2026-11-17-earnings-drift-preregistration]] - its frozen plan, verified by hash
- [[quant-2026-11-17-alloc-search-review]] - previous holdout review
- [[scan-confidence]] - earlier Sharadar insider features, ~0 IC
- [[rulebook-2026-11-17]] - current plan (SPY buy-and-hold TR)

---

*Last compiled: 2026-11-18*
