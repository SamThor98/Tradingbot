# 87 — Watchlist cached market data

Date: 2026-12-30. Status: **IMPLEMENTED LOCALLY / NOT WIRED / PRICE-ONLY / NO PROMOTION / RED-TEAM HARDENED**.

Branch: `dot/cio-evidence-readiness-20261229`. Uncommitted. Existing dirty files were preserved. Owned files were backed up before the red-team edits.

This pass owns only:

- `core/research_watchlist_market_data.py`
- `tests/test_research_watchlist_market_data.py`
- `webapp/static/modules/researchWatchlists.js`
- `webapp/static/researchWatchlists.css`
- `tests/js/researchWatchlists.test.mjs`
- `docs/apex/omega2/87_research_watchlist_market_data.md`

Red-team backup:

`C:\Users\Sam Thoresen\AppData\Local\Temp\omega2_watchlist_redteam_backup_20261230T034058Z`

| File | Pre-edit SHA-256 | Bytes |
|---|---|---|
| `87_research_watchlist_market_data.md` | `6FF7572A6AA0630A645DF799E397F44463881645892BF01DEEAE677F46AA72CC` | 6405 |
| `researchWatchlists.css` | `E5237FEA0FF66C05A834705E6F8721BBBDA0E0AAA4B7041A7E3E14F6345AE445` | 3626 |
| `researchWatchlists.js` | `34C814681BDDA38B10D005EA89ECAF96AD9E0F311B399D7198688F7F3CF6DE9D` | 53084 |
| `researchWatchlists.test.mjs` | `D762CFA72C090A34878628032952FD64B19D884FF3CA6E1A24B3BE3BB7CD1176` | 14262 |
| `research_watchlist_market_data.py` | `2BAAB75620D598E9C66C059180BCF45E04558EE4EC5A8D42124E9979B68822CE` | 18575 |
| `test_research_watchlist_market_data.py` | `141994735278323B0D45F63DF900AA2EE8B7F38D7BDE038BDABFB93833966F7B` | 7104 |

Shared routes, panels, `app.js`, `index.html`, preview host, scanner, scoring, backtest, exits, quality gates, config, plugin modes, ledgers, `.env`, holdings, live quotes, Schwab, and orders were not edited. The dashboard at `https://127.0.0.1:8182/` and preview `8183` were not restarted.

Ledger quotes, unchanged from disk:

- `signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` sha256 `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f` ranks measured `control_legacy` at PF mean **1.089** / worst era **0.903**. Empty books are not a profit factor.

This is not a trade recommendation. Cached closes are not alpha.

## Interface

```python
from core.research_watchlist_market_data import (
    assemble_watchlist_market_data,
    parse_iso_as_of,
    research_watchlist_market_data_contract,
    resolve_ticker_path,
)

assemble_watchlist_market_data(
    tickers,          # explicit user-entered list, max 24 unique
    as_of,            # exact YYYY-MM-DD
    scope,            # {"compact_dir": "<injected compact root>"} only
    audience="tenant" # default fail-closed
)
```

```javascript
import {
  createWatchlistSession,
  researchWatchlistsHtml,
  bindResearchWatchlists,
  watchlistMarketRequest,
  verifyWatchlistMarketPayload,
} from "./modules/researchWatchlists.js";

const session = createWatchlistSession({
  loadMarketData: async ({ tickers, asOf, generation }) => hostPayload, // host injects; module never fetches
});
```

Payload `schema_id` is `research_watchlist_market_data_v1`. Operator payloads must also carry `audience: "operator"`, `authorized: true`, a usable `status`, matching `as_of`, and an ordered row set equal to the frozen request. Each row carries `close`, `close_date`, `missing`, `stale`, `price_basis: "split_adjusted_close"`, `cutoff`, `horizons.1/5/20.vs_spy_pp`, and `provenance.relpath/sha256`. User-entered notes stay in the member editor. Measured cache fields render in a separate dashed panel.

The session binds each cache request to an immutable generation, exact cutoff, and ordered unique tickers from the **selected group**. A collection can hold 64 names; the UI states `Requested N of total` and names omitted tickers as omitted, not missing. Cutoff typing, membership change, group change, and confirmed import clear the previous payload. Out-of-order host responses are discarded. Stale numbers are not shown under a new date.

Path rules: exact `{TICKER}.parquet` or `{TICKER}.csv` under `eod/` or `eod_extra/`. The original unresolved path is checked for symlink/reparse before resolve. Resolved-path containment alone is insufficient. Canonical resolve must stay inside the injected compact root. Regular files only. `BRK.B` does not resolve to `BRK-B`. `.US` suffixes are not tried. Ambiguous parquet+csv pairs fail closed. Compact root must be an absolute injected directory; extra scope keys, including holdings, are rejected. Production trusted compact root remains `data/eodhd/compact`.

