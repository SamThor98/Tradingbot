# 85 — Dataset repair acceptance readiness

Date: 2026-12-29 Central. Status: **RED-TEAMED LOCALLY / NOT QUALIFIED / NO PROMOTION**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` was not restarted. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, or acceptance-gate edit. Shared routes were not edited.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return and does not certify data.

## Correction

The first local pass treated parsed-and-hashed receipts as hash-check passes, skipped absent SHA claims, and counted files before verification. That was incorrect. Hashed is not verified. A receipt is verified only when its bytes match the reviewed digest pin and every required SHA claim is present and equal. Missing or invalid SHA claims fail closed. Tampered or unverified receipts do not expose forged counts; dimension counts stay `null`.

Independent recheck on the canonical compact set: **33 hashed, 33 verified, 0 failed, 0 missing**. The earlier “33 passed” wording counted hashes, not verified receipts. The recount below is from verified receipts only.

## Owned files

Backup before this red-team rewrite:

`%TEMP%\repair_readiness_redteam_backup_20261230T034155Z`

| File | Pre-red-team SHA-256 |
|---|---|
| `core/research_data_repair_readiness.py` | `50854a5edd1126259e359b40b3e0b189a80b9863bc23305be7db44c5579d9f2d` |
| `tests/test_research_data_repair_readiness.py` | `97066a687a867caecee3209dac1d2cb859cbf611d46d1851f2dc1516a689e8df` |
| this report | `0ef891ce4dfe91a4d868cf790c71297281912e5caface0304d6ce48dcb15a292` |

Post-red-team:

- `core/research_data_repair_readiness.py` sha256 `50854a5edd1126259e359b40b3e0b189a80b9863bc23305be7db44c5579d9f2d`
- `tests/test_research_data_repair_readiness.py` sha256 `cd6a6eb8389df3a460b0f2396a0f75286753b1fdb6b20947105460e49fa670e2`
- this report

The module hash is unchanged from the pre-red-team backup because the rewrite was already on disk before that backup. The test file and this report changed after the backup.

Shared routes, dashboard JS, scanner, scoring, backtest, exits, quality gates, `DATA_GATE.json`, `ASRT_ACCEPTANCE_REPORT.json`, ledgers, and quarantined candidate folders were not edited.

## Independent recount

Compact receipt manifests were hashed, pin-checked, claim-checked, and recounted. Large trade dumps and parquet histories were not swept. Missing parquet names were checked only for the 17 gate-listed members.

| Measure | Frozen / original | Candidate repair | Certified |
|---|---:|---:|---|
| Membership rows | 3,723 | V2 3,705 | no |
| Blank starts | 1,087 | V2 1,086 | no |
| Blank start and end | 173 | V2 171 | no |
| Unresolved CIK (`unmatched` 60 + `ambiguous` 47) | 107 | unchanged | no |
| Membership tickers with no CIK row | 1 (`DD`) | unchanged | no |
| Members without compact bars | 17 | still absent | no |
| Flagged histories / events | 61 / 244 | still quarantined | no |
| SPY issuer distributions | — | 48 valid SPY rows | no |
| SPY candidate sessions | — | 3,015 | no |
| LEAN overlap distribution events / strict $0.002 failures | — | 25 / 12 | no |
| Bounded price-repair candidate rows | — | 1,701 | no |
| Issuer-primary / secondary unverified anchors | — | 44 / 7 | no |
| Symbol-chain candidate rows | — | 498 | no |
| ASRT missing independent receipts | 6 | still missing | no |

Triage classes on the 244 events: 107 raw-and-adjusted extreme, 129 raw-pair unavailable, 7 adjusted-only, 1 raw-only. Candidate V2 inverted spells: 0. Exclusive end: a spell is inverted when `start >= end`; membership on date `D` requires `start <= D` and (`end` blank or `D < end`). Remaining 2015-01-02 diagnostic duplicate under that exclusive-end convention: `COHR`. Non-finite SPY cash values stay unknown, not zero.

The frozen gate remains `NOT_QUALIFIED`. The ASRT acceptance report remains `BLOCKED_NOT_QUALIFIED`. The SPY manifest remains `isolated_candidate_not_certified_or_production`. Same-provider candidate bars and issuer anchors are not an independent full daily-price source.

## Contract

```text
build_research_data_repair_readiness(*, snapshot=None, evidence_scope=None, audience="tenant", as_of=None, fixture_mode=False)
compact_research_data_repair_diagnostic(payload)
research_data_repair_readiness_contract()
canonical_evidence_roots()
```

Tenant audience fail-closes and does not read disk. Operator mode reads only the seven server-owned canonical roots unless `fixture_mode=True` is explicit for tests. Symlink, junction, reparse, `.env` alias, resolve failure, non-regular file, and oversize receipt fail closed. Compact diagnostic output is allowlisted and path-redacted. Missing or invalid receipts stay unknown, not zero. `can_promote` is always false.

Canonical roots:

- membership / quarantine / symbol-chain / acceptance under `TradingBot_alpha_evidence_20261229`
- SPY benchmark `TradingBot_alpha_spy_benchmark_20261229`
- price repair `TradingBot_alpha_price_repair_20261229`
- compact `data/eodhd/compact` under the repo root

Root integration hooks:

- route: `GET /api/research-desk/data-repair-readiness`
- nav aliases: `data-repair-readiness`, `dataset-acceptance`
- diagnostic export: `compact_research_data_repair_diagnostic`
- tenant rule: do not pass operator evidence or compact paths to tenants

## Validation

- Independent SHA-256 recheck of the 33 reviewed pins: 33 matched, 0 mismatched
- `python -m ruff format` and `python -m ruff check` on the two Python files: pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_data_repair_readiness.py`: 19 passed
- Concurrent integration `tests/test_research_cio_evidence_readiness_integration.py -k data_repair`: 4 passed, 1 failed. Happy-path operator route still reports `hash_checks.passed == 33`. The tamper case copies quarantine into `tmp_path` and now fail-closes as `scope_not_canonical` with `hash_checks.failed == 0`, so `failed >= 1` no longer holds. Shared routes and that integration test were left untouched.

## Limitations

Candidate repairs remain quarantined. Independent full-history daily prices, permanent security IDs, PIT classification, and terminal proceeds are still missing. This diagnostic does not replace production caches or clear any acceptance gate. File-symlink creation is privilege-blocked on this host; junction/reparse rejection is covered.

## Required next action

The concurrent backend tamper test must inject a canonical-root failure, or otherwise stop expecting a hash-fail count after a non-canonical `tmp_path` copy. Do not promote, retune, or treat candidate V2 / price / SPY repairs as certified data.
