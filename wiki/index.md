---
source: n/a (wiki catalog)
created: 2026-04-30
updated: 2026-12-29
tags: [wiki, index, catalog]
---

# Wiki Index

> Central catalog of all knowledge compiled into this wiki.
> Every page in the wiki should be reachable from this index.

## Project Overview

- [[project-overview]] — High-level summary of the TradingBot project
- [[governance-source-of-truth]] — precedence model for rules, skills, and wiki docs
- [[agent-session-handoff]] — Unreviewed session notes and the read-only signal-edge review

## Architecture & Design

- [[system-overview]] — End-to-end pipeline diagram and component map
- [[multi-sleeve-trading-system-constitution]] — Locked multi-sleeve target architecture (Pareto, allocator, net book, research wave)
- [[multi-sleeve-phased-build-plan]] — Phased build roadmap (thin slice → S1 LIVE → research wave)
- [[schwab-auth]] — Dual OAuth2 sessions (market + account)
- [[signal-scanner]] — Two-stage scan pipeline (Stage A + Stage B)
- [[execution-engine]] — Order placement, guardrails, plugin hooks
- [[guardrails]] — Risk limits, circuit breaker, sector caps
- [[advisory-model]] — Calibrated P(up in 10 days) probability scoring
- [[agent-intelligence]] — Dynamic weighting, meta-policy, uncertainty throttling
- [[grok-agent-orchestration]] — xAI Grok specialist inside the hybrid handoff (default off)
- [[autonomous-investment-network]] — Feasibility of a continuous research network on the existing card and promotion path
- [[autonomous-investment-network-build-plan]] — Phased build: reject-rate report, then a latch so finished cards cannot requeue
- [[meta-policy]] — Final-stage emit / suppress / downweight combiner
- [[mirofish-engine]] — Multi-persona simulation backbone
- [[feature-store]] — Ops SQL feature logging + research Parquet warehouse split
- [[pit-research-platform]] — PIT universe/fundamentals, triple-barrier labels, CPCV, factor analytics, warehouse
- [[probabilistic-ranking-research-architecture]] — Prob-rank research platform; **KEEP SHADOW** locked 2026-07-18
- [[prediction-market]] — Polymarket overlay and provider abstraction
- [[event-probability-layer]] — Event probabilities → scenario DCF, sensitivities, EMS (research only)
- [[companyfacts-pricing]] — SEC XBRL companyfacts warehouse + Research pricing workbench
- [[sharadar-bundle]] — Sharadar Bundle PIT snapshot, dossier overlay, compare
- [[database-schema]] — SQLAlchemy tables and relationships
- [[discord-integration]] — Webhook alerts and notification types
- [[webapp-dashboard]] — FastAPI local dashboard
- [[research-desk]] — Research Brief, Map, Company file, Today CIO briefing, and decision inbox
- [[cio-brain-evidence]] — Disk evidence manifest for Research desk / CIO brain work
- [[cio-brain-gaps]] — Live-versus-disk, Playwright, and authority gaps for that work
- [[edge-discovery]] — Stored edge-discovery dossier on the Research Edge tab
- [[tradingbot-os]] — Catalog, run folders, keep/purge bar, research loop, OS home, journal, risk, health, and drift
- [[portfolio-book]] — Portfolio Book: P/L calendar, tax estimate, journal
- [[saas-api]] — Multi-tenant production API
- [[static-module-layout]] — Frontend ES module map (`/static/modules/*.js`)

## Frontend Redesign

- [[ux-kpi-baseline]] — Locked UX KPIs and instrumentation event taxonomy
- [[frontend-route-contract]] — Frozen screen map, hash, and `?section=` alias contract
- [[section-migration-map]] — Section-to-screen migration map and rollout checkpoints
- [[usability-test-script]] — Moderated 5-task usability script for 3-5 users

## Trading Strategies

