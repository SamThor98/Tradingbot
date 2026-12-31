# 102 — Tail-risk evidence route integration and relationship-study defenses

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **INTEGRATED LOCALLY / DESCRIPTIVE / NOT QUALIFIED / NO PROMOTION / NOT ALPHA / NOT VAR**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty route hunks were preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, core module, or static panel edit.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Historic close-price tails are not VaR, not a forecast, not alpha, not risk capacity, and not order size.

## Owned files

- `webapp/routes/research_desk.py`
- `webapp/routes/tenant_research_desk.py`
- `tests/test_research_relationship_study_route_integration.py`
- `tests/test_research_tail_risk_evidence_route_integration.py` (new)
- this report
- `validation_artifacts/omega2/report102_tail_risk_evidence_route.json`

Backup before edits, SHA-256 matched:

`%TEMP%\omega2_tail_risk_route_20261229T223316Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---:|
| `webapp/routes/research_desk.py` | `1d619e6be4cea1cb9e2a746cc9a1eacf370fd558c69e56f008abcfec3d9dc180` | 98400 |
| `webapp/routes/tenant_research_desk.py` | `d237eeed99899b0df076099b47d84295a5c2caba579222a42a48078e28136940` | 54042 |
| `tests/test_research_relationship_study_route_integration.py` | `58ec5f745b151e74ab2f8da6608fb9b1a4e609e020236892a2c4490423d66487` | 16202 |
| `tests/test_research_company_operating_history_route_integration.py` | `012c3a8d81568b3c951472116d0d66af21ed1efad8b476b118eb48a7e75dcc44` | 25970 |

Post-edit hashes:

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/routes/research_desk.py` | `9491a3ea201e6b33534221ff86ca46870631c24aa69ee4a45c9806a6433b6dfa` | 111725 |
| `webapp/routes/tenant_research_desk.py` | `7f62afb147879565f69d32feff5095e4ab8c794094e7d047b35ea1226f892100` | 56979 |
| `tests/test_research_relationship_study_route_integration.py` | `1c0f257a8ce0fab7e21709b4dabb3eee85eb25f481c6775da17a3d3d2f5aec69` | 18610 |
| `tests/test_research_tail_risk_evidence_route_integration.py` | `c12edb2053e1a420962e72e59d5bfb96d893a162830775cbf34219025cc1a692` | 19077 |

`core/research_tail_risk_evidence.py` stayed at sha256 `f0b09e570616c180625d385c20c0d75601b3c5076c64e30cf63b65a09e11bdda`. `core/research_relationship_study.py` stayed at sha256 `198e0b5bf96efceaaf48914c3addc11a3d94ce1660e344cd588c2a83ba6bc3c5`.

## Relationship-study defenses

Independent review approved the limited relationship API and asked for three route defenses:

1. `_unexpected_query_keys` now rejects repeated `tickers` / `as_of` values before disk. The same helper covers operating-history `ticker` / `as_of`. Tenant uses the matching duplicate check.
2. When the reviewed core returns a closed payload with no series/pairs, the route keeps the precise core reason such as `flagged_hash_mismatch` instead of rewriting it to `response_identity_mismatch`. Closed counts stay `null`, not `0`.
3. Compact scope must equal core `TRUSTED_COMPACT_ROOT`. The compact path and each parent up to the repo root must be a plain directory, not a symlink, junction, or other reparse point. A monkeypatched wrong source fails closed as `compact_dir_unverified`.

## Tail-risk route contract

Checked core contract: `assemble_tail_risk_evidence(tickers, as_of, scope, audience="operator")`. SPY is the session calendar and benchmark, not a study ticker. Default windows are `full_matched`, `sessions_252`, and `sessions_60`.

Exact authenticated operator GET:

`/api/research-desk/tail-risk-evidence?tickers=AAPL,NVDA,CVX,CAT,WMT&as_of=2026-12-29`

Query accepts only `tickers` and `as_of`. Extra or duplicate keys fail before scope. Accepted names are only the five reviewed issuers. `SPY` in the ticker list is rejected. Cutoff must be `2026-12-29`. The server injects the fixed compact root. Callers cannot supply a path.

