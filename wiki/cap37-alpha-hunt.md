---
source: schwab_skill/validation_artifacts/cap37_inv_score_shadow.json
created: 2026-12-22
updated: 2026-12-22
tags: [research, signal-edge, ranking, exits]
---

# Cap37 alpha hunt

> Frozen `stage2_pts52w_cap37` counterfactual: live `signal_score` ranking is the wrong tail, and VCP invalidation cuts the book.

## Ledger baseline

`signal_edge_ledger.json` book `bare_pts52w_cap37`: PF mean 1.2137, worst era 1.1054, n=15994. Plugin LIVE is `regime_v2_only`. Live sort stays `signal_score`.

## Measured arms (2026-12-22)

Walk-forward p76 fits the cutoff on the other eras. Exit arms replay 15/40 grace on trades with price-cache history.

| Arm | n | PF mean | Worst era |
|---|---:|---:|---:|
| stored, take every trade | 15994 | 1.2137 | 1.1054 |
| stored, daily top 5 by `signal_score` | 8600 | 1.1710 | 1.0588 |
| stored, walk-forward p76 inverted `pts_52w` | 3835 | 1.3251 | 1.2073 |
| stored, walk-forward p76 inverted `signal_score` | 3823 | 1.3686 | 1.1949 |
| grace 15/40 replay | 15804 | 1.3900 | 1.2111 |
| grace, skip VCP invalidation | 15804 | 1.4483 | 1.2168 |
| skip VCP + walk-forward p76 inverted `signal_score` | 3778 | 1.6485 | 1.3814 |

`pts_sma` is 0 on every cap37 trade, so `signal_score` is `pts_52w` plus `pts_volume`. Spearman correlation of `signal_score` with `pts_52w` is 0.918.

Stacked-arm era PFs: bear_rates 1.3814, crash_recovery 2.008, late_bull 1.817, recent_current 1.4178, volatility_chop 1.6181.

Week-block pooled PF interval for the stacked arm: 1.2934 to 1.8396. Take-every pooled interval: 1.0776 to 1.33. The intervals overlap, so this is shadow evidence.

## What stays live

`SCAN_LIVE_SORT_KEY` stays `signal_score`. Exit manager settings stay unchanged. A shadow-ready counterfactual is not a promotion.

## Related Pages

- [[signal-ranking]] — live sort and shadow inverted `pts_52w`
- [[scan-confidence]] — earlier finding that top `signal_score` loses to taking every trade
- [[invented-edge-swarm]] — unused-mechanism swarm that found no development pass
- [[hypothesis-cards]] — promotion still needs a signed ledger

---

*Last compiled: 2026-12-22*