- [[scan-catalog]] — Timeframe grouping, strategy descriptions, and named scan universes
- [[horizon-strategies]] — Shadow/research evaluators per timeframe (resampled weekly/monthly, daily Donchian/NR7, session-structure intraday)
- [[stage-2-analysis]] — Weinstein Stage 2 trend qualification
- [[vcp-detection]] — Volume Contraction Pattern identification
- [[sector-strength]] — Relative sector performance filter
- [[theme-baskets]] — Theme to ticker and reference-ETF map (`data/themes.json`)
- [[signal-ranking]] — Composite scoring and top-N selection
- [[analog-overlay]] — Shadow winner-neighborhood PF on the scan table
- [[scan-confidence]] — Shadow survival readout; what actually predicts a winning trade
- [[vcp-invalidation-exit]] — Grace replay that skips only the VCP exit; not a live change
- [[purged-net-rank]] — Embargoed ridge on net return; loses to inverted pts_52w
- [[bt-2026-10-20-entry-bar-close-location]] - Entry-bar CLV >= 0.5 filter; killed (no OOS lift)
- [[bt-2026-10-20-crowded-breakout-days]] - Skip days with more than 12 breakouts; killed in round 2 (next-open + PIT: not significant, not robust)
- [[bt-2026-10-20-day5-failure-exit]] - Exit underwater trades at day 5; killed (PF worse in every era)
- [[bt-2026-10-20-next-open-gap-skip]] - Skip next-open gap-ups over 2%; killed (no effect)
- [[bt-2026-10-20-wide-stop-skip]] - Skip stops wider than IS p80; killed (OOS harm, significant on PIT S&P 500)
- [[bt-2026-10-20-spy-200d-regime-filter]] - SPY>200d entry filter (+cash-in-SPY, SPY timing); killed, nothing beats SPY buy-and-hold OOS
- [[bt-2026-10-20-exits-holding-period]] - Time/ATR/SMA50 exits on fixed entries; nothing beats SPY OOS; entries lag SPY at 5-120d; ATR5 inconclusive
- [[bt-2026-10-21-weekly-swing-stretch]] - weekly_swing replay on ALL, BIIB and universe by 50d stretch; no edge vs SPY, stretch effect not reliable
- [[bt-2026-10-22-weekly-swing-six-names-breadth]] - UNP/SXT/WELL/SAFT/ITGR/SLAB relative history; <1%-of-50d and 200+ breadth not edges
- [[bt-2026-10-22-trend-breakout-vs-weekly-swing]] - trend_breakout core vs weekly_swing vs both (CHEF/CRM/SAIC + pool); TB alone no edge, TB+same-week WS +0.6-1.5pp IS&OOS (CORRECTED 10-27: lookahead, see [[bt-2026-10-27-both-lookahead-free]])
- [[bt-2026-10-23-debate-candidates]] — LTC/LQDT/CENTA (both), JNJ/VRTX (TB), EMR/REGN (WS): LTC contradicts pooled both-edge; JNJ best but not firing
- [[bt-2026-10-27-debate-candidates]] — FBNC/NTNX/PKG (both), PAYX/ADUS/CRM/CACI/TTEK/BDX/RLI (WS): pooled both-signal edge is a Mon-Thu entry-before-confirmation artifact; no candidate positive, CRM and ADUS significantly negative
- [[bt-2026-10-27-both-lookahead-free]] - Lookahead-free re-test of TB + same-week WS (entry after the Friday confirmation): no edge, OOS -0.23% T20 / -0.32% STATE vs SPY; the Oct 22 +0.38% was a +0.7pp lookahead premium; PKG own history
- [[bt-2026-10-28-ws-only-candidates]] - CRM/TTEK/ADUS/PGNY/WDAY/BDX/CTAS/CACI/SONO/USPH/DHR/ELF (weekly_swing-only): no significantly positive own history; ELF positive but two-trade driven; CRM, ADUS, USPH, DHR significantly negative; CACI and SONO sector-map mismatches
- [[bt-2026-10-29-ws-new-names]] - HRB/FIZZ/DFIN (weekly_swing): HRB only positive (shrunk +1.7%, n=11, CI incl 0); FIZZ 0 of 7 beat SPY; DFIN state-only, sector mis-mapped to XLK
- [[sector-map-mismatches]] - Repo sector map errors (CACI XLK->XLI, SONO XLK->XLY, PKG XLY->XLB); vs-sector excess unreliable, vs-SPY unaffected; mapping unchanged; Cursor fix prompt ready (override file behind SECTOR_MAP_OVERRIDES_MODE, default off, on only after 2026-11-07)
- [[bt-2026-10-29-earnings-in-hold-and-vetoes]] - Earnings in first 10 sessions: no OOS mean penalty, stop-gap rate ~2x (half-size as risk rule, not skip); small-sample per-name vetoes: noise for WS, weak -0.5%/trade for TB (OOS n.s.), own-history rank corr ~0 raw or shrunk
- [[bt-2026-11-02-debate-candidates]] - 12 names (WS/TB/lookahead-free both): no setup beats its pool except INSW T20 (+4.5% shrunk, Holm p=0.007), which is tanker beta (+1.1 vs peers, IS -11); DHR STATE significantly negative; bank cluster = one bet (rho 0.82, N_eff 1.2)
- [[bt-2026-11-04-debate-candidates]] - PTEN (WS), RAL (TB): neither beats its pool; PTEN is drilling beta, RAL n=4-5; ~10% stretched post-earnings-gap TB entries no better than the TB pool (OOS -0.3 to -1.1, n.s.; IS positive flips)
- [[bt-2026-11-11-debate-candidates]] - APPF/DHR (WS), bear side: APPF fresh WS event, OOS -1.2 T20 / -1.8 STATE shrunk, 2/15 STATE beat SPY; DHR not a new event (running since 10-09), STATE 0/5; flat SMA200 mild negative (-0.4, not Holm), re-trigger after failed break not worse
- [[bt-2026-11-13-debate-candidates]] - BIO/MRK/ANF/DHR/TOST/GME/MDT (WS): none beats the pool; only BIO and TOST are fresh events (both worst, OOS T20 CIs below 0); MRK best at +0.2 STATE shrunk with IS/OOS flip; SMA200 not-rising no worse OOS, flat band -0.4 (not Holm); stretch buckets no monotone pattern; TOST sector map XLK should be XLF
- [[bt-2026-11-13-wmg-tb]] - WMG trend_breakout (debate chair): no TB event on completed bars, WMG own OOS T20 -3.9% vs SPY (n=6, shrunk -1.7%); provisional vs confirmed, prov-wait and PIT Altman z<1.8 splits all not significant; TB pool OOS CAGR +2.2% vs SPY +12.4%; no trade
- [[bt-2026-11-16-debate-candidates]] - CACI/DHR/GME/TTEK (WS, bear side): no name beats the pool (Holm); CACI best (only fresh; OOS T20 +0.23 shrunk, STATE -1.17, IS negative), DHR STATE 0/5 below pool (Holm .003); WS book Sortino 0.005 vs SPY 0.24, portfolio +1.4% CAGR / -24% DD fails 20% guardrail; late buckets no better than fresh; SMA150<SMA200, PIT Beneish, stretch+earnings splits n.s.; verdict no trade, forced CACI quarter size
- [[event-definitions]] - Backtester vs quant event definitions: quant re-enters every close>SMA50>SMA200 day and pools 2015+ as in-sample (INSW 63 = 17 IS/46 OOS; DHR 68-73 = 56 IS/12 OOS, OOS 3/12); proposed shared v1: plugin-rule onset, next-open entry, IS/OOS split, excess vs SPY primary, fractional-R bracket secondary; v1.1 (11-16, quant agreed): onset >= 5 sessions off, late-entry buckets, Sam's-book Sortino co-primary, costs in R + 0.10% sensitivity, STATE benchmark fill fix
- [[bt-2026-11-17-clean-book-gate-rerun]] - Clean book-gate rerun on PR #69 engine (next-open, Jan era starts, warm-up 420/252, clean Schwab cache, quality screen): stage2 base/pts cap20/25/30 + F1 pullback scored on untouched Jan-Oct 2015/18/20/22/24 + post-2026-06-29; all FAIL (mean PF 0.80-0.92, worst 0.20-0.46; F22 and post-0629 negative for all), P(gate)=0, Holm 1.0, deflated best 0.72; full eras 1.07-1.11 / worst 0.65-0.84 (bear_rates); nothing clears
- [[bt-2026-11-17-debate-candidates]] - ANF/RVTY/SIG/SDGR/DHR/GME/EL/GILD (WS, clean Schwab cache, no fetch): no name beats the pool (Holm); 7/8 late, SDGR only recent onset (1-14); GILD best (OOS n=14, T20 +0.69 / STATE +1.31 shrunk, n.s., IS negative); RVTY (all 3) and DHR STATE below pool Holm .006 but n=5; SIG STATE -2.57 shrunk, book Sortino -0.25; WS book net ~-0.01R, Sortino -0.012 vs SPY 0.18, portfolio +0.7% CAGR vs SPY +10.0%; verdict no trade, forced GILD quarter size
- [[bt-2026-11-18-debate-candidates]] - SDGR/SIG/ANF/RVTY/VEEV/APPF/EL/TTEK (WS, scan daefef4143, 11-17 close): no name beats the pool (Holm); all late; only Holm hit is RVTY below pool on all 3 (n=4-5); VEEV best usable (OOS n=11, T20 +0.52% shrunk, n.s.) but STATE -1.22 and 31-60 bucket -4.8%, earnings 12-03; APPF 1-14 but T20 -1.09 / STATE -1.63 with IS flip; SIG STATE -2.57 shrunk, book Sortino -0.25, earnings 12-02; WS book net ~-0.01R, Sortino -0.012 vs SPY 0.18, portfolio +0.7% CAGR vs SPY +10.0%; verdict no trade, forced VEEV quarter size
- [[bt-2026-12-01-debate-candidates]] - PAYC/GME/COR/TOST/COKE/COST (WS, scan 5ceb26544f, 11-30 close; OPCH dropped as $32.05 cash merger-arb): no name beats the pool (Holm); only raw hit is TOST T20 below pool (shrunk -2.12, CI below 0, Holm .66); COST best usable (OOS n=17-18, T20 +0.37% shrunk, book Sortino 0.91 vs SPY 0.67) but late 1-14, earnings 12-10, book x SPY still -0.19%; PAYC fresh but 11-30 close already below SMA50; GME OOS n=1, earnings 12-08; 11-30 SPY close 732.92 < SMA200 733.60 (no pre-registered debate auto-drop; engine would refuse a next-open entry); WS book net ~-0.015R, Sortino -0.015 vs SPY 0.15, portfolio +0.4% CAGR vs SPY +9.3% through 11-30; verdict no trade, forced COST eighth size
- [[bt-2026-12-02-debate-candidates]] - PAYC/TMO/GME/MCK/COKE/COST/USPH/ZBH (WS, scan 34baa76912, 12-01 close; OPCH remains dropped as $32.05 cash merger-arb): no name beats the pool on the long side (Holm); only Holm hit is USPH STATE below the pool (shrunk -4.01, CI -16.78..-4.53, Holm .006); MCK best OOS (n=18-20, T20 +1.69% shrunk, book Sortino 1.53 vs SPY -0.01) but late 15-30, IS/OOS flip (IS T20 -1.79), LB -0.22%<0, Holm n.s.; PAYC and TMO already below SMA50; GME OOS n=1, earnings 12-08; 12-01 SPY close 739.05 > SMA200 733.89 (engine would accept a next-open entry); WS book still net ~-0.015R, Sortino -0.015 vs SPY 0.15, portfolio +0.4% CAGR vs SPY +9.3% through 11-30; verdict no trade, forced MCK quarter size
- [[bt-2026-12-03-debate-candidates]] - WS MCK/COST/COKE + TB HAE/FDS (scan 3264ea59b4, 12-02 close; OPCH dropped as $32.05 cash merger-arb): no name beats its pool on the long side (Holm, 15 tests); only Holm hit is FDS TB STATE below pool on n=3 (raw -3.73, Holm .0045, mechanical); new TB pool (daily Stage2+VCP, gap>=5) OOS n=21,525: T20 -0.42% / STATE -0.46% vs SPY, T20 portfolio +0.7% CAGR vs SPY +9.4%; MCK unchanged (T20 +1.69% shrunk, LB -0.22, Holm .63 from smaller family), own 15-30 bucket STATE -2.79% shrunk CI<0; HAE T20 +0.23% (n=14, LB -3.45); COST earnings 12-10 s6; 12-02 SPY 738.86 > SMA200 734.17 (engine would accept 12-03 next-open entry); verdict no trade 4/5, forced MCK quarter size (stop 995.11, 5.70%)
- [[bt-2026-12-04-debate-candidates]] - Bear side: WS CAKE/SWKS/UFPT/MCK/JKHY/ATR/COST/BSY/COKE (scan 68d9beb8df, 12-03 close; OPCH dropped)
- [[bt-2026-11-17-entry-search-preregistration]] - New entry-strategy search, IS 2015-21 only (holdout 2022+ untouched): 53 pre-registered variants in 5 families (month-end momentum, trend pullback, volatility-contraction breakout, post-gap drift, sector-relative strength; quant regime blocks as option), fixed 2R half-off + 3ATR trail, 40-session max; walk-forward inside IS; NO finalists (binding: book Sortino vs SPY 1.05 and Holm, min 0.15; best DSR 0.72); D_GAP WF 1.43/1.18 but Sortino 0.77; regime blocks hurt IS books; no holdout run pre-registered
- [[bt-2026-11-17-mom126-holdout-preregistration]] - MOM126 top-10% R0 (post-hoc pick from the 11-17 entry search) single-hypothesis 2022+ holdout; frozen 2026-11-17 09:59 CST, config sha256 9f3170aea5fe282e79a7c5461820a0ffd8493558d30d0c468147a344718a8360; gate eras bear_rates + recent_current, PF mean>=1.20 / worst>=1.00 net 0.34% AND book Sortino > SPY 2022-01-01..2026-11-16; result: FAIL all 3 legs (PF mean 0.99, worst 0.86 bear_rates, book Sortino 0.66 vs SPY 0.88 price-only; P(PF pass) 0.09; recent_current MDD -44%); dead, no rerun
- [[bt-2026-11-17-edge-search]] - Alternative-edge search, IS 2015-21 (56 pre-registered variants: sector rotation, SPY/QQQ trend timing, large-cap RSI2 mean reversion, PEAD from local yfinance earnings): no finalist (ROT books lose to SPY Sortino, TIM below the 10-round-trip floor, MR/PEAD weak); SPY fallback SMA200+rebound frozen 2026-11-17 11:18:46 CST, sha256 f209025b9922b1aa9fc52e22eb3a222db021d0372e08fc772bae4de74c60adee; holdout (shot 2 today): gate FAIL (Sortino 0.85 vs SPY TR-est 1.00 / price 0.88), max DD -20.7% vs SPY -25.4% so the pre-registered rulebook criterion is met; Rulebook = SPY SMA200 + rebound re-entry (shallower DD, ~2.5 pt/yr lower CAGR); TR rerun + quant review 2026-11-17 11:45 CST: with dividends + BIL cash holdout Sortino 0.99 vs SPY TR 0.99 (tie), DD edge is noise (P 0.76-0.83), long-history DD -36% to -41%; Rulebook default now buy-and-hold SPY TR
- [[bt-2026-11-17-alloc-search-preregistration]] - Allocation search pre-registration: 17 variants (SPY/BIL fixed splits annual/5-pt band, 20d/60d vol-target 10/12/15%, timed-SPY+vol combo); train 2015-21 selection, single 2022+ holdout; bar Sortino >= SPY TR and MDD >= -20%; 2008 window not in cache
- [[bt-2026-11-17-alloc-search]] - Allocation search results: 17 variants, 1 F2 finalist VT20_10 (SPY w = min(1, 10%/20d vol), monthly, rest BIL); book gate FAIL (Sortino 1.25 vs SPY TR 0.99, but P 0.877/0.855 4-wk/1-wk 10k circular, p 0.12/0.15, LB<0; Holm 1.0 over 16); DD cut real (-12.6% vs -24.5%); edge mostly exposure + ~4% cash (72% mix 1.107, 60% 1.195; vs T-bills +0.08); 1993-2026 approx MDD -26.7% (2000) / -24.1% (2008), no hard 20% cap; optional overlay only, default stays SPY buy-and-hold TR; review [[quant-2026-11-17-alloc-search-review]]
- [[bt-2026-11-17-earnings-drift-preregistration]] - Earnings-surprise drift pre-registration: 10 variants (SUE>1/2, earnings-day gap>=3% + volume>=2x, SUE1+GV, surprise>10%, each with/without close>SMA50&SMA200), PEAD scale-out exit, 10 slots, 0.34% costs; select 2015-21 only, stop rule (no IS Sortino>SPY TR 1.21 with WF PF>=1.20/1.00 = no holdout); N=316; survivorship + unknown BMO/AMC flagged
- [[bt-2026-11-18-insider-clusters-preregistration]] - Insider open-market buy clusters (SEC Form 4, free DERA data 2014q1-2026q3, filing-date timing, entry 2 sessions after filing): 10 variants (>=2/>=3 officer-director buyers in 30d at $100k/$500k, CEO/CFO >= $100k, close>SMA200 on base; scale-out vs 40-day hold), 10 slots, 0.34% costs; only 13% of insider-buy rows map to the cache (survivorship); stop rule on pooled 20d excess; N=326
- [[bt-2026-11-18-insider-clusters]] - Insider buy clusters results: DEAD. Pooled IS excess vs SPY ~0 at 5/20/40d (CIs straddle 0 except C2+SMA200 5d +0.6%; same set +0.9% 20d p .07, holdout -0.4%); 1 IS finalist V03 (2+ insiders/30d, $100k, close>SMA200, scale-out; Sortino 1.32 vs 1.21 from 36% exposure + cash) frozen f9a32863...09aa; holdout FAIL all legs (PF 0.91/0.71, Sortino 0.26 vs SPY TR 0.99, CAGR 1.3% vs 11.0%); survivorship: 13% of buy rows map to cache; N=326
- [[bt-2026-11-18-multiasset-preregistration]] - Multi-asset diversification + trend pre-registration: 7 variants (60/40 SPY/IEF, EW7 and inverse-vol RP7 on SPY/EFA/EEM/IEF/TLT/GLD/DBC, both with Faber 10m SMA->BIL filter, dual momentum SPY/EFA/IEF, top-3 momentum+SMA); free Yahoo TR data 2005+; month-end signal, next-open trade; train 2015-21 select vs SPY TR AND exposure-matched SPY/BIL mix; single 2022+ holdout; 2007-14/GFC diagnostic only; prereg sha256 113bfa92...8683
- [[bt-2026-11-18-multiasset]] - Multi-asset results: FAIL. Train 2015-21: only V1 60/40 SPY/IEF beat both SPY TR (1.47 vs 1.21) and its 60% SPY/BIL mix (1.24); RP7+trend beat SPY but lost to its 25% mix (exposure trap). Holdout 2022+ (once): V1 Sortino 0.81 vs SPY TR 0.97 vs mix 1.18, MDD -20.9%, P(beats mix) 0.02, Holm 0.83/0.98. 2007-14 diagnostic: trend books held 2008 DD to 7-16% vs SPY -55% but trail matched mix in 2015-21 (insurance, not edge). Rulebook unchanged: SPY buy-and-hold TR
- [[bt-2026-11-18-live-audit]] - Live/paper audit: no live track record (3 real rows on 2 tickers + 2 test rows); paper labels = 1 window (scans 10-06..10-20, 3 wks) while SPY fell; scanner +4.3%/signal net vs SPY 20d, but 1 regime; tabs subtract vs buy-every-scan, and after replay dedup institutional_trend -1.12, retail_fomo -0.49, mean_reversion +1.83, debate -3.07, none significant; digest Sortino is per-row, serially compounded (DD -48% artifact), cost-free, fixture-contaminated, not comparable to SPY TR 0.99; system -0.229 is a skip penalty, 0 longs; correction after [[quant-2026-11-18-live-audit-review]]: fixtures not in the quarantine file, 10-06 cases duplicated, rec 2 is no tilt, 12-03 gate not feasible until long/skip is logged and 8 weeks exist (MDE 1.2/0.8/2.4 pts); plan stays SPY buy-and-hold TR
- [[bt-2026-11-17-earnings-drift]] - Earnings-surprise drift results (IS 2015-21, 10 variants): FAIL, 0 finalists, stop rule hit, holdout NOT run; fold PF clears for SUE2/GV/GV_T/SUE1_GV but best book Sortino 0.93 vs SPY TR 1.21 (GV CAGR 9.5% vs 14.8%), all Holm p 1.0, best DSR 0.013 at N=316; trend filter hurts; survivorship (current tickers), ~2/3 entries day+2 (BMO/AMC unknown), overlaps failed 11-17 PEAD family; default stays SPY buy-and-hold TR
- [[invented-edge-swarm]] - Five unused mechanisms on PIT S&P 1500 (deletion bounce, addition drift, buyback shrink, low asset growth, EPS-beat pullback) plus a monthly random control: no development pass; random 63-session control beat the balance-sheet books; holdout unread
- [[cap37-alpha-hunt]] - Frozen cap37 counterfactual: walk-forward p76 inverted signal_score PF mean 1.3686 / worst 1.1949; skip VCP plus that sort 1.6485 / 1.3814; live sort and exits unchanged; week-block intervals overlap take-every
- [[rulebook-2026-11-17]] - Executable rulebook (backtest result, not advice): SPY long/cash, daily close > SMA200 or 20-day-high rebound re-entry (exit on close < prior 10-day low), trade next open, 100%/0%; max DD -20% IS / -20.7% holdout vs SPY -34% / -25.4%, CAGR ~2.5 pt/yr below SPY, Sortino below SPY; invalidation rules listed; UPDATED 2026-11-17 11:45 CST: default = buy-and-hold SPY (total return); timed rule kept for the record, not a validated drawdown control (TR Sortino 0.99 vs 0.99, long-history DD -36% to -41%); 20% cap lever = allocation size (static SPY/T-bill mix untested)
- [[bt-2026-11-16-strategy-search-book-gate]] - Book-gate search (PF mean>=1.20, worst>=1.00): cap37 pass reproduces only with signal-close fills (next open 1.193/1.097, cap chosen in-sample; train-only pick is 30); 173 pre-registered variants, train pick E3 pullback fails holdout (bear_rates 0.74), 0/165 pass, deflated best-of-N 0.96; near miss pts_52w<=30 CF 1.40/1.10 but holdout 1.12; fixed portfolio replay still biased (exit-date tie-break picks stop-outs); nothing clears
- [[scan-quality-2026-10-21]] - Scan desk readout: 100-name universe, degraded quotes, signal_score no edge on past picks, extension hurts
- [[scan-quality-2026-10-22]] - Scan desk readout: universe fixed to 1503, data ok, 221 signals (stage2_fail=0 suspect), high extension keeps losing
- [[scan-quality-2026-10-23]] - Scan desk readout: Stage 2 back (1198 fail), 45 signals, 10 executable, both-shadow log started (LTC, LQDT, CENTA pass filters)
- [[scan-quality-2026-10-27]] - Scan desk readout: Stage 2 ran (1176 fail), 37 signals, 5 executable, both-shadow 10-23 filtered names lead; 10-26 had no standard scan
- [[scan-quality-2026-10-28]] - Scan desk readout: Stage 2 ran (1178 fail), 32 signals, 4 executable (all filtered out), 12 WS-only qualifiers, both-shadow cohorts all below SPY
- [[scan-quality-2026-10-29]] - Scan desk readout: Schwab primary data down (all 1503 on yfinance fallback), Stage 2 ran (1161 fail), 33 signals, 3 executable both-names (all stretched), 12 WS-only qualifiers
- [[scan-quality-2026-11-02]] - Scan desk on-demand rerun: Schwab data healthy, ranked table and both-tracking
- [[scan-quality-2026-11-04]] - Scan desk readout: 4 qualifiers (OKTA, PTEN, DHR, RAL), 1 executable, no both-names; first premarket run since 10-29
- [[scan-quality-2026-11-11]] - Scan desk readout: dashboard restarted, weekly sp1500 dual-strategy job 59ca39fb2e, 5 qualifiers (CHEF/SWKS TB provisional, APPF/DHR WS, UFPT both provisional); DHR still above 230
- [[scan-quality-2026-11-13]] - Scan desk readout: dashboard restarted, weekly sp1500 dual-strategy job 85de6a1465, 7 WS qualifiers (BIO, MRK, ANF, DHR, TOST, GME, MDT); WMG both executable but provisional and Altman-excluded; DHR still above 230
- [[scan-quality-2026-11-16]] - Scan desk readout: dashboard already up at 08:06 (not restarted by scan desk), weekly sp1500 dual-strategy job cd09477fcb, 4 WS qualifiers (CACI, DHR, GME, TTEK); ABNB/CHRD both executable and confirmed on completed bars but excluded (stretch / Altman); BIO off WS, MRK still missing
- [[scan-quality-2026-11-17]] - Scan desk readout: dashboard restarted 08:01 CST, weekly sp1500 dual-strategy job 26b1386fac, 8 WS qualifiers (ANF, RVTY, SIG, SDGR, DHR, GME, EL, GILD); MOH/WWW both executable and confirmed on completed bars but stretched out; CACI dropped from results, MRK/APPF still missing, DHR below 230
- [[scan-quality-2026-11-18]] - Scan desk readout: dashboard restarted 08:04 CST, weekly sp1500 dual-strategy job daefef4143, 8 WS qualifiers (SDGR, SIG, ANF, RVTY, VEEV, APPF, EL, TTEK); CBRL both executable and confirmed on completed bars but stretched/Altman-excluded; DHR/GME dropped from results, CACI/MRK still missing, APPF back, GILD stretched out
- [[scan-quality-2026-11-19]] - Scan desk readout: dashboard not restarted (health recovered on recheck), weekly sp1500 dual-strategy job bc739bc2e2 blocked by regime gate (SPY 11-18 close 730.20 below SMA200 732.55); no candidates; cohort follow-up marked to 11-18
- [[scan-quality-2026-11-23]] - Scan desk readout: dashboard already up at 08:30 CST (not started or restarted), weekly sp1500 dual-strategy job f0f4041774 blocked by regime gate (intraday SPY 718.11 below SMA200 730.45; Friday 11-20 close 689.81 also below); no candidates; data_quality degraded; cohort follow-up marked to 11-20
- [[scan-quality-2026-12-01]] - Scan desk readout: dashboard already up at 08:08 CST (not started or restarted), weekly job 7ca4ea2dcf / scan_id 661c365f41eb ran past the regime gate for 64.5 minutes then the dashboard process disappeared at 09:13 CST before writing scan_results; no confirmed list; last_scan is a separate daily job (KNTK); cohort follow-up marked to 11-30
- [[scan-quality-2026-12-02]] - Scan desk readout 12-02: job 34baa76912, 43 signals, no TB confirmed
- [[scan-quality-2026-12-03]] - Scan desk readout 12-03: job 3264ea59b4, 44 signals, TB confirmed FDS and HAE, 9 WS-only; past-pick tracking
- [[scan-quality-2026-12-04]] - Scan desk readout 12-04: job 68d9beb8df, 42 signals, WS-only confirmed (CAKE, SWKS, UFPT, MCK, JKHY, ATR, COST, BSY, COKE); OPCH removed as a pending cash buyout; dashboard restart 08:52 after PR #89
- [[scan-quality-2026-12-07]] - Scan desk readout 12-07: weekly scan gate-blocked (SPY below 200-day SMA), no candidates
- [[scan-quality-2026-12-08]] - Scan desk readout 12-08: weekly job 71b0d53a8e gate-blocked (SPY 12-07 close 721.14 below SMA200 734.81), no candidates
- [[scan-quality-2026-12-09]] - Scan desk readout 12-09: weekly job 0c54dcef76 gate-blocked (SPY 12-08 close 724.36 below SMA200 735.02), no candidates
- [[scan-quality-2026-12-11]] - Scan desk readout 12-11: weekly job b441c9d3f2 gate-blocked (SPY 12-10 close 703.50 below SMA200 735.26), no candidates
- [[scan-quality-2026-12-14]] - Scan desk readout 12-14: weekly job 0a77734f0b gate-blocked (SPY 12-11 close 705.29 below SMA200 735.34), no candidates
- [[scan-quality-2026-12-15]] - Scan desk readout 12-15: weekly job 49ad40ba22 gate-blocked (SPY 12-14 close 697.43 below SMA200 735.39), no candidates
- [[scan-quality-2026-12-16]] - Scan desk readout 12-16: on-demand weekly job 3df4a5ce18 gate-blocked (SPY 12-15 close 688.57 below SMA200 735.40), no candidates; SEC cache refreshed; past-pick follow-up through 12-15
- [[scan-quality-2026-12-17]] - Scan desk readout 12-17: weekly job 13cb74e631 gate-blocked (SPY 12-16 close 696.15 below SMA200 735.48), no candidates; SEC cache refreshed; past-pick follow-up through 12-16
- [[scan-quality-2026-12-18]] - Scan desk readout 12-18: weekly job 7571ff7cc2 gate-blocked (SPY 12-17 close 719.14 below SMA200 735.65), no candidates; SEC cache refreshed; past-pick follow-up through 12-17
- [[scan-quality-2026-12-24]] - Scan desk readout 12-24: weekly job d4e0239ded gate open, 10 completed-bar TB/both confirmed within 8% (only URI kept by scanner), WS qualifiers; NSC excluded as UP merger target; Altman/Beneish null; gate SMA on dividend-adjusted basis
- [[scan-quality-2026-12-25]] - Scan desk readout 12-25: weekly job e24c8bc08a gate open (SPY 740.23 above both adj 732.85 and raw 737.04 SMA200), 16 completed-bar TB/both confirmed within 8% (GRMN, IQV kept by scanner; 14 dropped), 35 WS qualifiers; TXNM excluded as Blackstone cash-buyout target; Altman/Beneish null; past-pick follow-up through 12-24
- [[scan-quality-2026-12-28]] - Scan desk readout 12-28: weekly job f836fb5b54 gate open (SPY 740.23 above both unadj 737.04 and adj 732.85 SMA200), 12 completed-bar TB/both confirmed within 8% (only IQV kept by scanner; 11 dropped), 35 WS qualifiers; last completed session still 12-24; Altman/Beneish null; past-pick follow-up unchanged through 12-24
- [[alex-strategy]] - Shelved RSI mean-reversion research sleeve; does not change the live Stage 2 scanner
- [[signal-edge-ledger]] - Signed scoreboard in signal_edge_ledger.json: floors, regime_v2_only, overlays_neutral
- [[edge-discovery]] — Isolated discovery study; the desk reads the stored dossier
- [[pead]] — Post-earnings announcement drift scoring
- [[forensic-accounting]] — Sloan, Beneish, Altman financial checks
- [[quality-gates]] — Weak signal filtering modes
- [[adaptive-stops]] — ATR-based trailing stop sizing
- [[plugin-modes]] — Execution, exit, event risk, regime, correlation plugins
- [[hypothesis-ledger]] — Decision quality tracking
- [[hypothesis-cards]] — Pre-registered backtest cards scored from artifacts, not by the agent
- [[self-study]] — Automated trade outcome analysis
- [[settled-lessons]] — Today card that records keep / sharpen / revert without applying settings
- [[evolve-logic]] — Post-mortem feature → threshold tuner

