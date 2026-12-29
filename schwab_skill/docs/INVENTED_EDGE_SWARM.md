# Invented-edge swarm (research only)

No orders, no broker calls, no Discord. Live scanner, config, and plugin modes are
unchanged. Rules below were written before any development or holdout score.

The live book in `signal_edge_ledger.json` is still `stage2_pts52w_cap37`
(PF mean 1.2137, worst era 1.1054). Plugin LIVE is `regime_v2_only`. Three-minds,
Stage 2 v2/v3, PEAD/earnings-drift, sector rotation, and RSI2 already failed their
own bars. This swarm does not retune those books. Holdout 2020+ stays unread until
a book passes development.

## Data

- Universe: point-in-time S&P 1500 (`data/eodhd/compact/membership_sp1500.csv`),
  delisted names included. Compact bars start 2011-01-03.
- Prices: EODHD split-adjusted, not dividend-adjusted.
- Earnings: filed-date SEC EPS from `research/sec_eps_book.py`.
- Balance sheet: filed-date SEC `Assets`, shares outstanding, and gross profit
  (reported `GrossProfit`, else revenue minus cost of revenue) from
  `data/sec/companyfacts.zip`. A value counts only from its filing date.

## Shared engine

- Signal on the completed close. Fill at the next open.
- Stop gapped through fills at the open. Otherwise a low through the stop fills
  at the stop.
- 15 bps per side; stress 30 bps.
- 0.75% of equity at risk per trade. 6% heat cap. At most 5 new names a day,
  highest priority first.
- Liquidity on the signal day: close >= $10, prior-50-session dollar volume
  >= $10M, at least 252 bars.
- Development entries 2012-04-01 to 2019-12-31; open names liquidated at the
  2019-12-31 close. Holdout entries 2020-01-01 onward, scored only after a
  development pass.
- Pass (a window): average R >= 0.3, profit factor >= 1.4, >= 100 closed trades,
  average R at 2x slippage not negative. A book needs both windows.

## Locked books

Each book is one mechanism. Comparison books are reported, not chosen from.

| Book | Mechanism | Entry | Hold | Stop | Priority |
|---|---|---|---|---|---|
| `deletion_bounce` | Index funds dump names that leave the S&P 1500; the forced sale overshoots | First session after the union membership end date (membership is inclusive of the end date), if the name is not a 1500 member that day and no new 1500 spell starts within 5 calendar days | 21 sessions | 8% under the signal close | prior-50 dollar volume |
| `addition_drift` | Index buying around an S&P 1500 add | First session on or after the union membership start date, if the name is a member that day. Pre-history starts (blank start) are skipped | 21 sessions | 8% under the signal close | prior-50 dollar volume |
| `buyback_shrink` | Net share issuance anomaly: firms that shrink the share count outperform | First session of each month. Current member. Shares outstanding down at least 3% versus the share count about a year earlier, both known from filings. Close above the 200-day average | 63 sessions | 10% under the signal close | size of the share-count decline |
| `conservative_compounder` | Low asset growth plus gross profitability (Cooper / Novy-Marx) | First session of each month. Current member. YoY asset growth <= 5%. Gross profit / assets at or above that day's member median among names with both figures. Close above the 200-day average | 63 sessions | 10% under the signal close | gross profit / assets |
| `eps_beat_pullback` | Three-minds holdout edge sat in O'Neil C/A; this buys a pullback after the filing instead of a breakout chase | O'Neil C/A passes on the filing date (quarterly EPS > 0 and up >= 25% YoY, or a loss turning to a profit; TTM EPS > 0 and above the year-ago TTM). Within 20 sessions after the filing, the first close 5% to 12% below the highest close since the filing, with close above the 50-day average | 42 sessions | 8% under the signal close | quarterly EPS YoY |
| `monthly_random` | Engine control, not a candidate | First session of each month. Five names drawn from that day's liquid members with seed 42 | 63 sessions | 10% under the signal close | seeded rank |

Intra-1500 migrations (S&P 500 to 400, and the reverse) are not deletions or
additions. Membership is the union of the three indexes.

## Development results (2026-12-21, `research/out/invented_edge_swarm.json`)

Holdout 2020+ was not scored. No candidate passed development.

A first development pass left acquired names open after their bars stopped, which
filled the heat cap. Those numbers were discarded. The table below is the rescore
after last-bar closes. Membership end dates are inclusive, so the deletion signal
is the first session after the end date.

| Book | Signals | Trades | Avg R | PF | Net R | 2x slip | Max DD | Pass |
|---|---|---|---|---|---|---|---|---|
| `deletion_bounce` | 103 | 100 | -0.095 | 0.74 | -9.5 | -0.129 | 14.6% | no |
| `addition_drift` | 418 | 399 | -0.024 | 0.94 | -9.4 | -0.060 | 23.1% | no |
| `buyback_shrink` | 10,251 | 283 | 0.183 | 1.39 | 51.9 | 0.151 | 12.4% | no |
| `conservative_compounder` | 6,949 | 294 | 0.153 | 1.25 | 44.8 | 0.121 | 17.7% | no |
| `eps_beat_pullback` | 1,095 | 407 | -0.019 | 0.94 | -7.9 | -0.057 | 18.8% | no |
| `monthly_random` (control) | 465 | 281 | 0.225 | 1.52 | 63.2 | 0.192 | 10.8% | no |

The random 63-session control beat both balance-sheet books on development average R
(0.225 vs 0.183 and 0.153). The positive R in those books is the 2012-2019 long hold,
not the share-count or asset-growth rule. Index events and the earnings pullback lost
money after costs.

Of 665 development union deletions, 422 had no bar on the first session after the
end date (acquisitions and other last-bar stops), 123 failed liquidity, 17 had no
price file, and 103 signaled.

## Known limits, declared in advance

- Compact prices are trimmed around membership, so a deletion bounce can run out
  of bars. Those trades close on the last available bar.
- Announcement dates are not in the membership file. Deletion and addition
  signals use the effective membership dates only.
- Gross profit is missing for many financials. Those names cannot pass
  `conservative_compounder`.
- Ticker reuse is already guarded in the compact build (`excluded_spells.csv`).
