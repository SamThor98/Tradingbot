---
source: experiments/backtester/insider_2026_11_18/
created: 2026-11-18
updated: 2026-11-18
title: "Backtest 2026-11-18: insider open-market buy clusters (SEC Form 4) pre-registration"
type: backtest
tags: [backtest, insider, form-4, sec, event-study, pre-registration, holdout]
---
# Insider buying clusters pre-registration (2026-11-18)

> ~~Frozen 2026-11-18 00:13:51 Central Standard Time~~ **`preregistration.json` written 2026-11-18 00:12:36 CST**; 00:13:52 is this wiki page's time. Frozen before any 2015-21 or 2022+ return was computed. Config `preregistration.json` sha256 `b63714facbca7c994d7392dbd62025020d8b29a3d804ae8de430659077082380`; script `insider.py` sha256 `66ca8a902adb80096e07ec760b375e233d0572d4d5ca1ed2a629bdd277ee523a`. Trial count 316 + 10 = **326**.
> Data: free SEC pull authorized by Sam 2026-11-17 23:59 CT ("Just go and figure it out... Don't ask fit my permission"). See `FETCH_LOG.md`. No app, config, order or execution code touched.

Related: [[quant-2026-11-18-insider-clusters-review]], [[scan-confidence]] (prior insider test: Sharadar Form 4 net-buying features had ~0 IC in the large-cap rank model; that was a feature test, this is the event/cluster version), [[bt-2026-11-17-earnings-drift-preregistration]] (same exit and book harness), [[bt-2026-11-17-edge-search]], [[rulebook-2026-11-17]] (default: SPY buy-and-hold TR).

## Hypothesis
When two or more officers/directors buy stock on the open market within 30 days, or a CEO/CFO buys at least $100k, the stock beats SPY and its sector over the next 1-8 weeks. The signal is dated by the **filing date** (when the Form 4 became public), never the trade date.

## Data
- SEC DERA Insider Transactions Data Sets, 51 quarterly zips 2014q1..2026q3 (filings to 2026-09-30). Form 4 originals only (4/A and Form 5 excluded). Non-derivative code **P**, acquired **A**, value = shares x price > 0, trade date within 60 days before filing, filer is a Director or Officer (pure 10% owners excluded). Joint filers count once.
- 2,331,051 Form 4 submissions; 366,688 P/A rows after de-dup; 260,795 after filters (all tickers).
- Mapped to the clean Schwab cache: **34,058 of 260,795 rows (13.1%)**, 1,390 of 8,145 issuers. 225,764 rows have no cached prices; 973 dropped by the ticker-reuse (CIK) guard; 33 price outliers dropped. Final: 34,025 rows, 23,150 filings, 1,392 tickers, 5,038 CEO/CFO filings. Median filing lag 1 day (p90 4).
- **Survivorship (flag):** the cache is today's large/mid-cap names. Quote coverage as row and issuer counts, not dollar totals: 87% of insider-buy rows are lost (34,058 of 260,795 mapped; 1,390 of 8,145 issuers), mostly small caps and delisted names. After the run, about 81% of C2_100 clusters were also unmapped (14,823 clusters, 2,810 mapped), so small caps are untested. That's also where the academic insider effect is strongest, so this test is of the large-cap slice only and can't be corrected without new price data. Do not use `data_stats.json` `value_total_usd` (~$517T): that figure is a unit error in unmapped rows.

## Timing (no lookahead)
Signal session = first session strictly after the filing date (acceptance time is not in the data set, so after-hours filings are covered). Filters use that session's close. Entry = next session's open. Cluster windows use filing dates only.

## Variants (10)
| id | event | trend | exit |
|---|---|---|---|
| V01_C2_100_none_SO | C2_100 | none | SO |
| V02_C2_100_none_H40 | C2_100 | none | H40 |
| V03_C2_100_T200_SO | C2_100 | T200 | SO |
| V04_C2_100_T200_H40 | C2_100 | T200 | H40 |
| V05_C3_100_none_SO | C3_100 | none | SO |
| V06_C3_100_none_H40 | C3_100 | none | H40 |
| V07_C2_500_none_SO | C2_500 | none | SO |
| V08_C2_500_none_H40 | C2_500 | none | H40 |
| V09_EX100_none_SO | EX100 | none | SO |
| V10_EX100_none_H40 | EX100 | none | H40 |

