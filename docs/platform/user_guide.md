# Old Logan Capital user guide

This dashboard is a research desk. Use it to gather connected facts for an investment thesis. Nothing on these screens is proven live alpha, and nothing here places an order.

## Three-minute thesis workflow

1. **Check macro and the IWM gate.** Open Market Terrain and the IWM 200-day check. If IWM is below its 200-day average, treat new small-cap ideas as research-only until the tape improves.
2. **Spot candidates.** Use Today’s scan, Ready Bench, and later Idea / Synapse lists as questions, not recommendations.
3. **Deep-dive one ticker.** Open the company file and Ticker Hub. Read price, capital flow, personality, filings, catalysts, dilution, Form 4, 13F, and short interest together.
4. **Stress-test in Signal Lab / Backtest.** Keep point-in-time dates, the 2020+ holdout seal, the multiple-testing count, and the top-5-removed check in view.
5. **Log the call.** Use the catalyst journal: Took or Passed, why, and the four-pillar score. Write the call before the outcome is known.

## Screens and why they exist

The dashboard has six top-level tabs: Today, Research, Intel, System, Backtest, and Ticker Hub. Signal Lab, Ideas, and a fuller journal may still land as later surfaces; the purpose of each surface stays the same.

| Screen | What it tells you | How to use it for a thesis |
| --- | --- | --- |
| Today | What changed, what is waiting, and whether data clocks are healthy | Start here. Do not promote a name while blockers or stale quotes are visible. |
| Research | Portfolio, company files, filings, map, edge evidence, valuation | Gather facts. Missing values stay blank. Do not fill a gap with a story. |
| Intel | Conviction, volatility, and options context | Use after the equity thesis as a risk check, not as a substitute for the four pillars. |
| System | Health, calibration, heartbeat, Schwab connect | If System is degraded, pause. A broken feed is not a market signal. |
| Backtest | Historical studies, research OS, catalyst journal | Ask whether a rule survived honest history. A pretty curve is not live proof. |
| Ticker Hub | Every cached stream for one ticker, each with an as-of stamp | Look for agreement across streams and for conflicts such as dilution into a breakout. |
| Ideas | Scanner, bench, pillar, catalyst, and synapse candidates | Every row is a lead. Rank is not a recommendation. |
| Signal Lab | Forward returns versus SPY, IWM, and RSP | Read sample size and the honesty checks before keeping an idea. |
| Catalyst Journal | Took / Passed, reason, later outcomes | Score the process, not a single lucky name. |

Research sub-tabs (Brief, Company, Map, Edge, Guide, Market Terrain, Valuation, and the rest) are different views of the same desk. Guide is a read-only loop. Edge shows stored historical evidence and prospective readiness; neither is a promotion.

## How to read the four pillars

1. **Capital flowing in.** Heavy up-day volume, key levels eaten with ease, insider buying at low weight, and the stock’s short-term personality.
2. **Price action confirms.** The chart should agree with the story, not just the headline.
3. **Catalyst significance.** Tier 1 binary or Tier 2 major events can carry Pillar 3. Tier 3 is minor. Tier 4 noise does not count.
4. **Business about to inflect.** Revenue accelerating, margins turning up, or losses narrowing, using figures that were knowable on the as-of date.

A name can be interesting with two pillars. A high-confidence thesis wants all four, plus a written invalidation.

## How to read statistical guardrails honestly

- **Point-in-time (PIT).** Use a fact only after it was public. Filing date beats period-end date.
- **2020+ holdout seal.** Do not retune on 2020+ returns and then call that window a holdout. Once peeked, it is examined history.
- **Multiple testing / Bonferroni.** Every extra variation raises the chance of a lucky winner. Count the tests. A Bonferroni haircut divides 0.05 by the number of tries.
- **Top-5-removed robustness.** Drop the five best winners and recompute. If the result collapses, outliers were carrying the average.
- **Sample size.** A handful of events is a story, not a measurement. Signal Lab treats small samples as insufficient.
- **Survivorship.** A universe of today’s survivors flatters history. Prefer a survivorship-safe membership list.
- **Unknown is not zero.** A missing count stays Unknown. `UNMEASURED` is not a pass. Plugin LIVE stays `regime_v2_only` until a signed promotion.

Never treat a research verdict of `CANDIDATE_FOR_FORWARD_TEST` as proven live alpha.

## Other terms you will see

- **Form 4 cluster buy.** Several insiders bought on the open market in a short window. Useful as a low-weight Pillar 1 clue.
- **13F institutional flow.** Quarterly holdings, delayed. Confirms a slower ownership story.
- **FINRA days-to-cover.** Short interest divided by average volume.
- **Dilution warning.** Share count rising. Price strength plus dilution is a conflict.
- **Ready-Bench zones.** Watch-list names and the price areas where the thesis is still intact. A wider Tier 1 stop is a gap-risk note, not an order ticket.

## Empty, stale, and missing data

If a panel says no data yet, unavailable, or Unknown, stop. Do not invent a price, a filing, or a backtest result. Check System, then retry. Fail-closed is the correct research state.