## Configuration Reference

- [[schwab-api-keys]] — OAuth credentials and token encryption
- [[scanner-tunables]] — Scanner pipeline env vars
- [[plugin-modes-config]] — Plugin mode env vars
- [[feature-flags]] — Boolean toggles and mode switches
- [[saas-infrastructure]] — Database, Redis, auth, billing env vars

## APIs & Integrations

- [[local-dashboard-endpoints]] — Local FastAPI routes on https://127.0.0.1:8182
- [[saas-endpoints]] — SaaS multi-tenant routes
- [[tenant-dashboard-endpoints]] — Per-tenant API router

## Operations & Deployment

- [[local-ops-box]] — Dedicated mini PC: dashboard on 8182 + overnight backtests
- [[operator-desk]] — Scheduled scan, grade, and backtest brief on the local dashboard
- [[deployment]] — How to deploy (Render, Docker, manual)
- [[schwab-oauth-setup]] — OAuth setup runbook
- [[troubleshooting]] — Common issues and recovery
- [[validation]] — Validation pipeline and matrix
- [[canary-rollout]] — Controlled live testing process
- [[signal-quality-rollout]] — Quality gate promotion plan
- [[multi-sleeve-phased-build-plan]] — Multi-sleeve platform + research phase roadmap
- [[promotion-playbook]] — Signed off → shadow → live promotion process
- [[thirty-day-signal-cut-plan]] — 2026-10-09 to 2026-11-07: freeze the live stack, close top-N, decide correlation guard, harvest PEAD paper
- [[backtest]] — Historical replay harness (live-parity rules) plus the dashboard Backtest tab; full results catalog in `schwab_skill/docs/BACKTEST_CATALOG.md`
- [[backtest-intelligence-overlay]] — Historical attribution for shadow plugins
- [[backup-restore]] — Backup strategy, restore drills, and DR targets
- [[incident-response-saas]] — SaaS incident triage and escalation flow
- [[slo-alerting]] — SLI/SLO targets, alert thresholds, and error budget policy
- [[ops-excellence-loop]] — Drill cadence, pass/fail criteria, and follow-through