- **C2_100**: >= 2 distinct officer/director filers in a 30-day filing window, >= $100k total. Base academic cluster.
- **C3_100**: >= 3 filers. Stronger consensus.
- **C2_500**: >= 2 filers, >= $500k. Conviction by dollars.
- **EX100**: one CEO/CFO filing >= $100k. Most-informed insider.
- **T200** (close > SMA200), tested on the base only: insiders often buy after drops, so a trend filter may cut the edge.
- **SO**: Sam's scale-out (2xATR stop, half at 2R, 3xATR trail, 40 sessions; `edge.py` code verbatim). **H40**: plain 40-session hold.
- 30-day cooldown per ticker per definition. $ as share of market value skipped (no shares-outstanding data on disk).
- Liquidity: 20-session **median** dollar volume >= $5M at signal; 252 bars of history.

## Book and costs
10 slots x 10% equity. Same-day admission: most dollars bought first, then ticker. Idle cash earns BIL (change from `edge.py`; a no-BIL book is also reported). Random-admission percentiles: 200 shuffles per variant, 1,000 for finalists, seed 20261118. Costs 0.34% round trip, plus 0.10% and 0.60% sensitivities and a tiered rule (0.60% when median $ volume < $20M).

## Pooled event study (relative evidence)
Excess return from entry open over 5/20/40 sessions vs SPY and vs the mapped sector ETF (sector map covers only ~280 tickers, so the sector n is smaller). Week-cluster bootstrap CI, shrunk mean = mean x n/(n+10). Five event sets: C2_100, C2_100+T200, C3_100, C2_500, EX100.

**Stop rule:** if every event set has IS 20-day excess vs SPY <= 0 with a 95% CI upper bound below +0.5%, the idea is dead: no book, no holdout.

## Gates
- **IS 2015-21** (prices cut at 2021-12-31, filings after 2021 dropped): family walk-forward (fold 1 best late_bull -> vol_chop; fold 2 best mean of both -> crash_recovery) PF mean >= 1.20 and worst >= 1.00; variant 3-era PF mean >= 1.20, worst >= 1.00 net 0.34%; IS book Sortino > SPY TR IS (~1.21); n >= 30 per era. Up to 2 finalists by IS Sortino, frozen with sha256. Holm on IS Sortino is reported, not required.
- **Holdout 2022-01-03..last bar, once** (bear_rates, recent_current): PF mean >= 1.20, worst era >= 1.00, book Sortino > SPY TR, one-sided circular week-block bootstrap p (5- and 20-session blocks) < 0.05 after Holm across finalists, and deflated Sharpe on the daily edge over SPY TR reported at N = 326. The script refuses a second run. **Future preregs add a gate leg: the bootstrap 2.5% lower bound on the Sortino edge must be above 0** (omitted here).

## Smoke test (disclosed)
Before freezing, the code ran once on **2014 warm-up data only** (Mar-Dec 2014, outside both IS and holdout) to check it end to end. Nothing was changed after that run. 2014 pooled 20-day excess vs SPY was negative for all five sets (n 22-57).

## Correction after quant review (2026-11-18 00:42 CST)

From [[quant-2026-11-18-insider-clusters-review]]. The JSON-vs-wiki freeze times and the missing bootstrap-LB gate are the only changes to this frozen plan's wording. Holdout facts below are recorded after the run, not retrofitted into the gates.

- **Freeze time:** `preregistration.json` was written at 00:12:36 CST. The original "00:13:51" line is this wiki page (file time 00:13:52), about 76 seconds later. The order still holds.
- The later in-sample result for the finalist should be quoted together: raw p 0.44, Holm 1.0, deflated Sharpe 0.002 (not significant in-sample). That was not a prereg requirement.
- **Future holdout gates** add a leg: the bootstrap 2.5% lower bound on the Sortino edge must be above 0. This prereg omitted it.
- The holdout price-quality screen dropped KDP, SLVM, and TPL (×2). Including them is worse (PF mean 0.89, Sortino 0.21).
- Coverage on this page uses row and issuer counts. Do not use the $517T `value_total_usd` in `data_stats.json` (unit errors). About 81% of C2_100 clusters were unmapped, so small caps are untested.

## Related Pages
- [[bt-2026-11-18-insider-clusters]] - results (FAIL)
- [[quant-2026-11-18-insider-clusters-review]] - quant review
- [[scan-confidence]] - earlier Sharadar insider features, ~0 IC
- [[rulebook-2026-11-17]] - current plan (SPY buy-and-hold TR)
