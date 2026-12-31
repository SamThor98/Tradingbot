# 27 - PIT universe repair readiness

Date: 2026-12-29. Status: **NOT_READY / NO REPAIRED MASTER / NO PROMOTION**. Isolated local research on `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No membership, price, scorer, study, ledger, or gate file was rewritten.

Report number 27 is also used by `docs/apex/omega2/27_prospective_outcome_readiness.md`. That outcome-readiness report and its module/tests were left untouched. This file is the assigned PIT integrity report.

## Implemented

New files only:

- `research/edge_pit_integrity_swarm.py`
- `tests/test_edge_pit_integrity_swarm.py`
- `docs/apex/omega2/27_pit_integrity_swarm.md`

The module is a pure stdlib audit over supplied membership, sector, CIK, and optional bar-coverage records. It does not import the frozen study, current scorer, or `config`. It does not fill blank starts from the first available bar. Today's GICS never historically qualifies a name. Invalid dates fail closed. Repair-priority counts are emitted only from valid supplied data. Missing sources stay unknown. `repaired_master_exists` is always false.

Detected classes:

- unknown / blank membership starts
- inverted or unparseable spell dates
- same ticker+index interior overlaps and inclusive touching endpoints
- overlap pairs that stay unknown because a start is blank
- duplicate CIK codes, ambiguous `how=ambiguous`, blank CIK, renamed `_OLD` codes, membership tickers absent from the CIK map
- `gics_today` historical qualification blocks
- sector source-date leakage when a source date is supplied; leakage stays unknown when source dates are absent
- missing bars versus continued trading after membership end, when bar coverage is supplied
- explicit source-coverage gaps: bars, permanent ids, PIT GICS, delisting returns

## Stored context, not rewritten

Read-only summaries:

- `research/out/edge_discovery_universe_audit.json` classification `partial_pit_spell_filtered`, `qualification_study` false, membership sha256 `a1f0ea81d274f5deca30ba7ccc439ee85172b9935db987a6501a1426bf9bd80f`
- stored membership evidence: 3723 rows, 2744 unique tickers, 1087 blank-start rows, 173 neither-bound rows, 719 multi-spell tickers
- stored CIK: 2743 rows, unmatched 60, ambiguous 47, delisted_true 848
- stored sector: `gics_today` 1472, `sec_sic` 1168, `missing` 104; note that today's GICS is not PIT GICS
- stored delistings/bars: ended tickers 1752, missing bars 17, bars continue after membership end 1006, bars end within 10 days 727, bars end before membership end 2
- `research/out/cycle4/phase2_data_bias.json`: inverted 15, true same-index overlapping spells 23 under that audit's blank-start-as-epoch rule
- `research/out/cycle4/phase2_pit_repair_plan.md` remains a plan only

This pass did not scan compact parquet bars. Bar and delisting-return repair counts from the new module therefore stay **unknown**. The stored 17 / 1006 figures are context only.

## Independent read-only recount

Command, from `schwab_skill/`, loaded local CSVs read-only and called `audit_pit_integrity(..., asof='2015-01-02')`. No file under `data/eodhd/compact` was written.

Membership sha256 remained `a1f0ea81d274f5deca30ba7ccc439ee85172b9935db987a6501a1426bf9bd80f`. Sector sha256 `1a2251d183c08cfd1596901aa1187a282a6c05e35aec346a77e6ce622eaadf0a`. CIK sha256 `737c2f45912dade2bb043ba3315c320736f70e18575383c0f8f81393f339d953`.

| Check | Independent result |
|---|---|
| Membership rows / valid rows / inverted | 3723 / 3708 / 15 |
| Invalid unparseable dates | 0 |
| Blank-start rows / neither-bound | 1087 / 173 |
| Unique tickers / unique valid tickers | 2744 / 2740 |
| Multi-spell tickers, any index, valid rows | 717 |
| Multi-spell tickers, same index, valid rows | 190 |
| Interior overlaps / inclusive touching | 21 / 20 |
| Unknown overlap pairs from blank starts | 94 |
| Duplicate identical spells | 0 |
| Permanent ids present | 0 |
| 2015-01-02 covering tickers | 1469 |
| 2015-01-02 known-start members | 633 |
| 2015-01-02 unknown-start only | 836 |
| 2015-01-02 unknown-start covering, including 2 also known | 838 |
| CIK `how=unmatched` / blank CIK / ambiguous | 60 / 107 / 47 |
| Membership ticker absent from CIK map | `DD` |
| Renamed underscore codes | 64 |
| CIKs mapping to multiple codes | 168 |
| Sector sources | gics_today 1472, sec_sic 1168, missing 104 |
| Historically qualified sector rows on 2015-01-02 and 2026-12-24 | 0 / 0 |
| Sector source dates present | 0 of 2744; leakage **unknown** |
| Audit status | `fail_closed` because 15 inverted spells exist |
| `repaired_master_exists` | false |

Repair-priority counts from this supplied membership/sector/CIK run:

- unknown starts: known 1087
- impossible spells: known 15
- overlapping spells: known 41, plus 94 unknown overlap pairs
- duplicate or ambiguous identity: known 48 (`ambiguous` 47 + absent `DD`)
- today's GICS historical qualification blocked: known 1472
- sector source-date leakage: unknown, source dates not supplied
- missing bars: unknown, bar coverage not supplied
- continued trading after membership end: unknown, bar coverage not supplied
- source coverage gaps: known 4 (`bar_coverage`, `delisting_returns`, `permanent_ids`, `pit_gics`)

2015-01-02 covering ticker count 1469 matches the stored snapshot member count. The stored snapshot `blank_start_members` value 924 was **not** reproduced; this pass counted 838 unknown-start covering tickers. That difference is unresolved here and is not treated as a repaired membership fact.

Phase-2 overlap count 23 used blank start as year 1. This audit does not. Overlap counts are therefore not interchangeable.

## Verification

From `schwab_skill/`:

- `python -m ruff check research/edge_pit_integrity_swarm.py tests/test_edge_pit_integrity_swarm.py` — pass
- `python -m ruff format --check research/edge_pit_integrity_swarm.py tests/test_edge_pit_integrity_swarm.py` — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_edge_pit_integrity_swarm.py` — **14 passed**