## Trade Verdicts

- [[trade-verdict-2026-10-20]] - Debate chair verdict: no trade (0 live signals, degraded data)
- [[trade-verdict-2026-10-21]] - Debate chair verdict: no trade (ALL/BIIB no demonstrable edge, degraded data)
- [[trade-verdict-2026-10-22]] - Debate chair verdict: no trade (UNP no edge; WELL positive EV but binary earnings; round 2 rescan: CHEF/CRM/SAIC, still no trade)
- [[trade-verdict-2026-10-23]] - Debate chair verdict: no trade (no live tested signal; JNJ dissent at half size; LTC vetoed)
- [[trade-verdict-2026-10-27]] - Debate chair verdict: no trade (no tested edge; PKG tracking-size dissent; both-signals edge corrected as lookahead)
- [[trade-verdict-2026-10-28]] - Debate chair verdict: no trade (12 WS-only names, none executable, nothing survives correction; unanimous)
- [[trade-verdict-2026-10-29]] - Debate chair verdict: no trade (degraded data; 12 WS-only names; CTAS only clean name but fails correction; unanimous)
- [[trade-verdict-2026-11-02]] - Debate chair verdict: no trade (late midday rescan, 12 names; INSW best at half size but tanker beta / stale signal; unanimous, 5/5)
- [[trade-verdict-2026-11-04]] - Debate chair verdict: no trade (OKTA/PTEN/DHR/RAL; DHR contested watch on a pullback to 230; unanimous, 5/5)
- [[trade-verdict-2026-11-11]] - Debate chair verdict: no trade (late debate; DHR/APPF clean WS; unanimous 3/3 after rebuttals, 4/5)
- [[trade-verdict-2026-11-13]] - Debate chair verdict: no trade (late debate; 7 WS names BIO/MRK/ANF/DHR/TOST/GME/MDT; unanimous 3/3 after rebuttals, 5/5, no fallback)
- [[trade-verdict-2026-11-16]] - Debate chair verdict: no trade (late debate; CACI/DHR/GME/TTEK WS; unanimous 3/3, 4/5; forced pick CACI; WMG confirmed but pass into 11-19 earnings)
- [[trade-verdict-2026-11-17]] - No trade, 5/5, unanimous after rebuttals; 8 WS names at 11-16 close (ANF/RVTY/SIG/SDGR/DHR/GME/EL/GILD); forced GILD quarter (7 sh, 167.58/156.76/189.22); equity $105.3k, GRPN 56%
- [[trade-verdict-2026-11-18]] - No trade, 5/5, unanimous after rebuttals; 8 WS names at 11-17 close (SDGR/SIG/ANF/RVTY/VEEV/APPF/EL/TTEK); forced VEEV quarter (4 sh, 288.41/270.99/323.25), exit 12-03 close; book ~2.5x equity
- [[trade-verdict-2026-12-01]] - No trade, 5/5, unanimous after rebuttals; 7 WS names at 11-30 close (PAYC/GME/COR/TOST/OPCH/COKE/COST); OPCH dropped cash deal; no forced pick adopted (quant COKE half only if SPY closes above SMA200); equity $88.0k
- [[trade-verdict-2026-12-02]] - No trade, 4/5; quant and backtester no trade, research dissents with MCK half; forced MCK quarter 1 sh @ 1044.68 / 997.79 / 1138.45 ($47); 8 WS names at 12-01 close; OPCH dropped cash deal; SPY back above SMA200
- [[trade-verdict-2026-12-03]] - No trade, 5/5, unanimous after rebuttals; MCK/COST/COKE (WS) + HAE/FDS (TB) at 12-02 close; OPCH dropped cash deal; forced MCK quarter 1 sh @ 1055.26 / 995.11 / 1175.56 ($60); corrects 12-02 MCK revisions
- [[trade-verdict-2026-12-04]] - No trade, 5/5, unanimous 3/3 after rebuttals (backtester bear side)
- [[trade-verdict-2026-12-25]] - No trade, 5/5, unanimous after rebuttals (research bear side); 51 names at 12-24 close, first list since gate reopened (SPY +0.43% over SMA200); forced AMG 1 sh @ 384.26 / 350.59 / 451.60 ($34); research dissent CME half

