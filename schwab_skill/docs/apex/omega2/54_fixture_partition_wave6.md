# 54 — Prospective fixture partition adapter wave 6

Date: 2026-12-29. Status: **UNMEASURED / RT5-02 ADAPTER CONTRACT / NO PROMOTION / NOT DEPLOYED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files and stash `pre-lab-merge-backup` were preserved. No checkout, commit, stash, reset, deletion, or push.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

## Overlap check

- Branch was already `dot/cio-evidence-readiness-20261229`.
- Owned files:
  - `core/prospective_readiness_adapter.py`
  - `tests/test_prospective_readiness_adapter_wave2.py`
  - `tests/test_prospective_clock_adapter_wave4.py`
  - `tests/test_prospective_fixture_partition_wave6.py` (new)
  - this report (new)
- Before overwrite, the three existing owned files were copied byte-for-byte to `%TEMP%\omega2_wave6_fixture_partition_20261230T010104Z_48a24987` and SHA-256 matched:
  - `prospective_readiness_adapter.py` `CCCEC6E50152890FD0AC7AEF1FB635BF40CF538A102965A5FFADE5C6156253F9`
  - `test_prospective_readiness_adapter_wave2.py` `F0D9C1EA8695322ED8BF9A95F438B62D823E499A46D4956B49033AB8505DC656`
  - `test_prospective_clock_adapter_wave4.py` `0131FBC4F96BD1665E605F7A82F4CCB2A3A535BB0F6E8B969995375AB28470FE`
- Wave-6 test file and this report were absent before writing.
- UI, routes, `core/prospective_evidence.py`, capture, ledger, scanner, scoring, exits, quality gates, `threeMindsPaper.js`, and `agentMonitor.js` were not edited.
- Reports 26–37 and 51 were read. Concurrent reports 52–53 were not on disk at write time.

## Implemented

RT5-02 adapter half: `measurable_events` and `matured_events` are now real-only. They stay `null` when real maturity is unknown or there are no real observations. Fixture maturity is no longer mixed into those keys.

Additive count keys:

- `real_measurable_events` / `real_matured_events` alias the real-only keys
- `fixture_measurable_events` / `fixture_matured_events` stay separate
- `real_peer_*` and `fixture_peer_*` stay separate
- `malformed_fixture_flag_events` counts non-bool `fixture` flags

Partition labels: `unknown`, `empty`, `fixture_only`, `real_only`, `mixed`, `malformed`.

Zero versus unknown:

- missing or malformed ledger: all of those counts stay `null`
- stored empty book: `real_events=0`, `fixture_events=0`, maturity counts `null`
- fixture-only assessed book: real maturity `null`, fixture maturity measured, including measured fixture `0`
- real assessed book with unmatched peers: `matured_events=0` is a measured real zero

Malformed `fixture` flags fail closed: real-only maturity and real peer counts stay `null`. Event rows remain labeled with `fixture`, `fixture_flag`, and `peer_readiness_is_synthetic`. Fixture peer assessment is not published as real peer readiness (`synthetic_peer_readiness=false`).

Clock semantics from wave 4 are unchanged: verified documented clocks are still required; omitted clocks still refuse the 16:00 regular-close assumption; event-level fixture `matured` still follows the verified-clock horizon. Returns are not scored. The evidence ledger is not written.

## Live stored evidence, read-only

Quoted from `load_prospective_evidence` after this pass. No live request was made.

- Enrollment unchanged: 56 consensus snapshots, 0 receipt-verified snapshots, 56 provisional snapshots, 0 candidate events, 0 eligible events, 0 outcomes.
- Readiness: `status=UNMEASURED`, `event_partition=empty`, `real_events=0`, `fixture_events=0`, `malformed_fixture_flag_events=0`, `measurable_events=null`, `matured_events=null`, `real_matured_events=null`, `fixture_matured_events=null`.
- Missing still lists `identity`, `eps_basis`, `verified_original_release_bytes`, `strict_pre_release_snapshot`, `complete_observed_session_peer_inputs`, `verified_session_clocks`.
- `session_clocks_supplied=false`, `session_clocks_verified=false`.
- As-of clock used from the stored ledger: `2026-12-29T21:10:27Z`.
- `promotion=false`, `returns_scored=false`, `plugin_live=regime_v2_only`.

## Verification

From `schwab_skill/`:

- `python -m ruff check` and `python -m ruff format --check` on the four owned Python files: pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_prospective_readiness_adapter_wave2.py tests/test_prospective_clock_adapter_wave4.py tests/test_prospective_fixture_partition_wave6.py`: **31 passed**

Wave-6 fixtures cover: flag classification, fixture-only unknown real maturity, mixed real/fixture separation, measured real zero, malformed flag fail-closed, unknown ledger nulls, omitted-clock fail-closed, and unchanged protected hashes.

Protected SHA-256 unchanged:

- `research/edge_preregistration_cycle4.json` `3da71bf2bac07eb33771e0411613b29ac333fbe52e8daf5892fdd2da27ad7a27`
- `research/edge_amendment_e1_m1_prospective.json` `489740360fbfc6123ec886c0ab6f96a59df7df960cc3a2d8336c123b1034e93a`
- `research/out/prospective/evidence_ledger.json` `fd43faf49de4821e10a3943e8d2908e9bd66e63217e7e52991c973c80ac3f24f`
- `research/out/edge_discovery_dossier.json` `672bae91ae7c1082c99f7615839a37d0a89094c288daf96c243b335211427e8b`
- `signal_edge_ledger.json` `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be` (`plugin_live=regime_v2_only`)
- `phase1_progress_signal_gate.json` `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` (`control_legacy` PF mean 1.089 / worst era 0.903, `sample_status=measured`)

No API requests, data purchases, orders, Schwab calls, `.env` reads, dashboard restarts, commits, or promotion. Full `validate_all` was not run.

## Limitations

- Zero genuine prospective events. Fixture maturity remains synthetic diagnostics, not holdout evidence and not scored returns.
- This pass did not edit Research Desk or Today renderers. Current Edge `peerReadinessValue()` still iterates every `events[]` row, including fixture rows labeled `peer_feasible`. A UI owner must ignore fixture peer rows and must reject old mixed `measurable_events` / `matured_events` totals when `fixture_events>0` unless the real-only keys are present.
- After an operator restart, a fixture-only adapter payload will make the current maturity KPI Unknown because `matured_events` is now real-only `null`. That is safer than printing a fixture integer, and it is not a live 8182 measurement.
- HTTPS 8182 was not restarted, so the running process has not loaded this source.
- Missing `fixture` keys still classify as real, matching the prior `fixture is not True` enrollment rule. Only present non-bool flags are malformed.
- Plugin LIVE stays `regime_v2_only`. This pass is not promotion evidence.

## Required next action

Keep these files uncommitted. A later UI owner should render real-only maturity/peer keys, print fixture counts on a separate synthetic line, and reject mixed totals when fixture events are present without the real-only aliases. Do not treat fixture maturity or fixture peer feasibility as prospective readiness, and do not promote.
