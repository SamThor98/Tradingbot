# Platform data API

Wave-6 research data streams. JSON is point-in-time, cached, and stamped with
`as_of` and `source`. Missing caches fail closed with `no data yet`. Refresh
jobs stay off until the matching `DATAOPS_*_ENABLED` flag is true.

Sibling slices may append endpoint shapes below this scheduler contract.
Do not remove the refresh or health fields documented here.

## Cache

| Env | Default |
|-----|---------|
| `TRADINGBOT_PLATFORM_CACHE_DIR` | `%LOCALAPPDATA%/TradingBot/platform_cache` (outside the repo) |
| `DATAOPS_CACHE_DIR` | Used when the platform cache env is unset |

Each stream writes `{cache_dir}/{stream_dir}/manifest.json`:

```json
{
  "last_refresh": "2026-12-31T18:20:00-06:00",
  "row_count": 0,
  "as_of": "2026-12-31",
  "source": "sec.edgar.form4",
  "last_error": null
}
```

Stream directories: `form4`, `13f`, `xbrl`, `finra_si`, `earnings`,
`fred_macro`, `sector_strength`, `universe_features`.

The scheduler also writes `{cache_dir}/dataops/{stream_id}.json`.

## Refresh entry points

The scheduler import-guards these callables. A missing module is recorded as
`unavailable` and does not invent rows.

```python
def refresh_form4(*, cache_dir, skill_dir=None, as_of=None) -> dict: ...
def refresh_13f(*, cache_dir, skill_dir=None, as_of=None) -> dict: ...
def refresh_xbrl_fundamentals(*, cache_dir, skill_dir=None, as_of=None) -> dict: ...
def refresh_short_interest(*, cache_dir, skill_dir=None, as_of=None) -> dict: ...
def refresh_earnings_dates(*, cache_dir, skill_dir=None, as_of=None) -> dict: ...
def refresh_fred_macro(*, cache_dir, skill_dir=None, as_of=None) -> dict: ...
def refresh_sector_strength(*, cache_dir, skill_dir=None, as_of=None) -> dict: ...
def refresh_universe_features(*, cache_dir, skill_dir=None, as_of=None) -> dict: ...
```

Return shape:

```json
{"ok": true, "row_count": 0, "as_of": "2026-12-31", "source": "…", "error": null}
```

Preferred modules, then nearby fallbacks:

| Stream | Preferred module |
|--------|------------------|
| Form 4 | `core.platform_data.refresh_form4` |
| 13F | `core.platform_data.refresh_13f` |
| XBRL | `core.platform_data.refresh_xbrl_fundamentals` |
| FINRA short interest | `core.platform_data.refresh_short_interest` |
| Earnings dates | `core.platform_data.refresh_earnings_dates` |
| FRED macro | `core.platform_data.refresh_fred_macro` |
| Sector strength | `core.platform_data.refresh_sector_strength` |
| Universe precompute | `core.feature_store.refresh_universe_features` |

Fallbacks include `core.secdata.*`, `core.mktdata.*`, and
`research.secdata.*` / `research.mktdata.*`.

## Scheduler flags (all default false)

| Flag | Cadence (America/Chicago) |
|------|---------------------------|
| `DATAOPS_FORM4_ENABLED` | Weekdays 18:20 |
| `DATAOPS_13F_ENABLED` | 16 Feb/May/Aug/Nov 18:30 |
| `DATAOPS_XBRL_ENABLED` | Sundays 18:30 |
| `DATAOPS_FINRA_SI_ENABLED` | 15th and month-end 18:25 |
| `DATAOPS_EARNINGS_ENABLED` | Weekdays 18:10 |
| `DATAOPS_FRED_ENABLED` | Daily 18:05 |
| `DATAOPS_SECTOR_STRENGTH_ENABLED` | Weekdays 18:35 |
| `DATAOPS_PRECOMPUTE_ENABLED` | Weekdays 18:40 (after 18:00) |

Optional time overrides: `DATAOPS_FORM4_TIME_CT`, `DATAOPS_13F_TIME_CT`,
`DATAOPS_XBRL_TIME_CT`, `DATAOPS_FINRA_SI_TIME_CT`, `DATAOPS_EARNINGS_TIME_CT`,
`DATAOPS_FRED_TIME_CT`, `DATAOPS_SECTOR_STRENGTH_TIME_CT`,
`DATAOPS_PRECOMPUTE_TIME_CT`.

Jobs skip the weekday 15:00–16:45 CT blackout. The live scheduler is not
restarted by this slice, and these flags are not enabled in live config.

## Read APIs siblings should keep stable

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/data/health` | Last refresh, row counts, cadence tone, last error, next run |
| GET | `/api/data/insiders/{symbol}` | Form 4 transactions and cluster buys |
| GET | `/api/data/institutions/{symbol}` | 13F holder changes |
| GET | `/api/data/fundamentals/{symbol}` | XBRL quarterly fundamentals and inflection score |
| GET | `/api/data/profile/{symbol}` | SIC sector/industry |
| GET | `/api/data/short-interest/{symbol}` | FINRA short interest |
| GET | `/api/data/earnings/{symbol}` | Earnings dates (`est.` until confirmed) |
| GET | `/api/data/sector-strength` | SIC group relative strength vs SPY |

`GET /api/data/health` is read-only. It never starts a refresh.

## Health payload

```json
{
  "read_only": true,
  "as_of": "2026-12-31T19:00:00-06:00",
  "worst_tone": "warn",
  "counts": {"fresh": 1, "aging": 0, "stale": 0, "no_data": 7, "error": 0},
  "streams": [
    {
      "id": "form4",
      "label": "SEC Form 4",
      "enabled": false,
      "expected": "Weekdays 18:20 America/Chicago",
      "last_refresh": null,
      "row_count": null,
      "freshness": "no_data",
      "tone": "bad",
      "last_error": "no data yet",
      "next_run": "2027-01-01T18:20:00-06:00",
      "as_of": null,
      "source": null,
      "detail": "no data yet"
    }
  ]
}
```

Cadence colors: green (`fresh`) within the expected window, yellow (`aging`)
inside the grace window, red (`stale` / `error` / enabled `no_data`).
