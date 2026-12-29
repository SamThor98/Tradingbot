---
source: Brain/Config/Feature Flags.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [config, features, flags]
---

# Feature Flags

> Boolean toggles and mode switches that enable/disable system capabilities.

## Execution Control

| Env Var | Default | Description |
|---------|---------|-------------|
| `EXECUTION_SHADOW_MODE` | false | Compute but don't submit orders |
| `PAPER_TRADING_ENABLED` | false | Alias for shadow mode |
| `LIVE_TRADING_KILL_SWITCH` | false | Platform-wide trading halt |
| `USER_TRADING_HALTED` | false | Per-user trading pause (SaaS) |
| `LIVE_TRADING_KILL_SWITCH_BLOCKS_EXITS` | false | Also block SELL orders when the kill switch is on |

## Data Quality

| Env Var | Default | Description |
|---------|---------|-------------|
| `DATA_QUALITY_EXEC_POLICY` | off | `off`, `warn`, or `block_risk_increasing` |
| `DATA_QUOTE_MAX_AGE_SEC` | 600 | Mark quote stale after N seconds |
| `DATA_BAR_MAX_STALENESS_DAYS` | 7 | Mark daily bars stale after N days |
| `DATA_EDGAR_MAX_AGE_HOURS` | 72 | Flag old SEC cache entries |
| `DATA_CROSSCHECK_ENABLED` | false | Compare Schwab vs yfinance quotes |
| `DATA_CROSSCHECK_MAX_REL_DIFF` | 0.012 | Relative quote difference that triggers a conflict |

## SEC Enrichment

| Env Var | Default | Description |
|---------|---------|-------------|
| `SEC_ENRICHMENT_ENABLED` | true | Enable SEC enrichment |
| `SEC_TAGGING_ENABLED` | true | Attach SEC tags to signal payloads |
| `SEC_SHADOW_MODE` | true | SEC score hints diagnostics-only |
| `SEC_SCORE_HINT_ENABLED` | false | Apply SEC hints to ranking |
| `SEC_CACHE_HOURS` | 12 | SEC cache TTL |
| `EDGAR_USER_AGENT` | `SchwabTradingBot contact@example.com` | SEC request user-agent; values shorter than 12 chars or without `@` fall back to the default |

## SEC Filing Analysis

| Env Var | Default | Description |
|---------|---------|-------------|
| `SEC_FILING_ANALYSIS_ENABLED` | true | Enable filing analysis endpoints |
| `SEC_FILING_COMPARE_ENABLED` | true | Enable compare endpoints |
| `SEC_FILING_CACHE_HOURS` | 24 | Filing text cache TTL |
| `SEC_FILING_MAX_CHARS` | 120000 | Max chars per filing |
| `SEC_FILING_MAX_COMPARE_ITEMS` | 2 | UI/API compare item limit |
| `SEC_FILING_LLM_SUMMARY_ENABLED` | true | Optional LLM summaries |

## Advisory Model

| Env Var | Default | Description |
|---------|---------|-------------|
| `ADVISORY_MODEL_ENABLED` | true | Enable advisory scoring |
| `ADVISORY_MODEL_PATH` | `advisory_model_v1.json` | Model artifact path (relative to skill dir or absolute); loader also falls back to `artifacts/advisory_model_v1.json` |
| `ADVISORY_CONFIDENCE_HIGH` | 0.62 | High-confidence threshold for calibrated P(up_10d) |
| `ADVISORY_CONFIDENCE_LOW` | 0.52 | Medium-confidence threshold |
| `ADVISORY_REQUIRE_MODEL` | false | Fail validation if model missing |

## Hypothesis Ledger

| Env Var | Default | Description |
|---------|---------|-------------|
| `HYPOTHESIS_LEDGER_ENABLED` | false | Enable hypothesis recording |
| `HYPOTHESIS_SCORE_HORIZONS` | 1,5,20 | Scoring horizons (trading days) |
| `HYPOTHESIS_SELF_STUDY_MERGE` | false | Include in self-study output |
| `HYPOTHESIS_PROMOTION_GUARD_ENABLED` | false | Gate promotions on hit rate |
| `HYPOTHESIS_PROMOTION_MIN_N` | 30 | Minimum scored outcomes |
| `HYPOTHESIS_PROMOTION_MIN_HIT_RATE` | 0.45 | Minimum combined hit rate |
| `SELF_STUDY_MODE` | off | `off` / `shadow` / `live` conviction floor. Demo seeds and <30 round trips are refused. Legacy `SELF_STUDY_ENABLED=true` maps to live when MODE is unset |

