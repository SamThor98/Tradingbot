# 42 - PIT blank-start count reconciliation (wave 3)

Date: 2026-12-29. Status: **RESOLVED DEFINITION MISMATCH / NOT_READY / NO SCORE / NO PROMOTION**.

Isolated local research on `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, or push.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. `score` is null.

## Overlap check

- Branch was already `dot/cio-evidence-readiness-20261229`.
- Owned files were absent before writing:
  - `research/edge_pit_reconciliation_wave3.py`
  - `tests/test_edge_pit_reconciliation_wave3.py`
  - `docs/apex/omega2/42_pit_reconciliation_wave3.md`
- No overwrite backup was required.
- Reports 26–37 were read. Concurrent wave-3 reports 38 and 40 were present and left untouched. Report 27 PIT integrity, membership CSV, stored universe audit, cycle-4 bias artifacts, preregistration, amendment, evidence ledger, signal ledger, and phase-1 gate were read only.
- Scanner, backtest, scoring, exits, quality gates, plugin modes, `.env`, `threeMindsPaper.js`, and `agentMonitor.js` were not edited.

## Stored definitions

**924** is the stored snapshot count, not a covering-spell count.

Sources:

- `research/out/edge_discovery_universe_audit.json` `snapshots.2015-01-02.blank_start_members` = 924 of 1469
- `research/out/cycle4/phase2_data_bias.json` `spell_dates.snapshots.2015-01-02.unknown_or_blank_start_members` = 924
- Code: `research/edge_discovery.py` `members_on`, `research/edge_cycle2.py` `audit_universe`, `research/edge_cycle4_bias.py` `members & blank_start_tickers`

Rule:

1. `members_on(2015-01-02)` keeps unique tickers. A blank `start_date` covers. Start is inclusive (`day < start` skips). End is inclusive (`day > end` skips).
2. `blank_start` is the set of tickers with **any** blank `start_date` row in the file.
3. Stored count = `|members ∩ blank_start|`.

The blank-start spell does not have to cover 2015-01-02. First-bar dates are not used.

**838** is report 27’s covering-spell count: unique tickers with at least one covering spell on 2015-01-02 whose `start_date` is blank. Report 27 also recorded 633 known-start covering tickers, 836 unknown-start only, and 2 tickers with both a known and a blank covering spell. 633 + 836 = 1469.

Phase-2 markdown already said the 924 figure is ticker-level. Report 27 compared that ticker-level 924 with covering-spell 838 and left the difference unresolved. This pass traces both rules against the same local CSV.

## Independent read-only recount

Membership CSV: `D:\TradingBot\data\eodhd\compact\membership_sp1500.csv`  
sha256 `a1f0ea81d274f5deca30ba7ccc439ee85172b9935db987a6501a1426bf9bd80f` (matches the stored universe audit).

Command, from `schwab_skill/`:

```powershell
python research/edge_pit_reconciliation_wave3.py --local-readonly
```

Compact parquet was not opened. Parquet stem existence was listed as metadata only. No file was written.

| Check | Independent result |
|---|---|
| Membership rows / unique tickers | 3723 / 2744 |
| Blank-start rows / neither-bound | 1087 / 173 |
| Inverted / invalid dates | 15 / 0 |
| 2015-01-02 `members_on` | 1469 |
| Stored ticker-level blank-start members | **924** |
| Covering-spell unknown-start tickers | **838** |
| Covering-spell unknown-start rows | 838 |
| Known-start covering tickers | 633 |
| Unknown-start only / both known and unknown | 836 / 2 |
| Ticker-level minus covering gap | **86** |
| Reverse gap (covering not in stored) | 0 |
| Unclassified gap tickers | 0 |
| End-exclusive members | 1465 |
| Start-exclusive members | 1465 |
| Inverted spells covering 2015-01-02 | 0 |
| Uppercase vs raw-symbol stored counts | 1469 / 924 both ways |
| 2015-01-02 parquet stems present / missing | 1462 / 7 |
| First-bar dates | unknown; parquet not scanned |
| PIT GICS / delisting prices / verified starts | unknown |
| `count_discrepancy_status` | `resolved_definition_mismatch` |
| Unresolved count differences | none |
| `repaired_master_exists` | false |

Identity: **924 = 838 + 86**.

All 86 gap tickers share one pattern: they are 2015-01-02 members through a **known-start covering spell**, and they also have a **prior blank-start spell whose end date is before 2015-01-02**. Example, quoted from the CSV:

- `ADTN` blank-start `sp400` spell ends `2014-11-03`
- `ADTN` known-start `sp600` spell is `2014-11-03` through `2024-06-24`

On 2015-01-02 the stored ticker-level rule counts `ADTN` because a blank-start row exists anywhere. The covering-spell rule does not, because the covering spell has a known start.

The same definition gap is present on later stored snapshots. Stored ticker-level counts match the artifacts (736 / 651 / 586 / 531 / 461). Covering-spell unknown starts on those dates are 542 / 418 / 322 / 246 / 173. Those later covering counts were not previously published as a repair.

## Candidate causes that do not explain 924 versus 838

| Candidate | Result |
|---|---|
| As-of date | Both counts use 2015-01-02 |
| Member universe | Both recover 1469 members |
| Row versus unique | Covering unknown rows = unique tickers = 838 |
| End inclusivity | Inclusive end is used by both; exclusive end changes members to 1465, not the blank-start gap |
| Start inclusivity | Exclusive start also yields 1465 members |
| Symbol normalization | Local CSV uppercase and raw-symbol stored counts both remain 924 / 1469 |
| Inverted spells | 15 inverted rows; 0 cover 2015-01-02 |
| First-bar availability | Neither stored 924 nor report-27 838 fills blank starts from the first bar. First-bar dates remain unknown here. The frozen-study note that blank start is treated as member from the first available bar is a separate membership rule, not the snapshot count. |
| Parquet existence | 1462 / 7 matches the stored 2015 snapshot `with_bars` / `missing_bars`. Existence does not change 924 or 838. |

## Verification

From `schwab_skill/`:

- `python -m ruff check research/edge_pit_reconciliation_wave3.py tests/test_edge_pit_reconciliation_wave3.py` — pass
- `python -m ruff format --check research/edge_pit_reconciliation_wave3.py tests/test_edge_pit_reconciliation_wave3.py` — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_edge_pit_reconciliation_wave3.py` — **16 passed**
- `python research/edge_pit_reconciliation_wave3.py --local-readonly` — exit 0; 924 and 838 reproduced; gap 86; unresolved differences empty

