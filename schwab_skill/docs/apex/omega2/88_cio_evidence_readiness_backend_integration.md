# 88 — CIO evidence readiness backend integration

Date: 2026-12-29 Central / 2026-12-30 UTC. Status: **INTEGRATED LOCALLY / RESEARCH-ONLY / NOT QUALIFIED / NO PROMOTION / NOT ALPHA**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty route hunks were preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` and preview `8183` were not restarted. No `.env` read, Schwab/order call, paid API, scheduler, plugin mode, ledger, phase-gate, scanner, core module, or static panel edit.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. Promotion floors remain PF mean ≥ 1.20 and worst-era PF ≥ 1.00.

This pass does not score a new return. Reports 80, 82, and 85 supplied the loaders. This pass only mounted authenticated read routes.

## Owned files

- `webapp/routes/research_desk.py`
- `webapp/routes/tenant_research_desk.py`
- `tests/test_research_cio_evidence_readiness_integration.py` (new)
- this report
- `validation_artifacts/omega2/report88_cio_evidence_readiness_backend.json`

Backup before the first append, SHA-256 matched:

`%TEMP%\omega2_cio_evidence_readiness_backend_20261230T033537Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `webapp/routes/research_desk.py` | `cbdb85d47f43e73f8b95d4b420c1f519059657770086d7442e5955a1e4da682c` | 56394 |
| `webapp/routes/tenant_research_desk.py` | `0365b54927845c04392cc96d3dbd5ce62f74ee80dc9b9ec7f4b155e7a10ec4f0` | 39296 |

Backup before the valuation-prefill `path:` signature repair:

`%TEMP%\omega2_cio_evidence_readiness_backend_repair_20261230T033848Z`

| File | Pre-repair SHA-256 | Bytes |
|---|---|---|
| `webapp/routes/research_desk.py` | `5d23ec99172bf202f3b269a96c5f202c38a1528424c9680449a5aa4f6e9139e1` | 66086 |

Post-edit hashes:

| File | SHA-256 | Bytes |
|---|---|---|
| `webapp/routes/research_desk.py` | `4cea272f5f32076c866e541b2b0d69b4e880fd775524803562896e12edd44bcb` | 66101 |
| `webapp/routes/tenant_research_desk.py` | `fdace479511e267f5c6f504f097cc8edabdd170343f95582659398523c19ef62` | 43694 |
| `tests/test_research_cio_evidence_readiness_integration.py` | `1492dd590002162a2af169ac2d708654815e93e7e2193b81e0618d817553e0b5` | 20542 |

Left unread for edit:

| File | SHA-256 |
|---|---|
| `core/industry_total_return_evidence.py` | `1fed3d8c0eb1b447634a1878a16d10affdc53c3fbea0b7f3433ec46b94d98fb2` |
| `core/research_data_repair_readiness.py` | `61ab3d0355459b66ad1e0e20faf2cca805b148d4bfd922740fc4f8414b985cbc` |
| `research/edge_prospective_readiness_audit.py` | `71e61c2bd57fd29933bb580a5594cb1b87f0d07e5a99108e6a382bd76b066594` |

Existing six routes remain registered on both routers: `driver-studies`, `industry-study`, `foundations`, `source-coverage`, `market-terrain`, `valuation-prefill`.

## HTTP envelope

Every response uses `ApiResponse`:

```json
{"ok": true, "data": { }, "error": null}
```

Frontend reads `data.status`, `data.authorized`, and `data.authorization`. Diagnostic fail-closed states still return `ok: true` with the closed `data` object. Unexpected exceptions return `ok: false` and `error: "<endpoint> failed."`.

Shared `data` flags on all six payloads:

| Field | Operator success | Tenant |
|---|---|---|
| `audience` | `operator` | `tenant` |
| `authorized` | `true` | `false` |
| `authorization` | `operator` | `not_authorized` |
| `research_only` | `true` | `true` |
| `read_only` | `true` | `true` |
| `promotion` | `false` | `false` |
| `alpha_claim` | `false` | `false` |
| `profitability_claim` | `false` | `false` |

Operator routes inherit router auth `Depends(require_api_key_if_set)`. Tenant routes require `Depends(get_current_user)`. None of the new routes accept a path, directory, file, or evidence-scope query.

## Operator routes

### `GET /api/research-desk/industry-total-return-evidence`

Calls `load_industry_total_return_evidence(audience="operator")`. No caller path.

Actual direct payload, independently recounted from the locked studies:

| Count | Value |
|---|---:|
| Ordered ranked-book list changes | 34 |
| Target-weight or membership changes | 29 |
| Order-only months | 5 |

Order-only holding dates: `2024-06-30`, `2026-05-31`, `2026-06-30`, `2026-07-31`, `2026-11-30`.

Success `data` keys: `schema_id`, `ok`, `status`, `reason`, `authorized`, `authorization`, `audience`, `research_only`, `read_only`, `promotion`, `profitability_claim`, `alpha_claim`, `qualification`, `retune`, `data_replacement`, `artifact_label`, `engine`, `spec`, `period`, `basis`, `matched`, `prior_price_only_178`, `receipts`, `limitations`, `caveats`, `coverage_notes`.

