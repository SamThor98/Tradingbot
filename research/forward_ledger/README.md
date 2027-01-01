# Forward signal ledger

Research only. This ledger records candidate signals and Sam's catalyst calls, then measures outcomes later. It never places orders, sizes positions, or runs a paper portfolio.

## Where it lives

- Code: branch `research/forward-ledger`, folder `research/forward_ledger/`.
- Data: `C:\TB_data\forward_ledger\ledger.jsonl` (not committed on the code branch).
- Daily anchor: branch `research/forward-ledger-anchor`, files `forward_ledger/ledger.jsonl` and `forward_ledger/HEAD.json`, pushed to GitHub without force so the remote commit time shows the ledger was not back-dated.

## Format

Append-only JSONL. Each row stores `seq`, `prev_hash`, and `row_hash`. `row_hash` is SHA-256 of `prev_hash`, a newline, and the canonical JSON of the row without `row_hash`. The genesis `prev_hash` is 64 zeros.

Signal rows include `signal_id`, `source` (`scanner`, `bench_conviction`, `truth_engine_candidate`, `catalyst_journal`), `ticker`, `signal_type`, definition version and hash, `generated_at` (UTC), `data_as_of`, `decision_session`, the reference-price rule, horizons 5/20/60, and benchmarks SPY, IWM, and size-matched. The template columns from the research-library prospective ledger are kept, with order and fill fields left null.

The reference price is the open of the next session whose open is strictly after `generated_at`. It is written later as a new `reference_price` row. Outcome rows are also new rows that point at `signal_id`. Original signal rows are never edited.

A changed bench or scanner state appends a new signal that names the prior `signal_id` in `supersedes_signal_id`. An unchanged state is not logged again.

## Sources

- Scanner: `last_scan` in `webapp/webapp.db`, opened read-only. A bear-regime block yields zero candidates; the run receipt records that.
- Ready bench: `core.ready_bench.build_ready_bench` plus pillar scores from `core.research_briefs.build_research_brief`.
- Truth Engine: `C:\TB_data\truth_engine\out\*\candidates*.json` when present.
- Catalyst journal: mirror of `C:\TB_data\forward_ledger\inputs\catalyst_journal.csv`, copied from `/workspace/playbook/catalyst_journal.csv`. The journal itself is not rewritten. Date-only log dates are treated as the end of that Chicago day, so the decision session is the next session after the logged date.

## Commands

Verify:

```
C:\Users\Sam Thoresen\AppData\Local\Programs\Python\Python312\python.exe C:\TB_data\branches\forward_ledger\research\forward_ledger\verify.py
```

Nightly pass (logger, then resolver, then anchor):

```
C:\Users\Sam Thoresen\AppData\Local\Programs\Python\Python312\python.exe C:\TB_data\branches\forward_ledger\research\forward_ledger\run_nightly.py
```

Scheduled task: `TradingBot Forward Ledger`, weekdays 5:30 PM CT, normal priority. It is separate from the production scheduler and does not change `main.py`.

## First read

Evaluation clock starts after `2026-12-29T19:12:00Z`. Earlier history is development data, not a clean holdout.

- Catalyst calls: first read at 24 resolved calls, then every 10 more. Primary metric is 20-session excess return vs SPY.
- Mechanical candidates: first read at 25 resolved signals. That is the one-sided 5% / 80% power count to detect +5pp when the planning SD of 20-session excess vs SPY is 10pp. A two-sided test would need 32. Shared decision sessions make 25 a lower bound.

See `prereg.json`.