Synthetic tests cover: ticker-level versus covering-spell gap; prior blank spell that ended before as-of; inclusive end and start; row versus unique; mixed-case symbol split; first-bar dates not filling starts; future and already-ended spells; inverted spells; invalid as-of; missing membership; stored-quote mismatch remaining unresolved; invalid dates; deterministic output; inputs not mutated; PIT GICS and delisting prices staying unknown; no study/scorer/config import.

Protected SHA-256 unchanged:

- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live`: `regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903)
- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
- membership CSV `a1f0ea81d274f5deca30ba7ccc439ee85172b9935db987a6501a1426bf9bd80f`
- universe audit `7633205babad9e59fda5c68993edd7ec22ade8e52d923ff5d463b5d3cc36471b`
- phase-2 bias `28cb073fdd852e5796bd7bcc1ec5c721b6797854c348e4e9953e167ab7c5dbe6`

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, `validate_all`, commit, stash, or promotion.

## Limitations

- Resolving 924 versus 838 does not repair membership. Blank starts remain unverified. 838 covering unknown-start tickers on 2015-01-02 are still unknown starts.
- The 86 gap tickers have a known covering start on 2015-01-02. That known start is a stored CSV date, not a newly verified PIT start, and it does not repair the earlier blank-start spell.
- Compact parquet was not scanned. First-bar and last-bar dates stay unknown. The 7 missing 2015 parquet stems are `BRLI`, `CSH`, `CYT`, `ENTR`, `HWAY`, `INFA`, `THOR_OLD`.
- PIT GICS, permanent ids, and delisting prices were not supplied and were not invented.
- Inverted 2026-12 refresh spells remain in the file. They do not cover 2015-01-02 under `members_on`.
- This audit does not qualify a historical universe, score returns, or authorize plugin LIVE.

## Repair prerequisites

1. Keep the universe labeled `partial_pit_spell_filtered`. Do not treat 924 or 838 as a repaired master.
2. Quote 924 as ticker-level: 2015-01-02 members with any blank-start row in the file.
3. Quote 838 as covering-spell unknown starts on 2015-01-02.
4. Obtain verified membership start dates for blank-start spells, including incumbents whose 2015 covering spell is already dated.
5. Attach permanent security ids. Ticker reuse and `_OLD` codes remain unresolved.
6. Obtain point-in-time GICS. Today’s GICS and SEC SIC are not PIT GICS.
7. Obtain vendor delisting evidence. Last compact close is not a delisting price.
8. Do not fill blank starts from the first available bar and then treat those dates as verified starts.
9. A repaired master needs a new preregistration. This pass does not score returns.
10. `plugin_live` stays `regime_v2_only`.

## Required next action

Keep these files uncommitted. Use the two quoted definitions separately. Do not promote. Universe repair still needs verified starts, permanent ids, PIT GICS, and vendor delisting evidence, then a new preregistration.