---

*This index is automatically maintained. Every new wiki page must be linked here.*

## Quant Logs

- [[quant-debate-2026-10-21]] - ALL/BIIB ATR stop/2R model, EV, sizing; live setup_confidence>45 test (inconclusive; uncapped in-sample version refuted)
- [[quant-debate-2026-10-22]] - UNP/SXT/WELL model, UNP earnings study and bear case; 221-signal day = Stage 2 not evaluated
- [[quant-debate-2026-10-23]] - 7-name EV ranking with liquidity/earnings flags; JNJ best
- [[quant-debate-2026-10-26]] - UTL (Unitil) quant numbers: EV +0.04R, TB history negative, earnings 11/2, pending trade 9f0ad8c3; verdict pass
- [[quant-debate-2026-10-27]] - 10-name scan-desk EV ranking (NTNX, TTEK, PKG top); PKG best at half size, backtester per-name history, outcome scoring of the 10-20 verdict
- [[quant-debate-2026-10-28]] - 12-name WS-only scan EV ranking (ELF, SONO, CTAS top); Holm/Bonferroni correction, per-name backtester WS history, bear-case no-trade vs trade, scoring of JNJ/SAIC/WELL/UTL/PKG; CTAS best-supported, case for no trade
- [[quant-debate-2026-10-29]] - 12-name WS-only EV ranking with the new earnings-in-hold rule; new HRB/FIZZ/DFIN, software gap (CRM fails uptrend), Holm correction; CTAS only candidate, lean no trade
- [[quant-debate-2026-11-02]] - 12-name midday-rescan EV ranking (INSW, KFY, DHR top); earnings half-size INSW/BDX, RGEN reported 10-27, Holm: nothing survives; lean no trade
- [[quant-debate-2026-11-04]] - OKTA/PTEN/DHR/RAL EV ranking, own ATR14, RAL post-earnings stretch, Holm: DHR best (.110), nothing survives; bear case, lean no trade
- [[quant-debate-2026-11-11]] - APPF/DHR WS longs at 11-10 close; DHR EV +0.33R [+0.02,+0.66], Holm .055 (misses); APPF falling SMA200 flag; equity $114.9k; lean no trade, DHR at cap only if taken
- [[quant-debate-2026-11-13]] - BIO/MRK/ANF/DHR/TOST/GME/MDT WS longs at 11-12 close; new stop-gap column + gap-adj EV; Holm best BIO .102 (fails close>SMA50), ANF .116, DHR .137: nothing clears; INSW n reconciliation (65 trend-state trades vs 21 WS events, 14 OOS); equity $116.0k; lean no trade, DHR at cap if forced
- [[quant-debate-2026-11-16]] - CACI/DHR/GME/TTEK WS longs at 11-13 close; every-day vs fresh(5-off) and 2015-21 vs 2022+ splits, quarter-block bootstrap, gap-adj EV; TTEK Holm .034 but 2022+ -0.07R; nothing clears; lean no trade, CACI at cap if forced; WMG confirmed 32.30 > 32.17 (half size into 11-19); equity $114.6k, GRPN 54.1%
- [[quant-debate-2026-11-17]] - ANF/RVTY/SIG/SDGR/DHR/GME/EL/GILD WS longs at 11-16 close; ATRs match, SDGR chair stop 1.23 ATR (above 2xATR); ANF/RVTY off template; no Holm < .05 (best ANF .155); no trade; GILD at cap if forced (29 sh, $314 risk); equity $105.3k, GRPN 56.0%
- [[quant-2026-11-16-book-gate-review]] - Book-gate finalist review (cap37/F1/F2/F3): all FAIL; agree with backtester 1-4; stored engine eras start mid-Oct (no 2020 crash/2022 bear); F3 pts<=30 mean ex-CR 1.20, P(worst>=1)=0.35, book Sortino trails SPY 5/5; helper ordering swings -82% to +110%
- [[quant-2026-11-17-clean-rerun-review]] - Clean book-gate rerun review (PR #69, next-open, Jan starts): base/cap20/cap25/cap30/F1 all FAIL; window PFs recomputed exactly, fixes verified; regime: SPY<SMA200 entry gate already in engine, SMA200 flip-exit worse, oracle flat in 2022+post-0629 tops at 1.07
- [[quant-2026-11-17-mom126-holdout-review]] - MOM126 top-10% R0 single-shot holdout review: FAIL all 4 legs (PF 0.99/0.86, Sortino 0.66 vs SPY 0.88/1.00 TR, Holm 1.0, DSR 0.47 at N=54); freeze hash, script hash and crash fix verified; 0.86 is slot-independent and the 150-trade book subset was lucky (94th pct of 1,000 random admissions); -44% MDD order-specific; entry-search audit verified except best DSR is 0.85 not 0.72; RQ blocks cut rebound winners (blocked PF 1.64/1.96)
- [[quant-2026-11-17-edge-search-review]] - Alt-edge search + timed-SPY (SMA200+RB) fallback review: search verified (56 variants, 0 finalists, best DSR 0.32 at N=288); freeze order clean (addendum criterion hashed 11:14:24 before IS); independent rebuild matches all 19 holdout trades and Sortino 0.848 / MDD -20.75%, no lookahead; gate FAIL stands; PF 5.75 is a capped n=3 artifact; -20.7% vs -25.4% inside noise (CI -6.9..+15.0 pts, Holm p~0.47); criterion unsound (27/27 neighbours pass); long-history MDD -36% vs -55% (2000-03), so rulebook's ~20% DD and R7 triggers are wrong; risk overlay, not alpha
- [[quant-2026-11-17-alloc-search-review]] - Allocation search (17 variants) VT20_10 vol-target holdout review: gate FAIL (dSortino +0.26 vs SPY, P 0.88/0.85, p 0.12/0.15, LB<0; Holm 1.0 over 16); freeze order, hashes and exact rebuild verified (9.46%/1.253/-12.59%), no lookahead (d-3 lag would fail cap); edge mostly lower exposure + 4% cash (const mix 72% 1.107, 60% 1.195; excess-of-cash +0.08); DD cut real (+11.9 pts, CI +3.0..+19.2); 1993-2026 approx MDD -26.7% (2000-02), -24.1% (2008) so no hard 20% cap; don't adopt as default, optional overlay at ~2 pts/yr
- [[quant-2026-11-18-insider-clusters-review]] - Insider buy clusters (SEC Form 4) V03 holdout + earnings-drift review: insider FAIL confirmed (exact 195-trade rebuild; PF 0.91/0.71, Sortino 0.26 vs SPY TR 0.99, P(<=SPY) 0.88, DSR 0.003 at N=326; IS raw p 0.44, Holm 1.0); freeze order + filing-date timing clean (entry F+2 sessions, 20/20 raw-row hand check); ~81% of clusters unmapped, small caps untested (scope limit); earnings-drift prereg hash + stop rule verified, no holdout output
- [[quant-2026-11-18-multiasset-review]] - Multi-asset diversification + trend (7 rules) V1 60/40 SPY/IEF holdout review: gate FAIL confirmed (Sortino 0.81 vs SPY TR 0.97 and 60/40 SPY/BIL 1.18, P(>mix) 0.02, CI below 0); hashes, freeze order and exact rebuild (all 7 train rows, holdout, 2008 diag) verified; equity-matched mix fair (train beta/vol-matched mixes 1.24/1.22 even harder); gap = 0.4 x (IEF - BIL), IEF -1.8%/yr vs BIL +3.9%/yr in 2022+; trend books are 2008 drawdown overlays, not edge
- [[quant-2026-11-18-live-audit-review]] - Live/paper audit review: replication exact (421 signals, pool +4.34% net vs SPY 20d, digest Sortinos/DDs, SPY-same-rows, system -0.229); evaluate_book = per-row ratio + serial chain (DD -66%/-48% vs about -2% for a daily EW book), not usable even as a relative ranking (score grows with number of longs); NEW: 10-06 replay cases duplicated (41 of 286 rows per prompt; dedup sel inst -1.12, fomo -0.49, MR +1.83, none significant); fixtures not in quarantine file; 12-03 gate unworkable (attributions have no decision field, 3 wks < 8); past tab verdicts stand
- [[backtester-tab-review-2026-12-22]] - tab-agent review backtest-0388716e179a: reject (agrees with quant); 0 live samples, negative Sortino on train (-0.28) and holdout (-7.13) on 12/8 longs, M=16 selection bias, meta-prefix prompt leak & max-8-positions conflict.
- [[backtester-tab-review-2026-12-18]] - tab-agent review backtest-af46217c36e5: reject (agrees with quant), 0 live attributions, lab holdout Sortino -7.12 on 11 longs, leaked LLM meta-prefix
- [[backtester-tab-review-2026-11-16]] - tab-agent review system-21fcfa1ea666: reject (agrees with quant), 0 shadow longs, scorer scores cash as -1.59%
- [[backtester-tab-review-2026-11-09]] - tab-agent review backtest-1fb6151c5509: rejected, shadow n=0 and prompt replaces tool role
- [[quant-debate-2026-11-18]] - BEAR side: SDGR/SIG/ANF/RVTY/VEEV/APPF/EL/TTEK WS longs at 11-17 close; 6/8 below SMA50 (pullback entries not worse, Fisher .17-.75); no Holm < .05 (best VEEV .054, TTEK .060); NO TRADE; forced VEEV half 8 sh $139 risk (earnings reaction s12, 19% gap-through); equity $103.4k, -68.6% from peak, gross 2.01x (RSKD doubled), NVDA+RSKD calls expire 11-20
- [[quant-2026-11-20-lasvegas-gp-sim]] - F1 Las Vegas GP Monte Carlo (200k sims, seed 20261121; PL form + Kalshi blend): pre-penalty win VER 23.4% (band 14-36%) vs Kalshi 40c; after grid penalties VER 26.5, RUS 19.5, NOR 14.1, ANT 8.3; podium/top-N miscalibrated; pole RUS 20.4, ANT 18.0 (vs 23c), VER 17.7, PIA 2.7 (vs 2c), HAD 2.0 (vs 3c); held VER-win YES EV -0.125/contract at 39c; scored 2026-11-22: market beat BASE on WIN (log 1.03 vs 1.33) and POLE (1.55 vs 1.71); VER won, ANT pole
- [[quant-debate-2026-12-01]] - PAYC/GME/COR/TOST/OPCH/COKE/COST WS longs at 11-30 close; COKE Holm .007 but 2022+/fresh bootstrap LBs < 0, COST fresh LB +0.11 but Holm .058; NO TRADE; forced COKE 22 sh $384 risk (cap binds); OPCH deal-pinned (ATR 0.10); SPY 732.92 < SMA200 733.60 (unadj); equity $88.0k (11-27), -73.3% from peak, GRPN stock gone, stock legs 0.98x, RSKD 23.8%; VEEV 11-18 pick never filled
- [[quant-debate-2026-12-02]] - PAYC/TMO/GME/MCK/COKE/COST/USPH/ZBH WS longs at 12-01 close; SPY 739.05 > SMA200 (733.89 unadj / 731.58 adj) so 12-01 COKE half would have been live and the engine gate allows 12-02 entry; MCK clears both bars (Holm .042, 2022+ LB +0.23); ticket MCK 4 sh $188 risk (cap binds); COKE n=93 / Holm .007 is all-years daily template, matched WS 2022+ is 6/19 EV -0.05; equity still $88.0k (11-27)
- [[quant-debate-2026-12-03]] - BEAR side: WS MCK/COST/COKE + TB HAE/FDS at 12-02 close (OPCH dropped); SPY 738.86 > SMA200 (734.17 unadj / 731.88 adj), gate open; no name has excess-vs-SPY LB > 0 (MCK T20 LB -0.43%, 60s -1.73%, Holm(5) .20; abs 13/21 Holm .034 but 2015-21 6/25 and the 11-02 onset trade already hit 2R); NO TRADE; forced MCK quarter 1 sh @1055.26, stop 995.11 (scan), tgt 1175.56, $60 risk, conviction 2/5; COST half (earnings 12-10, s7), FDS 1/7 TB, earnings 12-17 = s11 (12-03) / s10 (12-04)
- [[quant-debate-2026-12-04]] - CAKE/SWKS/UFPT/MCK/JKHY/ATR/COST/BSY/COKE WS longs at 12-03 close, scan stops (2R/60s at each name's own ATR multiple); SPY 739.18 > SMA200 (734.43 unadj / 732.18 adj); no excess-vs-SPY LB > 0 (MCK T20 LB -0.37%, 60s -1.96%, Holm(9) T20 .34; abs 15/21 Holm .0036); SWKS 0/13, JKHY/BSY 60s excess significantly < 0; NO TRADE 2/5; forced MCK quarter 1 sh @12-04 open, stop 994.25, tgt 1176.08, $61 risk; COST half (earnings 12-10, s5-6)