Stale flags compare the ticker close date to the **cached SPY session**, not to a live quote. Benchmark `stale` is true when that cached SPY session is before the requested cutoff. Row and payload status are `partial` when horizons are missing or the benchmark is stale.

Tenant audience returns `tenant_local_reads_forbidden` and reads no files. Operator callers must inject `compact_dir`.

Import is recursive: allowed keys and types only, nested forbidden keys rejected, evidence IDs unique, `groups`/`members`/`evidence`/`compareKeys` must be arrays. Evidence timestamps must be real calendar dates. Latest-clock comparison uses actual UTC offsets, not lexical string order. Date-only clocks stay date-only.

Group controls are native buttons with `aria-pressed`. The company link opens a new tab with `rel="noopener noreferrer"` so in-memory notes stay in the watchlist tab.

## Real smoke

Command: operator assemble of `AAPL`, `NVDA`, `CVX` at cutoff `2026-12-29` against `d:\TradingBot\data\eodhd\compact`. Artifact: `validation_artifacts/omega2/research_watchlist_market_data_smoke.json`.

Independent parquet read of the same files matched the adapter closes: AAPL **343.40**, NVDA **140.11**, CVX **215.13**, all dated **2026-12-29**, `stale=false`, `missing=false`. Relpaths were `eod/AAPL.parquet`, `eod/NVDA.parquet`, `eod/CVX.parquet`. SPY benchmark file is `eod_extra/SPY.parquet`.

Matched SPY-relative samples from that same smoke, price-only percentage points:

| Ticker | 1-session vs SPY | 5-session vs SPY | 20-session vs SPY |
|---|---:|---:|---:|
| AAPL | 0.2080381015056032 | -0.2484159044026768 | -3.451426088849463 |
| NVDA | -0.9138855397556878 | -1.6148411801780282 | -8.611779182305892 |
| CVX | 1.2132829411896084 | 4.6513456184924085 | 1.0241261371243038 |

Guards on the same cache: tenant returned no rows; datetime cutoff `invalid_as_of`; `ZZZZ` `price_file_missing`; `BRK.B` `price_file_missing`.

This red-team pass did not rerun the live compact smoke. Adapter unit tests cover the new path, stale-benchmark, and partial-horizon rules on fixture CSVs.

## Verification

- `python -m ruff check core/research_watchlist_market_data.py tests/test_research_watchlist_market_data.py` — passed
- `python -m ruff format core/research_watchlist_market_data.py tests/test_research_watchlist_market_data.py` — 2 files left unchanged
- `python -m pytest -q tests/test_research_watchlist_market_data.py` — **9 passed**
- `node --test tests/js/researchWatchlists.test.mjs` — **18 passed**

Covered invalid cutoff, unknown ticker, missing file, stale close, history boundary, 24-ticker cap, extra scope keys, alias non-guessing, non-regular files, within-root reparse/junction alias, compact-root reparse, tenant fail-closed, incomplete horizons as partial, stale SPY versus cutoff, host-injected UI payload with notes kept separate, typed cutoff clearing, async out-of-order discard, strict import, UTC clock order, and selected-group omitted-name labeling.

Not run: full pytest, full Node suite, `validate_all`, live 8182 visual check, live compact smoke rerun. Root still owns route/panel wiring.

Post-edit hashes:

- `research_watchlist_market_data.py` `B34809031BAE54A9BCBDD474D8D178E9E327E9D233B09CB3B722AE46E9297A24`
- `test_research_watchlist_market_data.py` `E951059F415FC67FEDFFA757B627CE1904EA01D83FFC15E2DAE3DC01C0E8EE31`
- `researchWatchlists.js` `5834427DA7E623052A1983AD482524352475FD91E72ED4469FC2FF84E9F0B176`
- `researchWatchlists.css` `BA7B44ECCF8E11D18463FEF97E3E87D56671344B65158789ACF51316351D551A`
- `researchWatchlists.test.mjs` `01EBF83DEC5A3313281DB6F033227B6C66BDD5E6D28FC09797BCB79D080BFC6C`

## Limitations

- Unwired. The module cannot load cache data until the host injects `loadMarketData`.
- Compact `close` is split-adjusted price, not certified total return.
- No holdings or scan auto-sync.
- Live dashboard identity remains unverified.
- Cache requests use the selected group, capped at 24 names. Other groups stay in memory and are labeled omitted.

## Required next action

Root may mount the watchlist module and inject an operator cache loader that calls `assemble_watchlist_market_data` with the fixed compact root, then returns the adapter payload unchanged. Tenant hosts must keep audience `tenant`. The host must not rewrite cutoff, ticker order, or price basis. Do not treat these closes as trade instructions. Plugin LIVE stays `regime_v2_only`.