See [[self-study]].

## Forensic & PEAD

| Env Var | Default | Description |
|---------|---------|-------------|
| `FORENSIC_ENABLED` | true | Enable forensic accounting |
| `FORENSIC_FILTER_MODE` | shadow | off/shadow/soft/hard |
| `PEAD_ENABLED` | true | Enable PEAD scoring |
| `GUIDANCE_SCORE_ENABLED` | true | Enable guidance tone scoring |

## Discord Alerts

| Env Var | Default | Description |
|---------|---------|-------------|
| `DISCORD_WEBHOOK_URL` | (unset) | Discord webhook URL; alerts are skipped when unset |
| `DISCORD_USER_ID` | (unset) | User ID mentioned on error-level alerts; also the only authorized Discord operator (unset fails closed) |
| `ALERT_MIN_CONVICTION` | 20 | Min conviction for any alert |
| `ALERT_PING_CONVICTION` | 50 | Conviction threshold for @ping |
| `ALERT_PING_SCORE` | 60 | Score threshold for @ping |

## Probabilistic ranking (research)

| Env Var | Default | Description |
|---------|---------|-------------|
| `PROB_RANK_MODE` | off | `off` / `shadow` / `live` — ML ranker; **KEEP SHADOW** locked 2026-07-18 (do not set live) |
| `PROB_RANK_MODEL_DIR` | (empty) | Path to model dir; else newest under `research_store/models/` |
| `PROB_RANK_TOP_N` | 5 | Keep count when mode=`live` |
| `PROB_RANK_INCLUDE_SHAP` | false | Attach local SHAP contributors (slower) |
| `PROB_RANK_SIZING_MODE` | equal | `equal` or `edge_vol` (edge×confidence/vol) |
| `PROB_RANK_MAX_POSITION` | 0.25 | Max day-book weight per name (edge_vol) |
| `PROB_RANK_MAX_SECTOR` | 0.40 | Max day-book weight per sector |
| `PROB_RANK_KELLY_CAP` | 0.25 | Kelly-style size multiplier cap |

See [[probabilistic-ranking-research-architecture]].

## Analog overlay (research)

| Env Var | Default | Description |
|---------|---------|-------------|
| `ANALOG_OVERLAY_MODE` | shadow | `off` / `shadow` / `live` — winner-neighborhood k-NN; **live is refused** |
| `ANALOG_OVERLAY_ARTIFACT` | (empty) | Optional path; else `research_store/models/analog_library.json` |
| `ANALOG_OVERLAY_K` | 40 | Neighbor count (Euclidean in normalized space) |
| `ANALOG_OVERLAY_MIN_N` | 20 | Below this, shrink toward the era prior and mark `analog_thin` |

See [[analog-overlay]].

## Ranking readouts (research)

| Env Var | Default | Description |
|---------|---------|-------------|
| `CONFIDENCE_RANK_MODE` | shadow | `off` / `shadow` / `live` — survival readout in the Rank cell; **live is refused** |
| `CONFIDENCE_RANK_ARTIFACT` | (empty) | Optional path; else `research_store/models/scan_confidence.json` |
| `EXTENSION_SORT_MODE` | shadow | `off` / `shadow` / `live` — inverted `pts_52w` stamp; **live is refused**; does not change `SCAN_LIVE_SORT_KEY` |
| `PEAD_EXTENSION_DROP_MODE` | shadow | `off` / `shadow` / `live` — PEAD-only mark when `close_vs_sma200_pct` ≥ 0.2028; **live is refused**; Stage 2 and `both` are not stamped; the row stays on the scan |

See [[scan-confidence]].

## Related Pages

- [[scanner-tunables]] — scanner-specific tunables
- [[plugin-modes-config]] — plugin env vars
- [[guardrails]] — kill switches
- [[signal-scanner]] — where flags take effect
- [[self-study]] — conviction-floor ladder
- [[probabilistic-ranking-research-architecture]] — research platform
- [[analog-overlay]] — winner-neighborhood shadow score
- [[scan-confidence]] — survival readout; live ranking is inverted on this book

---

*Last compiled: 2026-12-21*
