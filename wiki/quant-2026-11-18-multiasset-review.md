---
source: n/a (quant agent independent review; experiments/backtester/multiasset_2026_11_18/ (ma.py sha256 4e539225...637880); read-only Python/PowerShell on DESKTOP-B7O4H9H; independent rebuild on the quant box (/workspace/multiasset_audit: qeng.py, main.py, diag.py) from yfinance auto-adjusted OHLC for SPY, EFA, EEM, IEF, TLT, GLD, DBC, BIL, SHY; nothing written on the PC except this page and its index line)
created: 2026-11-18
updated: 2026-11-18
title: "Quant review 2026-11-18: multi-asset diversification + trend (7 rules), V1 60/40 holdout"
type: review
tags: [quant, review, allocation, multi-asset, trend, risk-parity, dual-momentum, holdout, pre-registration, bootstrap, sortino, deflated-sharpe, spy, t-bills, bonds]
---

# Quant review: multi-asset diversification + trend, V1 60/40 holdout (2026-11-18)

> **Verdict: FAIL is correct. Freeze order clean, rebuild exact, benchmark fair.** My own engine on independently pulled yfinance adjusted prices reproduces every train figure for all 7 rules and the V1 holdout to the 3rd-4th decimal: V1 2022+ CAGR 5.82%, Sortino 0.814, MDD -20.9% (stress 0.807) vs SPY TR 0.974 and the 60/40 SPY/BIL mix 1.176. P(V1 Sortino > mix) 0.022 / 0.021 (1-wk / 4-wk blocks, 10k circular reps); P(> SPY) 0.185 / 0.180. **The equity-weight-matched mix is not biased against V1:** beta- and vol-matched mixes set from train (54% / 55% SPY) are even harder to beat (Sortino 1.24 / 1.22, P(V1 beats) 0.01). **The whole gap is IEF vs T-bills:** IEF returned -1.8%/yr in 2022+ vs BIL +3.9%/yr; 0.4 x 5.6 pts = 2.3 pts/yr, which matches the 2.4-pt CAGR gap. The stock-bond correlation flipped from -0.37 (train, monthly) to +0.54. The trend books (V4/V5/V7) are real drawdown overlays in 2008 but not edge. SPY buy-and-hold TR stays the default.

Reviewed: [[bt-2026-11-18-multiasset]], [[bt-2026-11-18-multiasset-preregistration]]. Context: [[quant-2026-11-17-alloc-search-review]], [[bt-2026-11-17-alloc-search]], [[rulebook-2026-11-17]].

## 1. Freeze order: PASS
- SHA-256 values match: `preregistration.json` 113bfa92...8683, `frozen_V1_6040.json` 20286324...81e0, `finalists_manifest.json` 9a7f8f37...c22e, `sanity_results.json` bb7f2f75...7786 (hashed inside the prereg). `ma.py` 4e539225...637880 is the script hash recorded in the prereg; every non-sanity mode asserts it, and the train, holdout and diag logs all print the same prereg hash.
- Order by run clock (CST): fetch 00:20:37-41, sanity 00:23:51, prereg 00:25:06, train 00:25:15-16, freeze 00:25:16, holdout 00:25:28-29, diag 00:25:30-31. exFAT creation times (10 ms resolution) agree: prereg 00:25:06.44, frozen file and manifest 00:25:16.48, holdout log 00:25:28.77, diag log 00:25:30.70. All mtimes are even seconds (2-s rounding up), which explains "freeze 00:25:18".
- Each log has exactly one start line. Every `.err` file is empty. ma.py refuses to run train, holdout or diag if its results file already exists, if the manifest or frozen file hash changed, or if there are no finalists. So there were no reruns.
- The prereg fixes the selection rule (train Sortino > SPY TR 1.209 AND > its eqmatch mix; top 2 eligible), the matched-mix method, the gate (point beats on both benchmarks + Holm one-sided p < .05 vs each, worse of L=5/L=20) and the DSR at N = 333, all before any variant result existed.
- The only pre-prereg output touching 2022+ was the sanity run: SPY TR on 2022..11-16 (already known from prior pages) and BIL TR by calendar year. It computed no variant. No other outputs in the folder or under experiments/backtester after 00:00.
- The 2008 diagnostic cannot have fed selection. It ran at 00:25:30, after the holdout. It asserts the manifest already exists. It is reporting only.
- Caveat: `ma.py` has creation time 00:23:50.89 but mtime 00:23:36, so it was written elsewhere and copied in. Runs outside D: cannot be ruled out from the files. Soft contamination is unavoidable: 2022's joint stock-bond crash was common knowledge, and the prereg says so.

