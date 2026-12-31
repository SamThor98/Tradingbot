---
source: schwab_skill/config/catalyst_tiers.json, schwab_skill/config/ready_bench.json, schwab_skill/core/catalyst_tiers.py, schwab_skill/core/research_brief_pillars.py, schwab_skill/core/research_briefs.py, schwab_skill/core/capital_flow_scanner.py, schwab_skill/core/stock_personality.py, schwab_skill/core/catalyst_scorecard.py, schwab_skill/core/stage2_forward_scorecard.py, schwab_skill/core/iwm_gate.py, schwab_skill/core/ready_bench.py
created: 2026-12-31
updated: 2026-12-31
tags: [wave5, research, operator, pillars, display]
---

# Wave 5 Four-Pillar Operator Guide

> Display and research only. These surfaces rank evidence for Sam Thoresen. Order placement, scan changes, and live-trading approval stay off.

Open the local operator dashboard at **https://127.0.0.1:8182/** (`python scripts/start_local_dashboard.py`). Missing inputs stay **Unmeasured**. Empty books are not a measurement.

## Four-Pillar Edge Overview

Research Briefs score four pillars 1–5. A pillar **passes** at score **4 or 5**.

| # | Pillar | What it asks |
|---|--------|----------------|
| 1 | Capital flows in | Is money actually accumulating in the name? |
| 2 | Price action confirms | Is the tape in a Stage 2-style uptrend versus SPY? |
| 3 | Catalyst significance | Is there a Tier 1–2 event that can move revenue or earnings? |
| 4 | Business about to inflect | Are quarterly operating numbers turning up? |

**Verdict rule.** The brief prints **All four pass with high confidence** only when:

1. No instant-pass rule is triggered.
2. All four pillars score ≥ 4.
3. Sam confidence is high: integer **4 or 5**, or the word `high`.

Sam confidence is a 1–5 operator mark (`GET /api/research-briefs/{ticker}?sam_confidence=4`). Words map as `low=2`, `medium=3`, `high=5`. High confidence means 4, 5, or `high`. Instant-pass wins over the four-pillar verdict.

Pillar 3 can pass only on Tier 1–2. Tier 4 never counts as a catalyst.

## Pillar 1 — Capital Flows In

Default provider is cached daily OHLCV plus local Filing Intel (`ohlcv_daily_v1`). Weights: heavy up-day volume **0.50**, key levels **0.28**, stock personality **0.17**, Form 4 **0.05**. The primary signal is heavy up-day volume. If that sub-item is unmeasured, Pillar 1 stays unmeasured.

### (a) Heavy up-day volume (primary)

Read the 20-day and 50-day windows:

- **20d / 50d up/down volume ratio** — up-day volume divided by down-day volume.
- **Up vol vs 50d avg** — average up-day volume versus the 50-day average volume.
- **Accumulation days** — up close with volume above the prior day **or** above **1.2×** the 50-day average. Distribution days are the down-close mirror.

Pass-quality prints need a 20d ratio ≥ 1.2, accumulation days ≥ distribution days, and either a 50d ratio ≥ 1.1 or up-vol vs 50d avg ≥ 1.0. A 5 needs 20d ≥ 1.5, 50d ≥ 1.3, up-vol vs 50d ≥ 1.1, and accumulation days strictly above distribution days.

### (b) Key levels eaten with ease

A pivot/base high (radius 5) is a candidate. A breakout needs a close above that level on volume above the 50-day average **as of that session**. The next **5** sessions must keep closes at or above the level. Pullback ≤ **4%** is labeled **eaten with ease**. Pullback ≤ **6%** that still holds is labeled **held**. A close back under the level fails the attempt.

### (c) Form 4 insider buying

Low weight. Labeled **usually noise**. Open-market buys (`code=P`) can lift the sub-item to 3 or 4. Form 4 never prints a 5. Missing local Form 4 rows stay unmeasured.

### (d) Stock personality

Reads behavior at levels, pullback depth, gap behavior, and close-location value (CLV). Research Briefs use daily bars and fall back to `daily_fallback` when no local minute cache is present. The dedicated personality panel currently always uses daily bars. Both payloads carry: `TODO: wire read-only intraday/minute bar history when available`.

## Pillar 2 — Price Action Confirms

Seven checks, one point each:

1. Stage 2 flag
2. Close above the 50-day SMA
3. Close above the 200-day SMA
4. 50-day SMA above the 200-day SMA
5. 20-session excess return versus SPY is positive
6. 20-day mean CLV ≥ 0.55
7. 20-day average pullback from swing high ≤ 8%

Score 5 needs 6–7 checks. Score 4 needs 5 checks. Incomplete SMA history stays unmeasured. See [[stage-2-analysis]].

## Pillar 3 — Catalyst Significance and Tiers 1–4

Pillar 3 scores how directly Filing Intel events hit revenue or earnings, then applies the tier gate. **Pillar 3 can only pass on Tier 1–2.**

| Tier | Name | Pillar 3 | Counts as catalyst | Dip buy |
|------|------|----------|--------------------|---------|
| 1 | Binary / Transformational (`T1 Binary`) | eligible | yes | allowed |
| 2 | Major Scheduled (`T2 Major`) | eligible | yes | allowed |
| 3 | Minor Scheduled (`T3 Minor`) | cannot pass | yes | allowed |
| 4 | Noise (`T4 Noise — dip buy banned`) | cannot pass | never | **banned** |

Tier 1 examples: Phase 3 readouts, FDA / PDUFA decisions, acquisition / buyout, a contract worth a large share of revenue. Tier 2: earnings (10-Q / 10-K / 8-K Item 2.02), guidance raises or cuts, major contract or customer wins, Phase 2 data. Tier 3: investor days, conferences, product launches without numbers. Tier 4: analyst price-target changes, rating changes, soft news / press fluff. Soft-news text also bans the dip buy.

### How to edit `schwab_skill/config/catalyst_tiers.json`

This file is Sam-editable. Keep `version`, `hard_rules`, and the four `tiers` rows. Edit `catalyst_types`, `form_types`, `keywords`, and `examples` to retag events. Leave `hard_rules.pillar3_eligible_tiers` as `[1, 2]`, `tier4_counts_as_catalyst` as `false`, and both dip-buy bans as `true`. Optional override path: `CATALYST_TIERS_CONFIG_PATH`. Classification prefers an explicit tier, then catalyst type, then form type, then keyword text. The lowest matching tier wins.

### Filing Intel tier badges

Filing Intel events carry `catalyst_tier` and `catalyst_tier_label`. The Filings panel (`?section=filings`) prints badges **T1 Binary**, **T2 Major**, **T3 Minor**, and **T4 Noise — dip buy banned**. Research Briefs and the Catalyst Journal reuse the same labels.

## Pillar 4 — Business About to Inflect

Pillar 4 replaced **Quality Growth** after DFTX, ATEX, and LQDA. Those names were real winners for this book and failed the old quality-growth screen. The question now is whether the business is about to inflect, scored point-in-time from cached EDGAR/XBRL quarterly history.

Four signals (weights in `pillar4_inflection.criteria`):

1. `revenue_growth_accelerating_qoq` (0.30) — latest QoQ revenue growth above the prior QoQ print
2. `margin_inflecting_up` (0.25) — gross or operating margin inflecting upward
3. `losses_narrowing_to_profitability` (0.25) — losses narrowing, or a turn to profit
4. `hard_catalyst_trajectory_change` (0.20) — a Tier 1–2 catalyst that could change the revenue trajectory

Fewer than three quarterly revenue points leaves Pillar 4 unmeasured. Legacy CSV key `pillar_quality_growth` still loads; the live key is `pillar_business_inflection`. UI label: **Business about to inflect** / **P4 Inflection**. Quarterly series come from cached companyfacts. See [[companyfacts-pricing]].

### Instant-pass rules

Any triggered rule forces **INSTANT PASS**:

| Rule | Trigger |
|------|---------|
| `shrinking_revenue` | YoY revenue growth `< 0` |
| `heavy_dilution` | YoY diluted shares `> 5%`, or a filing dilution flag |
| `weak_sector` | Sector 21-session return lags SPY |
| `extended_above_50d` | Last close more than **15%** above the 50-day SMA |

**Tier 1 exemption for `shrinking_revenue`.** When `catalyst_tier == 1`, shrinking revenue is marked `exempted: true` with detail `Exempted: Tier 1 catalyst pending` and does **not** trigger instant pass. Use this for pre-revenue names with a pending binary catalyst. The other three instant-pass rules have no Tier 1 exemption.

## Tier 1 Wider Stop (−25%) and 0.48× Risk-Adjusted Sizing

