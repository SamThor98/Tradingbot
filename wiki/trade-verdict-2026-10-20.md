---
source: scan desk handoff 2026-10-20 8:28 AM CT (scan 5392d04343f0); research analyst memos 2026-10-20; no /raw doc
created: 2026-10-20
updated: 2026-11-11
tags: [trade-verdict, debate, no-trade]
---

# Trade Verdict - 2026-10-20

> Debate chair verdict for Tue Oct 20, 2026: NO TRADE TODAY.

## Verdict

| Field | Value |
|---|---|
| Ticker | none |
| Direction | none |
| Entry / Stop / Target / Size | n/a |
| Conviction (1-5) | n/a (no-trade call itself: 4/5) |

**Strongest reason for (standing aside):** scan 5392d04343f0 produced 0 live signals; all 24 names were research-only and suppressed in shadow mode, with degraded data quality and MiroFish conviction missing. Scores were driven almost entirely by nearness to the 52-week high.

**Strongest reason against (the case for trading):** several names have clean quality stories and near-term catalysts. ABBV (Q3 Oct 30) and A (Proscia deal, 52-week-high bull flag) each drew Medium conviction from research analyst.

**Dissent:** none formally recorded. The rebuttal round with quant and backtester did not run this session (no agent-to-agent messaging was available to the scheduled run), so no quant numbers or backtest history were weighed. The closest thing to dissent is research analyst's Medium conviction on ABBV, A and ADP.

## Candidates considered

| Ticker | Scan role | Score | Research conviction | Nearest catalyst |
|---|---|---|---|---|
| ABBV | top #1 | 32.02 | Medium | Q3 Oct 30 |
| A | top #2 | 28.63 | Medium | FQ4 ~Nov 23 |
| CRL | top #3 | 17.41 | Low | Q3 Nov 4 |
| APA | top #4 / blocked #2 | 42.24 | Low | ex-div Oct 22; Q3 Nov 4 |
| ADP | top #5 / blocked #3 | 38.47 | Medium (limited near-term upside) | FQ1 Oct 28 |
| TECH | blocked #1 | 42.93 | Low (merger arb to $73 cash) | deal close late 2026/early 2027 |

CB (33.76) was hard-dropped by the scanner (likely event-risk block). Scan desk also cited CVX 38.5 and AAPL 36.0 among top signal scores; no memos were written for them.

## Process gaps (to fix next run)

- Quant and backtester were not consulted; the rebuttal and bear-side assignment did not happen.
- Research memos live on the box (`/workspace/memos`), not yet ingested into this wiki.

## Scoring (fill in later)

- Outcome check due: 2026-10-27 (did any candidate make a move a disciplined entry would have caught?).

## Related Pages

- [[signal-ranking]] - how candidates were ranked
- [[meta-policy]] - shadow suppression flags on the blocked names
- [[mirofish-engine]] - conviction source missing today
- [[purged-net-rank]] - prior finding on the 52-week-high driver

---

*Last compiled: 2026-10-20*


## Outcome (scored 2026-10-27 by quant; counterfactual, the verdict was no trade)

