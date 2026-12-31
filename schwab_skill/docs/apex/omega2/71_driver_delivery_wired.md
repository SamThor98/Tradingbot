# 71 — Driver delivery wired

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / NOT PROMOTED / LIVE 8182 UNVERIFIED**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Concurrent dirty work was preserved. No checkout, commit, stash, reset, or push. Dashboard `https://127.0.0.1:8182/` was not restarted.

Ledger quote, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. This pass does not score a trading book.

## Owned files

- `core/driver_study_delivery.py`
- `tests/test_driver_study_delivery.py`
- `webapp/routes/research_desk.py` (Driver routes only)
- `webapp/routes/tenant_research_desk.py` (Driver view params, fail closed)
- `webapp/static/panels/researchDesk.js` (Driver export and evidence-control focus only)
- `webapp/static/modules/driverStudies.js` (rolling disclosure and export buttons)
- `tests/js/driverStudyIntegration.test.mjs`
- `tests/js/driverStudies.test.mjs`
- `tests/test_driver_delivery_routes.py` (new)
- this report

Backup of pre-edit owned files, hashes verified:

`%TEMP%\omega2_driver_delivery_wired_20261229T203657`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `core/driver_study_delivery.py` | `189c86ea03d3f1f99fcc3e1e7b714017a9601f7aa682d4b9bb07facefc33f145` | 22141 |
| `tests/test_driver_study_delivery.py` | `168834cbace97692a20ab06295988013fa32af912959f4bc04e2af022664a711` | 14371 |
| `webapp/routes/research_desk.py` | `38652b2c23e646ecd2b2ebd2359f9fdb4ae783da1dbe465e12a98c992ffa1399` | 47974 |
| `webapp/routes/tenant_research_desk.py` | `6e6f9e4567421fa961ae5b7238ba491111006504c741ed9c0382e8dd48a8bd44` | 37308 |
| `webapp/static/panels/researchDesk.js` | `5ad08d7270bee84faa0d4fdac6101fbe698d082d142695b19c43cf42d6fb8794` | 39403 |
| `webapp/static/modules/driverStudies.js` | `56dd673b27d9e2dbbc2f82b70a68d60785f95a495b2bf436f1aa42b740356a62` | 55429 |
| `tests/js/driverStudyIntegration.test.mjs` | `b777709e8c53ade2c920b31eea094d6342ff3891f043a7e7fb4ddf2933c382fe` | 2834 |
| `tests/js/driverStudies.test.mjs` | `17a500a7fa1028d90fb73e2e627b7f7d85c8c76ecda50d24b49f5ea75e9d8e18` | 25225 |

Not edited: `app.js`, scanner, scoring, backtest, exits, quality gates, `.env`, OAuth, config/modes, ledgers, `core/driver_study_service.py`, Foundations/Sources renderer CSS.

## Why

Root measured the repaired smoke payloads as decoded JSON:

| File | Bytes |
|---|---:|
| `D:/TradingBot_alpha_evidence_20261229/driver_studies_repaired_smoke/daily.json` | 4,987,694 |
| `.../weekly.json` | 1,026,290 |
| `.../industry.json` | 804,834 |

Report 69 compacted daily/weekly rolling charts, but industry still copied holdings-omitted month books. Root’s independent compact measurement was daily 4,987,694→306,383 (93.86%), weekly 1,026,290→284,300 (72.3%), industry 804,834→470,198 (41.58%). The industry miss came from duplicated monthly arrays on `months`, `result.months`, `industry.months`, and `industry.result.months`. Routes and the panel still returned and exported the full service payload.

## Contract

Default operator GET uses `view=summary` (omitted `view` is summary). Explicit `view=full` returns a deep copy of the untouched service payload. Any other `view` fails closed. Direct handler calls unwrap FastAPI `Query` defaults so existing service tests still work.

Industry summary now keeps one canonical UI result on `industry.result`: exact metrics, summary, headline, method/spec, caveats, and a slim equity series of `date` / `value` / `equity_net` / `net_return`. All four monthly books are emptied. Headline ending equity stays `0.8834003081789282`. Terminal estimated liquidation cost stays `0.001024326995656837`. Full raw original, including weights, stays on `view=full`.

Measured compact sizes against the repaired smoke files with `json.dumps` default encoding:

| Payload | Original | Compact | Reduction |
|---|---:|---:|---:|
| daily | 4,987,694 | 306,383 | 93.86% |
| weekly | 1,026,290 | 284,300 | 72.30% |
| industry | 804,834 | 33,189 | 95.88% |

Daily ≥ 85% and industry ≥ 70% both hold. Exact driver metrics and industry headline/terminal fields are asserted in the focused tests. Full export equals the original fixture.

Tenant routes accept `view` and still return `unavailable` / `authorized: false`. They never call operator builders and never return full operator data.

The panel loads summary only. Export is visible on both sensitivity and industry, disabled until a result exists, and fetches `view=full` with the same frequency or industry form query only after an explicit click. The download is a local Blob. A summary payload is refused as a full export. Failures stay on the panel. A repeated export of the same full query reuses the last successful full payload.

Rolling captions use `display_count` / `full_count` and disclose that raw full export is available. Sampled charts say not all windows are displayed. Existing envelope, marker, RMSE, equity, and provenance visual fixes stay.

Foundations native selects and Sources filter/sort buttons restore focus after rerender. Query caret is preserved. No other Foundations/Sources UI change.

## Validation

From `schwab_skill/`:

```text
python -m ruff check core/driver_study_delivery.py tests/test_driver_study_delivery.py tests/test_driver_delivery_routes.py webapp/routes/research_desk.py webapp/routes/tenant_research_desk.py
python -m ruff format --check core/driver_study_delivery.py tests/test_driver_study_delivery.py tests/test_driver_delivery_routes.py webapp/routes/research_desk.py webapp/routes/tenant_research_desk.py
python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_driver_study_delivery.py tests/test_driver_delivery_routes.py tests/test_driver_study_service.py
node --test tests/js/driverStudies.test.mjs tests/js/driverStudyIntegration.test.mjs
node --test tests/js/researchEvidenceToolsIntegration.test.mjs tests/js/driverStudiesNavigation.test.mjs
```

Results: ruff pass; pytest **19 passed**; driver Node **29 passed**; adjacent Node **13 passed**. HTTPX is unavailable. Route tests called handlers directly. No live app startup, no `.env` read, no network, no paid API.

## Limitations

- Live `https://127.0.0.1:8182/` was not restarted or visually inspected.
- Compact industry display uses the equity series. Monthly holdings remain export-only.
- Service compute stays behind the existing 45-second cache. This pass did not add a new live fetch.

## Required next action

After an authorized dashboard restart, open `https://127.0.0.1:8182/?screen=research&section=drivers`, confirm the summary chart caption, then click Export and confirm the downloaded JSON still contains every rolling window or monthly weight. Keep plugin LIVE at `regime_v2_only`.
