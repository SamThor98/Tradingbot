# 96 — Cached screener route hardening

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **HARDENED LOCALLY / RESEARCH-ONLY / NOT QUALIFIED / NO PROMOTION / NOT ALPHA**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty route hunks were preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, core module, or static panel edit.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a return. Cached closes are delayed diagnostics.

## Owned files

- `webapp/routes/research_desk.py`
- `webapp/routes/tenant_research_desk.py`
- `tests/test_research_cached_screener_route_integration.py`
- this report
- `validation_artifacts/omega2/report96_cached_screener_route_hardening.json`

Backup before edits, SHA-256 matched:

`%TEMP%\omega2_cached_screener_hardening_20261230T040813Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---:|
| `webapp/routes/research_desk.py` | `a60293cdce96b95f4e36d7c4e966d8e041fda622cfe0e6cda2a2e781dc10e1dc` | 78661 |
| `webapp/routes/tenant_research_desk.py` | `035d2665bd6fa799d5204dc7a8aea045e21a56efe3830f36b60c8c8018c3c04e` | 47435 |
| `tests/test_research_cached_screener_route_integration.py` | `f577325f4728ab242954c4f2d2b0e66c182fd4204261a594d0854f25527090a8` | 15166 |

Post-edit hashes:

| File | SHA-256 | Bytes |
|---|---|---:|
| `webapp/routes/research_desk.py` | `34d2473635308069b6ff6b86bc7b423b7c969601f407bb220ad79dfbc0fb2ceb` | 79205 |
| `webapp/routes/tenant_research_desk.py` | `dec9ae7a402a362c3b3aed1a1fb5d3a1e476620751c32ed73a84e32cc62f5fa8` | 48051 |
| `tests/test_research_cached_screener_route_integration.py` | `ce7ce51d642f484cbfeb4b681a31092afa513c154f0f6f4965adb1ca617a9d3e` | 19257 |

`core/research_cached_screener.py` stayed at sha256 `170d66f87967ac01a0eacffacf62153a96d48eb9393887ed9841c44710259f8e`. Report 93 quarterly metadata was not integrated.

## Hardening

Independent route review found no material exposure. This pass closed the remaining cutoff and tenant-disk gaps:

- Operator `GET /api/research-desk/cached-screener` now rejects a valid date that is not `2026-12-29` before `operator_cached_screener_scope()` lstat/I/O.
- Malformed `as_of` returns `as_of: null` and `reason: invalid_as_of`. The raw query is not echoed.
- Tenant cached-screener no longer imports `core.research_cached_screener`. That module resolves `TRUSTED_COMPACT_ROOT` at import. Tenant now returns a static closed envelope and performs no snapshot or compact disk probes.
- Closed payloads keep `rows`, `rejected`, and `counts` empty. They do not report measured zeros.

Existing six routes plus the later evidence, watchlist, macro, and cached-screener routes remain registered.

## Actual TestClient payloads

Isolated FastAPI TestClient, no `webapp.main` import, loopback-only sockets. Snapshot hashes were rechecked against the pinned files.

| Request | status | reason | as_of | rows | rejected | counts |
|---|---|---|---|---:|---:|---|
| operator `as_of=2026-12-29` | `partial` | `null` | `2026-12-29` | 1469 | 28 | universe 1497 / accepted 1469 / rejected 28 / partial 8 |
| operator `as_of=not-a-date` | `invalid` | `invalid_as_of` | `null` | 0 empty | empty | `{}` |
| operator `as_of=2026-12-28` | `invalid` | `as_of_must_be_fixed_cutoff` | `2026-12-28` | empty | empty | `{}` |
| tenant `as_of=2026-12-29` | `unavailable` | `tenant_local_reads_forbidden` | `2026-12-29` | empty | empty | `{}` |

AAPL close on the operator payload is **343.40**. `rescanned` is false. Snapshot sha256 remains `bd070c052af052b51b5543fd99bf8e6d8fbab8f6bede18329c3a6c3f0f765e4f`.

## Validation

From `schwab_skill/`:

- `python -m ruff check` and `python -m ruff format --check` on the three owned files — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_cached_screener_route_integration.py` — **10 passed**
- related route suites `tests/test_research_cached_screener_route_integration.py tests/test_research_watchlist_macro_route_integration.py tests/test_research_cio_evidence_readiness_integration.py tests/test_research_terrain_valuation_integration.py` — **47 passed**

`validate_all` was not run. Live 8182/8183 were not requested.

## Limitations

- Compact `close` is split-adjusted price, not certified total return.
- Membership is descriptive current coverage, not historical qualification.
- Live dashboard HTTP was not reloaded.
- Report 93 quarterly metadata is waiting on independent review of AAPL/NVDA/CVX raw hashes, 63 joined facts, derived math, and source identity. This pass did not mount that route.

## Required next action

Wait for the independent report 93 review. Root can assign the operating-history route only after derived math and source identity return. Keep plugin LIVE at `regime_v2_only`. Do not treat the cached screener as Stage 2, PEAD, a scan score, or a trade list.
