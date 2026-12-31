# 103 — Benchmark qualification evidence route integration

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **INTEGRATED LOCALLY / BLOCKED_NOT_QUALIFIED / NOT CERTIFIED / NO PROMOTION / NOT ALPHA**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty route hunks were preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, core module, or static panel edit.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Issuer NAV corroboration is not daily market qualification. The route does not waive the strict LEAN cash check or the phase gate.

## Owned files

- `webapp/routes/research_desk.py`
- `webapp/routes/tenant_research_desk.py`
- `tests/test_research_benchmark_qualification_route_integration.py` (new)
- this report
- `validation_artifacts/omega2/report103_benchmark_qualification_route.json`

Backup before edits, SHA-256 matched:

`%TEMP%\omega2_benchmark_qual_route_20261229T223839Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---:|
| `webapp/routes/research_desk.py` | `9491a3ea201e6b33534221ff86ca46870631c24aa69ee4a45c9806a6433b6dfa` | 111725 |
| `webapp/routes/tenant_research_desk.py` | `7f62afb147879565f69d32feff5095e4ab8c794094e7d047b35ea1226f892100` | 56979 |

Post-edit hashes:

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/routes/research_desk.py` | `a4812c79ced391731bce3f1b0c9c079e9ee206facce0014583ada10b8acb7505` | 119782 |
| `webapp/routes/tenant_research_desk.py` | `7821a39a95a2fe8d4e147c19ef03b9c6616a19064284168ddfe72d84af2c96ba` | 59475 |
| `tests/test_research_benchmark_qualification_route_integration.py` | `8b8198098945e0ebb0ac5ba572b709ec091723967d1c0d003ca6a85a1f4e45f4` | 16891 |

`core/research_benchmark_qualification_evidence.py` stayed at sha256 `fcd4cc89a2e3249db61444471ab6bf39ce43590da9e05b8acc0caaf264721dc8`.

## Route contract

Checked core contract: `build_research_benchmark_qualification_evidence(evidence_scope, audience="operator", as_of, fixture_mode=False)`.

Exact authenticated operator GET:

`/api/research-desk/benchmark-qualification-evidence?as_of=2026-12-29`

Query accepts only `as_of`. Extra keys, including `fixture_mode`, and duplicate `as_of` values fail before local I/O. Malformed cutoff returns `as_of: null`. Wrong cutoff `2026-12-28` returns `as_of_must_be_fixed_cutoff`. The server injects only `benchmark_independent_dir` equal to core `CANONICAL_ROOT` `D:\TradingBot_alpha_benchmark_independent_20261229`. Callers cannot supply a path, profile, or fixture mode. The quarantine root and each parent must be a plain non-reparse directory. Core still pins all 18 reviewed files. No external calls.

Tenant GET returns a static closed envelope before disk or core import: `unavailable` / `tenant_local_reads_forbidden`.

## Actual TestClient payload

Isolated FastAPI TestClient, no `webapp.main` import, loopback-only sockets.

Operator GET: status `BLOCKED_NOT_QUALIFIED` / `independent_daily_market_history_missing`. Hash checks **18/18**. NAV coverage **1442/1443** post-March 2021, distinct from market and not daily-market qualification. Independent official market closes **3**; missing sessions **1440**. Same-window cash-reinvested growth from base close `2015-01-02`, first return `2015-01-05`, through `2026-12-28`: NAV **338.0967122654897%** versus market **338.1212747509369%**. Price and cash-reinvested figures stay separated. LEAN strict check failed **12/25**, loaded from the reviewed manifest, not freshly recomputed from raw, tolerance not waived. FRED SP500 remains `FAILED_NO_BYTES` with `retrieved_at_utc: null`, `sha256: null`, and `successful_receipt: false`. Official links stay HTTPS. `qualification`, `certification`, `tolerance_waived`, `promotion`, and `alpha_claim` are false.

Wrong cutoff, malformed cutoff, extra `fixture_mode`, and duplicate `as_of` closed before quarantine I/O. Tampered copied `reviewed_summary.json` closed as `FAIL_CLOSED` / `hash_or_source_invalid`. Tenant GET did no quarantine I/O. Dumps contained no private path or secret names.

## Validation

From `schwab_skill/`:

- `python -m ruff check` and `python -m ruff format --check` on the owned route/test files — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_benchmark_qualification_route_integration.py` — **10 passed**
- related route suites including tail-risk, relationship, operating-history, cached-screener, watchlist/macro, CIO evidence, and terrain/valuation — **89 passed**

`validate_all` was not run. Live 8182/8183 were not requested.

## Limitations

- Daily market qualification remains blocked. Three official closes are not a dated daily history.
- NAV 1442/1443 is issuer corroboration only.
- LEAN 12/25 remains a strict fail.
- UI is not mounted in this pass.
- Tail-risk report 102 review fixes were not mixed into this wave.

## Required next action

Keep plugin LIVE at `regime_v2_only`. Do not treat this evidence as qualification, certification, alpha, or a gate waiver. Root may wire the reviewed renderer only after independent review.