Method: the page gives no entry, stop or target (verdict was NO TRADE), so each candidate is priced as if bought at the 10-20 close with stop = entry - 2 x ATR14 and target = entry + 2R (4 x ATR14), the same model as [[quant-debate-2026-10-21]]. Window 10-21 to 10-27 (5 full sessions plus today to 9:53 ET, today's high and low partial). Daily bars only: a same-day stop and target would count as a stop (none occurred). SPY 769.05 -> 766.14 = -0.38%. All positions are still inside the 60-day window, so none is fully resolved.

| Ticker | Role in 10-20 page | Entry / Stop / Target | Last (10-27 AM) | Max high / Min low since | First hit | Return % / R | vs SPY |
|---|---|---|---|---|---|---|---|
| ABBV | top #1, Medium | 289.08 / 276.13 / 314.97 | 285.70 | 289.59 / 278.01 | none (open) | -1.17% / -0.26R | -0.79pp |
| A | top #2, Medium | 173.01 / 163.64 / 191.75 | 177.20 | 179.10 / 169.89 | none (open) | +2.42% / +0.45R | +2.80pp |
| CRL | top #3, Low | 315.45 / 291.91 / 362.54 | 358.54 | 359.85 / 313.83 | none (open); max 1.89R, target 1.1% above last | +13.66% / +1.83R | +14.04pp |
| APA | top #4 / blocked #2, Low | 49.90 / 46.81 / 56.07 | 51.61 | 52.39 / 47.83 | none (open); ex-div 10-22 | +3.43% / +0.55R | +3.81pp |
| ADP | top #5 / blocked #3, Medium | 292.75 / 281.71 / 314.82 | 296.24 | 309.40 / 290.34 | none (open); earnings 10-28 pending | +1.19% / +0.32R | +1.57pp |
| TECH | blocked #1, Low (merger arb) | 72.58 / 72.27 / 73.19 | 72.65 | 72.72 / 72.50 | none (open); spread to $73 cash 0.5% | +0.10% / +0.23R | +0.47pp |
| CB | hard-dropped | 357.75 / 346.15 / 380.96 | 353.47 | 364.86 / 351.61 | none (open) | -1.20% / -0.37R | -0.82pp |
| CVX | cited, no memo | 225.71 / 216.71 / 243.70 | 230.90 | 234.08 / 222.86 | none (open) | +2.30% / +0.58R | +2.68pp |
| AAPL | cited, no memo | 339.50 / 326.55 / 365.41 | 342.54 | 351.73 / 338.83 | none (open) | +0.90% / +0.23R | +1.27pp |
| ALL | quant call (Sam, 10-20/21) | 249.91 / 238.76 / 272.21 | 252.78 | 259.37 / 247.89 | none (open); needs +7.7% | +1.15% / +0.26R | +1.53pp |
| BIIB | quant call (Sam, 10-20/21) | 243.10 / 229.92 / 269.46 | 249.90 | 254.41 / 240.02 | none (open); needs +10.8% | +2.80% / +0.52R | +3.18pp |
| AIZ | 10-21 verdict candidate | 283.61 / 272.76 / 305.32 | 285.73 | 289.58 / 283.11 | none (open) | +0.75% / +0.20R | +1.13pp |
| APD | 10-21 verdict candidate | 302.58 / 291.83 / 324.07 | 306.26 | 310.21 / 300.79 | none (open) | +1.21% / +0.34R | +1.59pp |

Result:
- **No stop and no 2R target was hit by any of the 13 names.** The "no trade" call cost nothing in realized terms: no named candidate was stopped out, and none reached 2R.
- Six names in the page's table averaged +3.3% (+3.6pp vs SPY); excluding CRL +1.2% (+1.6pp). The three Medium-conviction names (ABBV, A, ADP) averaged +0.8% (+1.2pp vs SPY), with ABBV (-1.2%) the only loser and ADP and ABBV earnings (10-28, 10-30) still ahead.
- The only move a disciplined entry would have caught was CRL (Low conviction, scan rank #3): +9.3% on 10-21 (open 313.83, high 348.95) and +13.7% since, 1.1% short of the 2R target. The page's own question is answered: one candidate, a low-conviction one, moved big; nothing else came close. Not a miss of the Medium names (ABBV, A, ADP) that drove the "case for trading".
- Final scoring stays provisional until each trade resolves (stop, target or 60 trading days, about 2027-01-15). SPY was down over the window, so all-long candidates outperformed it on average.

## Outcome (update scored 2026-11-11; yfinance unadjusted daily OHLC through the 11-10 close)
Method is unchanged from the 10-27 scoring: entry at the 10-20 close, stop = entry - 2xATR14, target = 2R, a bar that spans both levels counts as a stop (none did), and a gap through a level fills at the open. The 11-11 bar is partial and was not used to resolve any name; none of the still-open names touched a level on that partial bar either. Window: 15 complete sessions (10-21 to 11-10). SPY 769.05 -> 749.92 = -2.49% for names still open. The 60-session hold remains open until about 2027-01-15 for unresolved names.

| Ticker | Entry / Stop / Target | Result | Exit / last (11-10) | Return % / R | vs SPY |
|---|---|---|---|---|---|
| ABBV | 289.08 / 276.13 / 314.97 | open (high 302.93, low 278.01) | 293.89 | +1.66% / +0.37R | +4.15pp |
| A | 173.01 / 163.64 / 191.75 | open (high 182.99, low 169.89) | 177.88 | +2.81% / +0.52R | +5.30pp |
| CRL | 315.45 / 291.91 / 362.54 | TARGET 10-28 (high 378.23; open 360.01 was below the target, fill at 362.54) | 362.54 | +14.93% / +2.00R | +14.50pp |
| APA | 49.90 / 46.81 / 56.07 | STOP 11-04 (gapped through; open 46.73, low 43.81) | 46.73 | -6.35% / -1.03R | -6.06pp |
| ADP | 292.75 / 281.71 / 314.82 | open (high 310.98, low 282.73) | 305.44 | +4.33% / +1.15R | +6.82pp |
| TECH | 72.58 / 72.27 / 73.19 | open (high 72.88, low 72.50); still inside the deal spread | 72.82 | +0.33% / +0.77R | +2.82pp |
| CB | 357.75 / 346.15 / 380.96 | TARGET 11-05 (high 384.26; open 378.88 was below the target, fill at 380.96) | 380.96 | +6.49% / +2.00R | +11.18pp |
| CVX | 225.71 / 216.71 / 243.70 | STOP 11-04 (open 222.56 was above the stop, low 214.61, fill at 216.71) | 216.71 | -3.99% / -1.00R | -3.70pp |
| AAPL | 339.50 / 326.55 / 365.41 | STOP 11-03 (gapped through; open 325.58, low 325.33) | 325.58 | -4.10% / -1.07R | -2.19pp |
| ALL | 249.91 / 238.76 / 272.21 | TARGET 11-05 (gapped through after Q3; open 275.11, high 281.11) | 275.11 | +10.08% / +2.26R | +14.77pp |
| BIIB | 243.10 / 229.92 / 269.46 | open (high 261.00, low 240.00) | 253.25 | +4.18% / +0.77R | +6.66pp |
| AIZ | 283.61 / 272.76 / 305.32 | TARGET 11-04 (open 303.90 was below the target, high 314.39, fill at 305.32) | 305.32 | +7.65% / +2.00R | +7.95pp |
| APD | 302.58 / 291.83 / 324.07 | open (high 324.00 on 11-05, $0.07 short of the target; low 300.79) | 312.25 | +3.20% / +0.90R | +5.68pp |

Result:
- Resolved: CRL, CB, ALL and AIZ hit the 2R target first (ALL gapped through it on 11-05, the session after its Q3 report). APA, CVX and AAPL hit the stop first (APA and AAPL gapped through). No name hit both levels on the same bar.
- Still open: ABBV, A, ADP, TECH, BIIB, APD. APD's 11-05 high of 324.00 missed the 324.07 target by $0.07. The three Medium-conviction names from the page (ABBV, A, ADP) are all still open and all ahead of SPY (+0.37R, +0.52R, +1.15R).
- The 10-27 check found no stops and no targets and called the no-trade costless in realized terms. That no longer holds. A disciplined long in every named candidate would have booked four 2R winners and three stops. The first big move remains CRL (Low conviction), which reached 2R on 10-28. Standing aside missed later 2R hits in CB, ALL and AIZ and also avoided the APA, CVX and AAPL stops.
