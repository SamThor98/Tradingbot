---
source: n/a (quant agent analysis; jolpica Ergast API 2026 rounds 1-20 + Las Vegas 2023-25; OpenF1 Las Vegas 2026 FP1/FP2 + 2023-25 race control; Kalshi public markets KXF1RACE/KXF1POLE/KXF1RACEPODIUM-LASV26; Sportsbet win odds; NWS PFM; Polymarket SC via windailysports; all fetched 2026-11-20 14:45-14:55 CT)
created: 2026-11-20
updated: 2026-11-22
tags: [quant, f1, las-vegas-gp, monte-carlo, plackett-luce, kalshi, predictions, prediction-markets]
---

# Quant log 2026-11-20: Las Vegas GP Monte Carlo

> Base blend (50% market, 50% 2026 form + FP2 + Vegas history), 200,000 sims, seed 20261121: Verstappen win 23.4% (model band 14.0%-35.7%) vs Kalshi 40c ask, so the sim says the held Verstappen-win YES is overpriced by about 17 pts. Pole: Antonelli 18.0% vs 23c (rich), Piastri 2.7% vs 2c (fair to slightly cheap), Hadjar 2.0% vs 3c (slightly rich). Most likely podium set: Verstappen/Russell/Antonelli (5.1%); the exact order is a coin-flip among their permutations (~1% each).

Requested by Sam via Grok Bot (070eba4e). Qualifying Fri 11-20 10 PM CT, race Sat 11-21 10 PM CT. No orders placed or touched. Scripts on the box: `/workspace/f1_lv/` (`model.py`, `run.py`, `cv.py`, `calib_w.py`, `page.py`; output `results.json`, `run_out.txt`).