Success values: `schema_id=industry_total_return_evidence_v1`, `status=diagnostic_not_qualified_no_promotion`, `qualification=false`, `ok=true`. Tamper returns `status=invalid`, `reason=sha256_mismatch:study_price_only.json`, `matched=null`. Missing artifact fail-closes with `matched=null`.

### `GET /api/research-desk/data-repair-readiness`

Injects only the fixed allowlist from `operator_data_repair_evidence_scope()`:

| Scope key | Fixed directory |
|---|---|
| `membership_dir` | `D:\TradingBot_alpha_evidence_20261229\membership_repair_candidates` |
| `quarantine_dir` | `D:\TradingBot_alpha_evidence_20261229\data_integrity_quarantine` |
| `symbol_chain_dir` | `D:\TradingBot_alpha_evidence_20261229\symbol_chain_candidates` |
| `acceptance_dir` | `D:\TradingBot_alpha_evidence_20261229\data_acceptance_contract` |
| `spy_benchmark_dir` | `D:\TradingBot_alpha_spy_benchmark_20261229` |
| `price_repair_dir` | `D:\TradingBot_alpha_price_repair_20261229` |
| `compact_dir` | `<repo>\data\eodhd\compact` |

Redirected, missing, or incomplete roots return an empty scope. The builder then fail-closes with `missing_evidence_scope`. Absolute paths are redacted from `data`.

The route returns `compact_research_data_repair_diagnostic` plus envelope fields. Actual hash checks: **33 passed, 0 failed, 0 missing**. `status=NOT_QUALIFIED`, `qualification=NOT_CERTIFIED`, `can_promote=false`. Measured frozen blank starts **1087**, candidate V2 rows **3705**, candidate V2 blank starts **1086**. Tampered `DATA_GATE.json` raises `hash_checks.failed`. Unknown scope keys fail closed.

Success `data` keys: `schema_id`, `status`, `qualification`, `can_promote`, `candidate_repairs_are_not_certified_data`, `as_of`, `measured`, `hash_checks`, `hash_mismatches`, `acceptance_matrix`, `blockers`, `limitations`, `reason`, `audience`, `authorized`, `authorization`, `research_only`, `read_only`, `promotion`, `alpha_claim`, `profitability_claim`.

### `GET /api/research-desk/prospective-readiness-audit`

Calls `audit_prospective_readiness(skill_dir=SKILL_DIR, compact_dir=<verified compact_dir>)`. Compact dir must be the verified repo compact directory. The compact report keeps counts and drops estimate, CIK-list, and secret-path keys.

Actual current counts: **56** legacy snapshots, **0** receipt-verified, **0** events. `n_event_observations` remains `null`. `status=UNMEASURED`, `e1_status=UNMEASURED`, `m1_status=UNMEASURED`. Missing compact dir returns `status=unavailable`, `reason=compact_dir_unverified`, counts `null`.

## Tenant counterparts

Tenant routes do not read operator disk, do not inject the evidence allowlist, and do not run the prospective audit.

| Route | `status` | `reason` | Counts / matched |
|---|---|---|---|
| industry-total-return-evidence | `rejected` | `tenant_access_denied` | `matched=null` |
| data-repair-readiness | `FAIL_CLOSED` | `tenant_fail_closed` | `measured={}` |
| prospective-readiness-audit | `unavailable` | `tenant_access_denied` | snapshot/event counts `null` |

Tenant payloads keep the same `status` / `authorized` / `authorization` envelope. Missing tenant evidence stays unknown/`null`, not a fabricated zero book.

## Validation

From `schwab_skill/`, with dotenv and sockets blocked in the focused tests, and no HTTP to 8182/8183:

```text
python -m ruff check .
python -m ruff check webapp/routes/research_desk.py webapp/routes/tenant_research_desk.py tests/test_research_cio_evidence_readiness_integration.py
python -m ruff format --check webapp/routes/research_desk.py webapp/routes/tenant_research_desk.py tests/test_research_cio_evidence_readiness_integration.py
python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_research_cio_evidence_readiness_integration.py tests/test_research_terrain_valuation_integration.py tests/test_research_evidence_tools_integration.py
```

Ruff check passed. Format check passed. Focused pytest: **29 passed** (15 owned + 14 existing six-route integration). Direct route payloads matched the loaders. `validate_all.py --profile local` was not run because that profile includes Schwab healthcheck.

Machine-readable envelopes: `validation_artifacts/omega2/report88_cio_evidence_readiness_backend.json` sha256 `95dc9f6a2d7d99aa8db2f0fb5c6a40caec2fc5ea639903eee96987e0599c40bc`.

## Limitations

- Frontend hosts and nav aliases were not mounted in this pass.
- Live 8182/8183 were not restarted, so deployed HTTP was not verified.
- The 88-month cash-reinvested diagnostic remains failed and unqualified.
- Candidate data repairs remain uncertified.
- 56 hashed snapshots are not measured E1/M1 evidence.
- Nothing here is alpha, promotion, or an order.

## Required next action

Frontend can bind the three operator GETs using the envelopes above. Keep tenant screens on the fail-closed payloads. Do not treat 34 ordered-list changes as 34 membership changes. Do not promote.