## 2. Matched-mix construction: FAIR (not biased against V1)
- Definition (ma.py `benches`): constant SPY/BIL mix at the variant's **average equity weight (SPY+EFA+EEM) over the same window**, rebalanced monthly at base cost. Vol-matched mix reported as info.
- Minor flaw: the holdout benchmark weight comes from holdout exposure (0.6015), not train. For a fixed 60/40 this is immaterial (train 0.601; mix Sortino 1.174 at 0.6015 vs 1.176 at 0.60). For dynamic rules (V4/V5/V7) it would use holdout information in the benchmark. Fix next time: set the weight from train, or match the variant's daily exposure path.
- Is equity weight the right exposure for 60/40 SPY/IEF? V1's total risky weight is 100% (40% carries 7-10y duration), so an equity-matched mix holds less total risk. But on risk measures V1 looked like *less* than 60% SPY in train (beta 0.54, vol ratio 0.55), so risk matching gives a *lower* SPY weight and a mix that is harder to beat:

| 2022-01-03..2026-11-17 | SPY w | CAGR | Sortino | MDD | P(V1 > mix) L5 / L20 | 95% CI dSortino (L5) |
|---|---|---|---|---|---|---|
| V1 60/40 SPY/IEF (base) | - | 5.82% | 0.814 | -20.9% | - | - |
| V1 stress cost | - | 5.77% | 0.807 | -20.9% | - | - |
| SPY TR | 100% | 10.76% | 0.974 | -24.5% | 0.185 / 0.180 | -0.51..+0.19 |
| Equity-matched mix (prereg gate) | 60.0% | 8.20% | 1.176 | -14.9% | 0.022 / 0.021 | -0.72..-0.009 |
| Beta-matched, train beta | 53.9% | 7.79% | 1.236 | -13.4% | 0.010 / 0.009 | -0.78..-0.07 |
| Vol-matched, train vol ratio | 55.3% | 7.88% | 1.222 | -13.7% | 0.012 / 0.012 | -0.77..-0.05 |
| Beta-matched, holdout beta (ex post) | 61.5% | 8.30% | 1.163 | -15.3% | - | - |
| Vol-matched, holdout vol (ex post, BT's info mix) | 64.1% | 8.47% | 1.142 | -15.9% | 0.034 / 0.030 | -0.68..+0.03 |

- Only the ex-post vol match (which uses V1's 2022+ vol, inflated by the bond crash) lets the CI touch zero. Every construction set from train data rejects V1 more strongly than the gate mix. The benchmark is fair; if anything, it is slightly generous to V1.
- **IEF vs BIL is the whole story.** V1 minus the 60/40 SPY/BIL mix is about 0.4 x (IEF - BIL).

| | IEF | BIL | Gap x 0.4 | V1 | 60/40 SPY/BIL | Monthly corr SPY-IEF |
|---|---|---|---|---|---|---|
| Train 2015-21 (cumulative) | +22.0% | +4.8% | bonds won | Sortino 1.47 | 1.24 | -0.37 |
| 2022 | -15.2% | +1.4% | -6.6 pts | -16.6% | -10.5% | +0.61 |
| 2023-01..2026-11 (cumulative) | +8.1% | +18.7% | -4.2 pts | Sortino 1.92 | 2.19 | +0.45 |
| 2022+ (annualized) | -1.76% | +3.88% | -2.3 pts/yr | CAGR 5.82% | 8.20% | +0.54 |

- 2022 accounts for the drawdown gap (-20.9% vs -14.9%), but V1 also loses to the mix after 2022: IEF trailed T-bills by about 10 pts in 2023-26, while bills paid 4-5%. V1 was selected because bonds beat cash in train, when yields were low and the stock-bond correlation was negative. The holdout is a different rate regime.

## 3. Independent rebuild: PASS (exact)
- Engine: my own simulator (`qeng.py`). It uses yfinance auto-adjusted Open/Close, where backtester uses raw Close + Dividends. Signals come from month-end closes and fill at the next open. Holdings drift between rebalances. BIL earns its full-day TR. Cost is 0.05% per unit of traded notional on non-BIL legs (= dWeight x cost/2 at 0.10% round trip); stress is 0.17%.
- SPY TR: train 14.84% / 1.208 / -33.7%; 2022..11-17 10.76% / 0.974 / -24.5%; to 11-16 0.9925 (BT 0.9927; cache 0.9927). BT's Yahoo train 1.2093 vs cache 1.2095 confirmed.
- Train 2015-21, all 7 rules (mine; BT identical to 2-3 decimals):

| Rule | CAGR | Sortino | MDD | Avg equity | Eq-matched mix Sortino | Eligible |
|---|---|---|---|---|---|---|
| V1 60/40 SPY/IEF | 10.31% | 1.468 | -18.9% | 60.1% | 1.244 | yes |
| V2 EW7 | 6.81% | 1.063 | -18.4% | 42.9% | 1.283 | no |
| V3 RP7 | 5.46% | 1.116 | -14.9% | 32.8% | 1.325 | no |
| V4 EW7 + SMA10 | 4.70% | 1.135 | -7.2% | 30.6% | 1.337 | no |
| V5 RP7 + SMA10 | 4.30% | 1.237 | -6.9% | 24.7% | 1.381 | no (beats SPY, not mix) |
| V6 dual momentum | 6.31% | 0.609 | -33.7% | 91.8% | 1.209 | no |
| V7 top-3 mom + SMA10 | 7.17% | 0.959 | -16.8% | 49.6% | 1.265 | no |

- Holdout V1 base 0.8135 (BT 0.8137), stress 0.8074 (0.8076), MDD -20.86% (-20.9%), mix at 0.6015 1.1744 (1.1746), ex-post vol mix 1.1418 (1.1420). Bootstrap reproduced with my own seed: P(> mix) 0.022 / 0.021 (BT 0.0225 / 0.0227), P(> SPY) 0.185 / 0.180 (BT 0.184 / 0.175).
- Lookahead: none. Targets use row d-1 (month-end close) and trade at the open of day d. vol60 uses log TR through the decision close. SMA10 and momentum use month-end TR values through the decision month.
- 2008 diagnostic reproduced. DBC starts 2006-02-06, so the first month-end with 10-month SMA and 12-month momentum for all 7 is 2007-02-28. BIL starts 2007-05-30, before the 2007-07 window. The only proxy is SHY for dual momentum's 12-month cash return before 2008-05-30 (11 month-ends). GFC window (2007-10..2009-12) MDD: V4 -6.6%, V5 -7.1%, V7 -15.9%, SPY -55.2%, all matching BT's table. 2007-07..2014: V4 -9.7%, V5 -7.6%, V7 -15.9%.

## 4. Verdict: FAIL (correct)
- Book gate vs SPY: point FAIL (0.814 < 0.974). p = 0.82 (one finalist, so Holm = raw p). Bootstrap LB -0.51 < 0.
- vs exposure-matched mix: point FAIL (0.814 < 1.176), P(beats) 0.02, and the whole 95% CI is below 0. That is significantly *worse*, not just unproven.
- Deflated Sharpe of daily excess vs SPY at N = 333: 0.002 with BT's SR0. Even with SR0 = 0 it is 0.05, because V1's excess Sharpe is negative (-0.047 daily). Multiple testing is moot when the point estimate loses.
- Stress cost changes nothing (V1 turnover is about 0.26x/yr).

## Trend books as drawdown overlays (fair note)
Common window 2007-07-02..2026-11-17. Trend books can't start earlier: DBC and BIL history. Rows marked 2022+ are post hoc. The holdout is spent, so they are not a test.

| Book | CAGR | Sortino | MDD | Avg equity | Same-exposure mix Sortino / MDD | 2015-21 vs mix | 2022+ vs mix (post hoc) |
|---|---|---|---|---|---|---|---|
| SPY TR | 10.5% | 0.86 | -55.2% | 100% | - | - | - |
| V4 EW7 + SMA10 | 5.2% | 1.05 | -9.7% | 30% | 1.09 / -19.1% | 1.14 vs 1.34 | 1.35 vs 1.68 |
| V5 RP7 + SMA10 | 5.0% | 1.21 | -7.6% | 24% | 1.17 / -15.3% | 1.24 vs 1.38 | 1.25 vs 1.87 |
| V7 top-3 + SMA10 | 9.0% | 1.05 | -16.8% | 50% | 0.95 / -31.2% | 0.96 vs 1.26 | 1.18 vs 1.25 |
| VT20_10 (SPY/BIL) | 8.1% | 1.03 | -23.9% | ~72% | - | lost (see alloc review) | 1.26 |
| SMA200 timed SPY | 8.2% | 1.00 | -21.1% | - | - | - | 0.91 |

- Per unit of exposure, the trend books cut drawdown roughly in half versus a same-exposure SPY/BIL mix, and they beat VT20_10 (-23.9% here, -26.7% over 1993-2026) and SMA200 (-21.1% here, -24.7% over 1993-2026) on drawdown. But they lost to their own mix on Sortino in 2015-21 and again in 2022+. Their 2007-26 Sortino edge (V5 +0.04, V7 +0.10) comes almost entirely from 2008.
- Cost: V4/V5 give up about 5.5 pts/yr of CAGR vs SPY. That is mostly the 24-30% equity weight, not the filter. V7 gives up about 1.5 pts/yr but has the highest turnover (BT's one-sided 3.0x/yr).
- Evidence depth: the trend books have one deep crisis (2008) plus 2022. VT20_10 and SMA200 have 1993+ history, including 2000-02. If Sam wants insurance, these are options, not edges. BT's "only candidate the data supports is V5" overstates it.

## Errors in backtester's numbers and wording
1. "Swapping bonds for T-bills is the cheaper way to cut drawdown" draws a rule from one regime. In train, IEF beat BIL by 17 pts and V1 beat the T-bill mix. Holding 60% SPY plus bills is just de-risking, not an edge. Phrase it as "in 2022+ bonds were worse than cash."
2. "The only candidate the data supports is V5_RP7_TF" is too strong. V5 failed train vs its mix (1.24 vs 1.38) and loses post hoc in 2022+ (1.25 vs 1.87). Its edge is low exposure plus the 2008 exit. VT20_10 and SMA200 have longer evidence.
3. The matched-mix weight is set on "the same window", so the holdout weight is holdout-realized. Immaterial for V1; fix it for dynamic rules.
4. "Freeze 00:25:18" (relayed message) is the 2-s-rounded mtime. The run-clock freeze is 00:25:16 (creation 00:25:16.48). The wiki timeline is correct.
5. Correct as stated: all hashes, the timeline, one-shot holdout, train table (7 rules), holdout table, P(> mix) 0.022/0.023, P(> SPY) 0.18/0.17, Holm 0.83/0.98, DSR 0.002, train DSR max 0.004, the 2008 tables, the SHY proxy note, SPY 1.2093 vs 1.2095, the 0.974-vs-0.99 date note, and cumulative N = 333.

## Related Pages
- [[bt-2026-11-18-multiasset]] - reviewed results page
- [[bt-2026-11-18-multiasset-preregistration]] - frozen plan, verified by hash
- [[quant-2026-11-17-alloc-search-review]] - VT20_10 review; exposure-matched benchmark lesson
- [[bt-2026-11-17-alloc-search]] - SPY/BIL and vol-target search
- [[rulebook-2026-11-17]] - current plan (SPY buy-and-hold TR, unchanged)

---

*Last compiled: 2026-11-18*