Synthetic tests prove: unknown starts are not qualified and are not filled from the first bar; future spells are excluded; today's GICS cannot historically qualify; a later PIT source date is leakage; inverted/invalid dates fail closed; missing bars are distinct from continued trading; unsupplied sources leave repair counts unknown; missing sector source dates leave leakage unknown; output is deterministic; inputs are not mutated; the module does not import the study or scorer.

Protected hashes unchanged:

- `signal_edge_ledger.json`: `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live`: `regime_v2_only`)
- `phase1_progress_signal_gate.json`: `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903)
- `research/edge_preregistration_cycle4.json`: `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json`: `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json`: `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`

No orders, Schwab calls, `.env` reads, paid APIs, dashboard restart, commit, stash, or promotion.

## Limitations

- A repaired PIT master does not exist. This audit does not rebuild membership, attach permanent ids, or invent delisting returns.
- Compact bars were not rescanned. Missing-bar and continued-trading counts remain the stored context figures, not a new measurement.
- Local `sector_map.csv` has no source-date column, so historical GICS leakage cannot be dated.
- Stored 2015 blank-start snapshot 924 was not reproduced by the independent 838 count.
- Inverted 2026-12 refresh spells fail-close as-of qualification.
- Outcome-readiness session clocks remain owned by the separate maturity agent.
- Full `validate_all` was not run.

## Required next action

Keep the universe labeled `partial_pit_spell_filtered`. Do not qualify historical sector tests with today's GICS. Any later repair needs verified starts, permanent ids, PIT GICS, and vendor delisting evidence, then a new preregistration. Plugin LIVE stays `regime_v2_only`.
