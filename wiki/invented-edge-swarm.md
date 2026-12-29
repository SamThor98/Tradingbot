---
source: schwab_skill/docs/INVENTED_EDGE_SWARM.md
created: 2026-12-21
updated: 2026-12-21
tags: [research, backtest, edge, hypothesis]
---

# Invented-edge swarm

> Five unused mechanisms scored on the point-in-time S&P 1500. None passed development. Holdout unread.

## Why these books

Three-minds, Stage 2 v2/v3, PEAD/earnings-drift, sector rotation, and RSI2 already failed their bars. This swarm locked five mechanisms that those searches did not use: S&P 1500 deletion bounce, addition drift, share-count shrink, low asset growth plus gross profitability, and a pullback after an O'Neil C/A filing. A monthly random book is the engine control.

Rules: `schwab_skill/docs/INVENTED_EDGE_SWARM.md`. Numbers: `schwab_skill/research/out/invented_edge_swarm.json`. Command: `python scripts/run_invented_edge_swarm.py --data-dir ../data/eodhd/compact --sec-zip ../data/sec/companyfacts.zip --windows development --out research/out/invented_edge_swarm.json`.

Live book remains `stage2_pts52w_cap37` in [[hypothesis-cards]] / `signal_edge_ledger.json` (PF mean 1.2137, worst era 1.1054). Plugin LIVE is `regime_v2_only`. This swarm did not change the scanner.

## Pass bar

Average R >= 0.3, profit factor >= 1.4, at least 100 closed trades, 2x-slippage average R not negative. Development entries 2012-04-01 to 2019-12-31. Holdout stays unread unless a book passes development.

## Development results

| Book | Trades | Avg R | PF | 2x slip | Pass |
|---|---|---|---|---|---|
| deletion_bounce | 100 | -0.095 | 0.74 | -0.129 | no |
| addition_drift | 399 | -0.024 | 0.94 | -0.060 | no |
| buyback_shrink | 283 | 0.183 | 1.39 | 0.151 | no |
| conservative_compounder | 294 | 0.153 | 1.25 | 0.121 | no |
| eps_beat_pullback | 407 | -0.019 | 0.94 | -0.057 | no |
| monthly_random (control) | 281 | 0.225 | 1.52 | 0.192 | no |

The random control beat both balance-sheet books. Index events and the earnings pullback lost money. No holdout run.

## Related Pages

- [[hypothesis-cards]] — Pre-registered backtest cards; this swarm was not filed as a card
- [[pead]] — Live PEAD enrichment; the pullback book is a separate research entry
- [[stage-2-analysis]] — Live Stage 2 scanner, unchanged
- [[hypothesis-ledger]] — Decision-quality ledger, separate from this replay

---

*Last compiled: 2026-12-21*