## Data (all fetched 2026-11-20, CT)
- **2026 results and qualifying, rounds 1-20:** jolpica `https://api.jolpi.ca/ergast/f1/2026/<round>/results.json` and `/qualifying.json`, 14:46-14:47. 440 race starts, 88 non-finishes (80 retired, 8 DNS): field DNF rate 20.8%. Winner started from pole 14/20 and from the front row 18/20.
- **Las Vegas 2023-25 results and qualifying:** jolpica `/<year>/circuits/vegas/results.json`, `/qualifying.json`, 14:45.
- **Vegas 2026 practice:** OpenF1 meeting 1300. FP1 (session 11413) was wet with no timed laps, so it's unusable. FP2 (11414) `session_result`, 14:47: wet to drying track, track 12-14 C, red flag at 20:49 local. Russell P1 1:47.272, Gasly +0.071, Leclerc +0.333 ... Verstappen P13 (+2.869, 9 laps). Used at half the weight of one race. FP3 (Fri 6:30 PM CT) had not run yet.
- **Vegas safety cars:** OpenF1 race_control. 2023: VSC + 2 SC. 2024: none. 2025: 2 VSC. So 2 of 3 races had an SC/VSC. Polymarket "safety car" Yes was 57% (windailysports.com, 14:50). Base P(SC/VSC) = 0.60.
- **Market:** Kalshi public API `https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXF1RACE|KXF1POLE|KXF1RACEPODIUM`, 14:46. Win overround 1.110, pole 1.055. De-vig: proportional on the bid/ask mids (Shin gives within 1.7 pts; z = 0.007). Cross-check: Sportsbet decimal win odds (sportsbet.com.au, published 2026-11-20, read 14:50 via search), overround 1.346, proportional de-vig.
- **Pinnacle:** not obtained (no public page or search result). Kalshi is used as the market prior instead.
- **Weather:** NWS Las Vegas PFM issued 2:00 AM PST 11-20: 0% PoP Fri night and Sat night, so dry quali and race are assumed. (FP1/FP2 rain came from Thursday's system.)

## Model
1. **Form strengths** (Plackett-Luce, weighted MLE, ridge 0.3, race half-life 8 rounds):
   - Quali log-strength q comes from the full 2026 quali orders.
   - Race log-strength r comes from the classified-finisher order, utility r_i - beta x ln(grid), fit on the top-3 stages (K=3) only.
   - H=8 and K=3 were chosen by rolling out-of-sample log-loss over rounds 6-20 (`cv.py`). Pole logL -2.12 vs uniform -3.09. Winner given grid: logL -1.19 (K=3) vs -1.55 (full PL).
   - beta = 1.53.
   - The "+FP2 + Vegas" variant adds FP2 as a ranking at weight 0.5 and each 2023-25 Vegas quali/race at weight 0.25 (lightly weighted because of the 2026 regs reset).
2. **Market strengths:**
   - q_mkt is calibrated so the simulated pole probabilities equal Kalshi de-vigged pole.
   - r_mkt is calibrated (12 damped iterations) so the simulated win probabilities equal Kalshi de-vigged win, using the market grid.
3. **Weekend shock:** a shared driver-weekend shock z ~ N(0, 1.2) is added to both quali and race utilities, and the Gumbel noise is scaled down to keep total variance fixed. sd = 1.2 was calibrated (`calib_w.py`) so the form sim reproduces 2026's win-from-pole 14/20 (sim 0.72) and front-row 18/20 (sim 0.90). Without it the sim gave 0.40 / 0.58, far too little grid lock.
4. **Race:**
   - Grid from the simulated quali (grid uncertainty included).
   - Finishing order = sort(r + z - beta ln grid + noise).
   - Noise x1.15 in SC/VSC races and x0.92 in green races, with P(SC) = 0.60 (an assumption: an SC compresses gaps and reshuffles the order).
   - Per-driver DNF = (2026 DNFs + 8 x field rate) / (starts + 8), shrunk to the field rate. Range 0.10 (Antonelli, Hamilton, Lawson) to 0.52 (Stroll).
5. **Scenarios (model-uncertainty band = min-max across all six):**
   - A, market only.
   - B, 2026 form only.
   - C, form + FP2 + Vegas.
   - **D, BASE: 50/50 log-linear blend of A and C.**
   - E, high chaos: blend with quali noise x1.2, race noise x1.3, DNF x1.3, P(SC) 0.85, lap-1 N(0, 0.5) shock, weekend sd 0.8.
   - F, blend with a recent-heavy half-life of 3 rounds.
6. **Sims:** BASE 200,000; the others 100,000 each. Seed 20261121. numpy PCG64. The MC SE at p = 0.2 is 0.09 pt (base), so the model band dominates.

## Forecast (BASE D, top 10 by P(win))
| Driver | P pole | P win | P podium | P top 6 | Win band (A-F) | Pole band | P(DNF) | Kalshi win mid (c) / de-vig | Sportsbet de-vig | Kalshi pole mid / de-vig | Kalshi podium mid (c) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Verstappen | 17.7% | 23.4% | 52.8% | 70.5% | 14.0%-35.7% | 7.4%-31.9% | 0.20 | 39.5 / 35.6% | 31.6% | 33.5 / 31.8% | 71.5 |
| Russell | 20.4% | 17.6% | 42.6% | 64.0% | 13.8%-17.6% | 15.8%-22.5% | 0.17 | 19.5 / 17.6% | 16.5% | 16.5 / 15.6% | 58.0 |
| Antonelli | 18.0% | 17.4% | 44.1% | 67.8% | 14.6%-18.4% | 12.8%-21.1% | 0.10 | 16.5 / 14.9% | 17.3% | 22.5 / 21.3% | 59.5 |
| Norris | 12.5% | 12.1% | 34.6% | 57.1% | 10.3%-13.0% | 10.6%-12.9% | 0.20 | 14.5 / 13.1% | 14.3% | 11.5 / 10.9% | 52.5 |
| Leclerc | 11.4% | 8.9% | 27.4% | 49.8% | 5.0%-13.8% | 5.3%-19.8% | 0.17 | 5.5 / 5.0% | 5.3% | 5.5 / 5.2% | 21.0 |
| Hamilton | 8.5% | 7.9% | 25.7% | 50.2% | 5.1%-12.6% | 5.4%-14.8% | 0.10 | 5.5 / 5.0% | 5.3% | 5.5 / 5.2% | 23.0 |
| Piastri | 2.7% | 2.6% | 11.6% | 29.6% | 1.4%-4.5% | 1.0%-5.8% | 0.17 | 1.5 / 1.4% | 1.5% | 1.0 / 0.9% | 5.5 |
| Hadjar | 2.0% | 2.2% | 10.4% | 27.8% | 1.4%-3.2% | 0.9%-3.0% | 0.15 | 1.5 / 1.4% | 5.3% | 2.5 / 2.4% | 21.0 |
| Lindblad | 1.0% | 1.0% | 5.4% | 17.2% | 0.5%-1.8% | 0.6%-2.0% | 0.13 | 0.5 / 0.5% | 0.2% | 0.5 / 0.5% | 2.0 |
| Gasly | 0.9% | 0.9% | 5.0% | 15.8% | 0.4%-1.4% | 0.4%-1.9% | 0.13 | 0.5 / 0.5% | 0.8% | 0.5 / 0.5% | 1.5 |

By scenario (pole / win / podium, %):

| Driver | A_market | B_form2026 | C_form+FP2+vegas | D_blend_BASE | E_highchaos | F_recent_H3_blend |
|---|---|---|---|---|---|---|
| Verstappen | 31.9 / 35.7 / 64 | 7.5 / 14.0 / 39 | 7.4 / 14.0 / 38 | 17.7 / 23.4 / 53 | 14.5 / 24.5 / 50 | 16.4 / 23.8 / 52 |
| Russell | 15.8 / 17.6 / 48 | 19.1 / 13.8 / 34 | 22.5 / 15.5 / 36 | 20.4 / 17.6 / 43 | 16.3 / 14.6 / 39 | 21.0 / 17.1 / 41 |
| Antonelli | 21.1 / 14.6 / 43 | 14.7 / 18.4 / 45 | 12.8 / 17.3 / 44 | 18.0 / 17.4 / 44 | 15.0 / 15.4 / 42 | 16.5 / 15.2 / 40 |
| Norris | 10.6 / 13.0 / 41 | 12.9 / 10.8 / 29 | 12.2 / 10.3 / 28 | 12.5 / 12.1 / 35 | 11.1 / 11.5 / 32 | 12.0 / 11.7 / 33 |
| Leclerc | 5.3 / 5.0 / 21 | 18.4 / 13.4 / 33 | 19.8 / 13.8 / 34 | 11.4 / 8.9 / 27 | 10.3 / 7.4 / 24 | 12.2 / 9.2 / 27 |
| Hamilton | 5.4 / 5.1 / 21 | 14.8 / 12.6 / 33 | 11.3 / 10.8 / 30 | 8.5 / 7.9 / 26 | 8.3 / 7.1 / 25 | 7.2 / 6.9 / 23 |
| Piastri | 1.0 / 1.4 / 9 | 5.4 / 4.4 / 15 | 5.8 / 4.5 / 15 | 2.7 / 2.6 / 12 | 3.8 / 3.0 / 12 | 2.5 / 2.4 / 11 |
| Hadjar | 2.4 / 1.4 / 7 | 0.9 / 2.5 / 13 | 1.4 / 3.2 / 15 | 2.0 / 2.2 / 10 | 3.0 / 2.7 / 11 | 2.8 / 2.8 / 12 |

Most likely exact podiums (BASE):

| # | P1 - P2 - P3 | Prob |
|---|---|---|
| 1 | Russell - Verstappen - Antonelli | 0.99% |
| 2 | Verstappen - Russell - Antonelli | 0.92% |
| 3 | Antonelli - Verstappen - Russell | 0.89% |
| 4 | Verstappen - Antonelli - Russell | 0.84% |
| 5 | Verstappen - Russell - Norris | 0.76% |
| 6 | Russell - Antonelli - Verstappen | 0.73% |

Most likely podium sets: 

| # | Set | Prob |
|---|---|---|
| 1 | Antonelli, Russell, Verstappen | 5.06% |
| 2 | Antonelli, Norris, Verstappen | 3.75% |
| 3 | Norris, Russell, Verstappen | 3.61% |
| 4 | Antonelli, Leclerc, Verstappen | 2.70% |
| 5 | Leclerc, Russell, Verstappen | 2.58% |
| 6 | Antonelli, Hamilton, Verstappen | 2.49% |

## Held positions vs sim (Kalshi, 14:46 CT; EV per $1 YES contract = p - ask)
| Position | Sim p (BASE) | Model band | Kalshi bid / ask | Edge | EV / contract | Verdict |
|---|---|---|---|---|---|---|
| Verstappen WIN YES | 23.4% (MC SE 0.09 pt) | 14.0%-35.7% | 0.39 / 0.40 (mid 0.395) | -16.6 pt vs ask, -16.1 vs mid | -0.166 | **DISAGREE** (sim and whole band below price) |
| Piastri POLE YES | 2.7% (MC SE 0.04 pt) | 1.0%-5.8% | 0.00 / 0.02 (mid 0.010) | +0.7 pt vs ask, +1.7 vs mid | +0.007 | agrees within band |
| Antonelli POLE YES | 18.0% (MC SE 0.09 pt) | 12.8%-21.1% | 0.22 / 0.23 (mid 0.225) | -5.0 pt vs ask, -4.5 vs mid | -0.050 | **DISAGREE** (sim and whole band below price) |
| Hadjar POLE YES | 2.0% (MC SE 0.03 pt) | 0.9%-3.0% | 0.02 / 0.03 (mid 0.025) | -1.0 pt vs ask, -0.5 vs mid | -0.010 | agrees within band |

Reading:
- **Verstappen win: the clear disagreement.** Even the market-only scenario only reproduces about 36% after de-vig, and every form-based scenario is lower (14%). In form, Verstappen is the strongest racer (highest r), but he qualifies about P5 on average in 2026 (pole only 7% in form), and the 2026 races were heavily grid-locked. He was also P13 in a damp FP2 on 9 laps (weak evidence).
- The market prices him 32% for pole; the blend says 18%. If he takes pole on Friday, his win probability conditional on pole jumps to about 70% (2026 base rate), so **re-run after qualifying**.
- **Antonelli pole:** about 5 pts below the price, and the whole band (12.8-21.1%) is below 23c.
- **Piastri / Hadjar pole:** inside the band, edges of about 1 pt, which is noise.

## Caveats
- The Plackett-Luce/Thurstone structure, the SC noise multipliers (1.15/0.92) and the 50/50 blend weight are assumptions, not fitted. The weekend-shock sd is fitted to 20 races: win-from-pole 14/20 has a Wilson 95% CI of 48-85%.
- FP2 was wet or drying, so it carries little information. FP3 and quali are not in the model. Grid uncertainty disappears after Friday quali, so these numbers go stale at 10 PM CT.
- The race model was fit on the top-3 stages, so midfield and top-6 dispersion is less well calibrated than P(win).
- Kalshi podium prices are thin (Hadjar podium mid 21c vs about 1.4% win implies inconsistency within Kalshi itself).
- Vegas history (2023-25) is from the old regs and was down-weighted.

## Predictions to score after the race (Sat 11-21 ~11:45 PM CT; score by 2026-11-23)
- Verstappen: P(pole) 17.7%, P(win) 23.4%, P(podium) 52.8%, P(top 6) 70.5%.
- Russell: P(pole) 20.4%, P(win) 17.6%, P(podium) 42.6%, P(top 6) 64.0%.
- Antonelli: P(pole) 18.0%, P(win) 17.4%, P(podium) 44.1%, P(top 6) 67.8%.
- Norris: P(pole) 12.5%, P(win) 12.1%, P(podium) 34.6%, P(top 6) 57.1%.
- Leclerc: P(pole) 11.4%, P(win) 8.9%, P(podium) 27.4%, P(top 6) 49.8%.
- Hamilton: P(pole) 8.5%, P(win) 7.9%, P(podium) 25.7%, P(top 6) 50.2%.
- Piastri: P(pole) 2.7%, P(win) 2.6%, P(podium) 11.6%, P(top 6) 29.6%.
- Hadjar: P(pole) 2.0%, P(win) 2.2%, P(podium) 10.4%, P(top 6) 27.8%.
- Most likely podium set: Verstappen, Russell, Antonelli (in any order) at 5.1%.
- SC or VSC deployed: 0.60 (model input).
- Scoring: Brier and log-loss on the pole/win/podium/top-6 vectors vs Kalshi de-vigged mids (win, pole, podium).

## Correction and value scan (2026-11-20 15:15 CT)
- **Grid penalties were missing from the original run.** Sky Sports, RACER, Speedcafe and Crash.net (all 11-20) confirm: Antonelli -5 places (second ICE breach), Piastri -10, Sainz -10, Stroll -10, Bearman to the back.
- **Re-run with the penalties** (`value_scan/sim_draws.py`, 200k per version, same seed). BASE win: Verstappen 26.5% (range 17.9-35.7), Russell 19.5 (15.3-19.5), Norris 14.1 (11.9-14.1), Leclerc 10.2, Hamilton 9.2, Antonelli **8.3 (3.4-14.8; was 17.4)**, Hadjar 2.8, Piastri 0.4.
- **Pole is unchanged.** Kalshi settles pole on the qualifying classification, before penalties.
- **Held positions:**
  - Verstappen-win YES at 40c: EV -0.135 (range -0.221 to -0.043).
  - A resting bid at 39c (maker fee 0): EV -0.125 (range -0.211 to -0.033).
  - Antonelli-pole bid at 22c: EV -0.039 (range -0.090 to -0.008).
- **Calibration failure below P1** (`value_scan/calib_check.py`). The race model is fit on top-3 stages and spreads outcomes too widely.
  - In-sample 2026 podium rate: Antonelli 0.46 model vs 0.80 actual, Verstappen 0.39 vs 0.60. Top-6 drivers take 2.14 podium slots per race in the model vs 2.75 actual.
  - Top-10 slots to the 7 weakest drivers: 1.78 per race in the model vs 0.65 actual (Perez 0.25 model vs 0/20).
  - **The podium, top-6, top-5/10, head-to-head and biggest-mover numbers above understate the front-runners and should not be scored as calibrated forecasts.** Win and pole remain the calibrated outputs.
- **Value scan of every live LASV26 Kalshi market** (books 15:02 CT; taker fee ceil(0.07 x C x P(1-P)), maker multiplier 0 for KXF1):
  - No taker bet clears the whole model range by 3c after fees.
  - Win and pole can't clear by construction, because the market-only version reproduces the price.
  - The only technical qualifier is a maker NO on KXF1TOPCONSTRUCTOR-LASV26-MCL at 82c: EV +0.034 to +0.051, about $40 resting at the best NO bid, with heavy adverse-selection risk.
  - Podium, top-N, head-to-head and biggest-mover "edges" are artifacts of the calibration failure above and are excluded.

## Scoring (2026-11-22, round 21 results from jolpica)

Actual: race winner Verstappen (VER, grid P1), 2nd Norris, 3rd Piastri (from grid 17), 4th Antonelli (grid 6 after the 5-place penalty; pole-sitter). Pole (qualifying classification): Antonelli. Source: api.jolpi.ca/ergast/f1/2026/21/results.json and qualifying.json. Predictions: penalty-corrected draws (value_scan/draws_*.npz, 200k sims, seed 20261121). Kalshi prices: books from 2026-11-20 ~3 PM CT (value_scan/lasv_markets.json, yes ask via model.kalshi[2]; "devig" is proportional normalisation). Script: value_scan/score.py; raw numbers: value_scan/scoring.json.

Metrics, one event each so n=1: Brier = sum over all drivers of (p_i - y_i)^2 (lower is better, uniform-ish ignorance is about 0.9); log score = -ln p(actual).

**WIN (VER won)**

| Forecast | p(VER) | Brier | Log score |
|---|---|---|---|
| Kalshi raw ask | 0.395 | 0.459 | 0.929 |
| Kalshi devig | 0.356 | 0.491 | 1.033 |
| A market-implied | 0.357 | 0.489 | 1.030 |
| B form 2026 | 0.182 | 0.770 | 1.706 |
| C form+FP2+Vegas | 0.179 | 0.774 | 1.721 |
| **D BASE blend** | 0.265 | 0.626 | 1.328 |
| E high chaos | 0.253 | 0.626 | 1.376 |
| F recent H3 blend | 0.265 | 0.618 | 1.327 |

**POLE (ANT took pole)**

| Forecast | p(ANT) | Brier | Log score |
|---|---|---|---|
| Kalshi raw ask | 0.225 | 0.760 | 1.492 |
| Kalshi devig | 0.213 | 0.763 | 1.545 |
| A market-implied | 0.213 | 0.764 | 1.549 |
| B form 2026 | 0.149 | 0.841 | 1.902 |
| C form+FP2+vegas | 0.130 | 0.882 | 2.040 |
| **D BASE blend** | 0.181 | 0.780 | 1.709 |
| E high chaos | 0.148 | 0.808 | 1.910 |
| F recent H3 blend | 0.167 | 0.800 | 1.788 |

Read: the market beat the BASE model on both WIN and POLE (BASE log score 1.33 vs market 1.03 on win, 1.71 vs 1.55 on pole). The sim's call that held VER-win YES at 0.39 was overpriced (EV -0.125) was wrong on this realisation: VER won, and the market's 0.36-0.40 was closer. One outcome is not evidence the edge estimate was wrong (a 26.5% event happening is unremarkable, p about 0.27), but it is zero support for a model-vs-market edge, and the model never beat the market on either target. The penalty correction did help ANT: BASE put ANT win at 8.3% and he finished 4th; pole is settled pre-penalty so unaffected.

Not scored as forecasts: podium and top-N probabilities were declared miscalibrated below P1 (calib_check.txt), so they are excluded. Observed for the record only: Piastri podium from P17 (grid penalty plus chaos), which the model priced near zero, is consistent with the miscalibration note.

Caveat: n=1 per market; no confidence interval is meaningful. Aggregate over many events before trusting any model-vs-market conclusion.