Display and planning only. The 2% risk rule stays intact.

Normal plan: **−12%** hard stop, **1.0×** size, **2%** risk per trade. Tier 1 plan: **−25%** hard stop and **0.48×** size (`round(12/25, 2)`), so dollar risk matches a −12% stop at normal size. Starter fraction becomes `0.5 × 0.48 = 0.24`. Add fraction becomes `0.25 × 0.48 = 0.12`. Tiers 2–4 stay at −12% and 1.0×.

DFTX fell 20.5% before the later run; the −25% Tier 1 stop is the planning room for that path. Ready-Bench and Research Briefs both show `stop_and_sizing_plan` labeled **Display & planning only — no order execution**.

### How to edit the stop and size

In `schwab_skill/config/catalyst_tiers.json`, Tier 1 row: `hard_stop_pct: -25.0`, `size_scale_vs_normal: 0.48`. Top-level: `risk_rule_pct: 2.0`, `default_hard_stop_pct: -12.0`.

In `schwab_skill/config/ready_bench.json` rails: `risk_per_trade_pct: 2.0`, `default_hard_stop_pct: -12.0`, `tier1_hard_stop_pct: -25.0`, `tier1_size_scale: 0.48`. Optional per-ticker `catalyst_tier` on a bench row selects the Tier 1 plan. Keep the two files aligned.

## Operational Panels and Endpoints

All of these routes are read-only display. Local dashboard: https://127.0.0.1:8182/.

| Panel | Deep link | Endpoint | What to read |
|-------|-----------|----------|--------------|
| Ready-Bench Desk | `?section=ready-bench` | `GET /api/ready-bench` | B0_IWM rails, 4–6 slots, starter/add plan, tier-matched stop and size. Optional `as_of=YYYY-MM-DD`. |
| IWM Gate Tile | `?section=iwm-gate` | `GET /api/iwm-gate` | IWM close vs 200-day SMA. `RISK_ON` when IWM ≥ SMA; `CASH` when IWM is below the SMA. Missing history stays unavailable. Default `history_days=60`. |
| Research Briefs | `?section=research-briefs` | `GET /api/research-briefs/{ticker}` | Four pillars, instant-pass, Sam confidence, verdict, stop/size plan. List: `GET /api/research-briefs`. |
| Capital-Flow Universe Scanner | `?section=capital-flow-scanner` | `GET /api/capital-flow-scanner` | Latest Pillar 1 universe rank from local parquet. Nightly after **6:00 PM CT** on weekdays. Close blackout 3:00–4:45 PM CT. |
| Stock Personality | `?section=stock-personality` | `GET /api/stock-personality/{ticker}` | 20d/60d level behavior, pullback depth, gaps, CLV. Daily fallback + intraday TODO. |
| Catalyst Journal | `?section=catalyst-scorecard` | `GET /api/catalyst-journal` | First read after **24** resolved calls. `theme_watch` rows stay off the score. All-four-high split. |
| Stage 2 v4 Forward Scorecard | `?section=stage2-forward` | `GET /api/stage2-forward-scorecard` | Paper ledger. Target **10** closed trades. Kill checks: drawdown **≥ 18.8R**, loss streak **> 11**. |

Ready-Bench sits under B0_IWM: long-only when IWM ≥ 200-day SMA, else 100% cash. The IWM tile is the dedicated gate readout. Capital-flow `POST /api/capital-flow-scanner/run` rebuilds the local snapshot from cache and still places no order. Catalyst Journal mean excess vs SPY stays hidden until 24 non-theme calls have resolved. All-four-high requires every pillar score in 4–5, Sam confidence high, and a catalyst other than Tier 4. Stage 2 forward paper stays a paper-and-display scorecard.

## Related Pages

- [[research-desk]] — Research workspace that hosts briefs, flow scan, and personality
- [[webapp-dashboard]] — Local dashboard on port 8182
- [[frontend-route-contract]] — `?section=` aliases for Wave 5 panels
- [[local-dashboard-endpoints]] — Broader local API catalog
- [[stage-2-analysis]] — Stage 2 trend qualification used by Pillar 2
- [[companyfacts-pricing]] — Cached SEC XBRL companyfacts used by Pillar 4
- [[quality-gates]] — Scan quality gates; Wave 5 pillars stay display-only

---

*Last compiled: 2026-12-31*