Tenant GET returns a static closed envelope before disk or core import: `unavailable` / `tenant_local_reads_forbidden`, `count: null`, empty rows.

## Actual TestClient payload

Isolated FastAPI TestClient, no `webapp.main` import, loopback-only sockets.

Five-name operator GET: status `partial` / `partial_coverage_or_stale` because `full_matched` excludes SPY calendar holes `2011-08-02` and `2012-02-08`. Count 5, measured 5. Benchmark `SPY` with sha256 `f3cdcf26655d606bbe4dd1c5e1c9834e861f95d4cd2de9227e16e429d02efd94`. Price basis `close_basis=split_adjusted`, `verified_from=pinned_readme_and_build_summary`, `overnight_usable=true`, `hashes_pinned=true`. Live tree had no sidecar. `forward_var`, `risk_capacity`, `order_size`, `alpha`, and `promotion` are false.

| Ticker | Reviewed CIK | How | Source SHA-256 | Bytes | 60-session worst CTC | 60/252 tail labels | 60-session max DD |
|---|---|---|---|---:|---:|---|---:|
| AAPL | `0000320193` | symbol+name | `314922553aa73c3bc084f4342b89ba8724b08ff634d6d092586c791b1c527f93` | 248554 | -3.0771851136911943 | worst 2 of 59 / worst 12 of 251 | -8.916717799966534 |
| NVDA | `0001045810` | symbol+name | `8b2f2c10db9651d4e7f20621cb6bd7ed7f2bf825d9e472180572d2cd2291d4d7` | 231807 | -14.008768324428 | worst 2 of 59 / worst 12 of 251 | -50.18475171376024 |
| CVX | `0000093410` | symbol+name | `e1a734e06668c323ec7d6ad64752633d630a955d846b8966743df37e77c40cb7` | 174602 | -5.526466108149286 | worst 2 of 59 / worst 12 of 251 | -18.724524456521753 |
| CAT | `0000018230` | symbol+name | `c9ccbb878df2b90307e639df36fff903357505de39c18540d0e07c5a346ceaa8` | 188439 | -9.250329417701641 | worst 2 of 59 / worst 12 of 251 | -40.88182155100528 |
| WMT | `0000104169` | symbol+name | `c853356e138cb868644aa8ec2a33c897f314da5ee0ce1a56506afa3e3159c01f` | 231606 | -2.328551040336513 | worst 2 of 59 / worst 12 of 251 | -10.290693307293619 |

AAPL 60-session window: 60 closes / 59 returns, worst close-to-close **-3.0772%**. NVDA 60-session max drawdown **-50.1848%**, labeled `longest_contiguous_segment` and observed only. Metric floors remain independent: `sessions_252` min n 200, `sessions_60` min n 50, coverage 0.98.

Rejected `AAPL,MSFT`: `ticker_not_reviewed`. Cutoff `2026-12-28`: `as_of_must_be_fixed_cutoff`. Duplicate `tickers`: `unexpected_query_parameter`. Wrong source: `compact_dir_unverified`. Tenant: `tenant_local_reads_forbidden` with no disk. Dumps contained no absolute path or secret names.

## Validation

From `schwab_skill/`:

- `python -m ruff check` and `python -m ruff format --check` on the owned route/test files — pass
- focused tail-risk, relationship, operating-history, and cached-screener suites — **42 passed**
- related route suites including watchlist/macro, CIO evidence, and terrain/valuation — **79 passed**

`validate_all` was not run. Live 8182/8183 were not requested.

## Limitations

- Compact OHLC is split-adjusted price, not certified dividend total return.
- SPY is the local session calendar, not an independently certified exchange calendar.
- Floor-order-statistic tail means and longest-segment drawdowns are retrospective sample descriptions.
- UI remains under independent review. Root wires the renderer only after that review.
- This pass did not edit the core loader or the renderer.

## Required next action

Keep plugin LIVE at `regime_v2_only`. Do not treat these historic close-price tails as VaR, a forecast, trading capacity, position size, or a recommendation. Root may wire the reviewed tail-risk renderer only after independent UI review.
