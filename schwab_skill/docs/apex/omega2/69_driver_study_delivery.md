# 69 — Driver study delivery payload

Date: 2026-12-29. Status: **IMPLEMENTED LOCALLY / ROUTES NOT WIRED / NOT PROMOTED**.

Branch `dot/cio-evidence-readiness-20261229`. Uncommitted. Shared route/panel owners and the source/service repair owner stayed untouched. Dashboard `https://127.0.0.1:8182/` was not restarted.

Ledger quote, unchanged: `signal_edge_ledger.json` reports `plugin_live: regime_v2_only`. `phase1_progress_signal_gate.json` still ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor. This pass does not score a trading book.

## Owned files

- `core/driver_study_delivery.py`
- `tests/test_driver_study_delivery.py`
- this report

Not edited: `core/driver_study_service.py`, `core/driver_study_sources.py`, routes, `researchDesk.js`, `driverStudies.js`, scanner, scoring, backtest, exits, quality gates, `.env`, ledgers.

## Why

Root measured the repaired smoke payloads as decoded JSON:

| File | Bytes | Shape |
|---|---:|---|
| `D:/TradingBot_alpha_evidence_20261229/driver_studies_repaired_smoke/daily.json` | 4,987,694 | 5 names, ~4k rolling windows each |
| `.../weekly.json` | 1,026,290 | 5 names, 808 rolling windows each |
| `.../industry.json` | 804,834 | metrics plus the monthly book copied on `months`, `result.months`, `industry.months`, and `industry.result.months` |

Those sizes make the default interactive GET slow. The full raw series still has to remain available for Blob export.

## Contract

`compact_driver_study_payload` and `compact_industry_study_payload` are pure. They deep-copy input and do not mutate the service payload.

Driver compact:

- Maps service JSON onto the UI contract (`coefficient`, `ci_low`/`ci_high`, holdout aliases, rolling `coefficient`).
- Preserves exact headline metrics, CI, holdout, per-name `n` / `sample_start` / `sample_end`, caveats, status, and provenance.
- Samples each name’s rolling chart to at most 320 points with `endpoint_bucket_minmax_coefficient_and_interval_extremes`: first and last window, then per-bucket min/max coefficient and interval extremes (`ci_low` min, `ci_high` max). Output stays chronological.
- Records `full_count`, `display_count`, and `downsample_method`.
- Chart label discloses that raw full export is available. When sampled, the label says not all points are shown.

Industry compact:

- Keeps exact metrics, equity curve/series, method/spec, source, dates, terminal-open fields, and liquidation disclosure.
- Omits duplicate full holdings rows (`weights`, `longs`, `shorts`, `signals`, `eligible_groups`) from the interactive payload only. One compact month list remains on `industry.result.months` for dates and equity; the other copied month books are emptied. The equity curve stays on `result.series`.
- Full monthly book and weights stay untouched on `view=full`.

Unknown stays `null`. A stored `0` stays `0`. Tenant `unavailable` and invalid/error envelopes gain no compact-cache path, ticker book, or account data.

`full_driver_study_export` / `full_industry_study_export` return a deep copy of the original payload with rolling windows and holdings intact.

## Route integration (next owner)

Shared route/panel files were not edited. After those owners finish:

1. `GET /api/research-desk/driver-studies` default (`view` omitted or `view=summary`) returns `compact_driver_study_payload(build_driver_study_payload(...))`.
2. `GET /api/research-desk/driver-studies?view=full` returns `full_driver_study_export(...)` for Blob download.
3. Same split for `GET /api/research-desk/industry-study`.
4. Tenant routes keep `tenant_*_unavailable()` and may pass that envelope through the compact helper; they must not call the operator builders.
5. Host export must request `view=full` (or keep a separately stored full payload). Exporting the default summary would drop raw windows and holdings.
6. Renderer captions should use `chart_label` / `rolling_full_count`. The current UI still says every stored window is drawn from `rolling.length`; that caption is wrong once the summary sample is wired.

Suggested handler sketch, not applied here:

```python
payload = build_driver_study_payload(...)
if view == "full":
    return _ok(full_driver_study_export(payload))
return _ok(compact_driver_study_payload(payload))
```

## Validation

From `schwab_skill/`:

```text
python -m ruff check core/driver_study_delivery.py tests/test_driver_study_delivery.py
python -m ruff format --check core/driver_study_delivery.py tests/test_driver_study_delivery.py
python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_driver_study_delivery.py
```

Measured with `json.dumps` default encoding, matching the fixture bytes:

| Payload | Full bytes | Compact bytes | Savings | Display windows |
|---|---:|---:|---:|---|
| daily | 4,987,694 | 306,383 | 93.8572% | 228–238 of 3957 per name |
| weekly | 1,026,290 | 284,300 | 72.2983% | 206–224 of 808 per name |
| industry | 804,834 | 158,873 | 80.2602% | curve kept; one compact month list |

Targets: daily ≥ 85%, industry ≥ 70%. Both cleared. Full export copies stayed byte-identical to the source fixtures. CVX daily coefficient remained `0.86781977`. Industry ending net equity remained `0.8834003081789282` with terminal positions open.

Commands:

- `python -m ruff check core/driver_study_delivery.py tests/test_driver_study_delivery.py` — pass
- `python -m ruff format --check core/driver_study_delivery.py tests/test_driver_study_delivery.py` — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_driver_study_delivery.py` — **7 passed**

## Limitations

- Routes and the panel still return and export the full service payload until the shared integration owner wires `view`.
- Compact industry months keep dates, returns, and equity, not the monthly book.
- Live 8182 was not opened.

## Required next action

Route/panel owner: default GET summary, explicit `view=full` for Blob export, and chart captions that disclose the display sample. Keep plugin LIVE at `regime_v2_only`.
