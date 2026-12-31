# Wave 5b adversarial review (slice d)

Branch: `tb/w5b-review`  
Scope: merged catalyst-tier, capital-flow scanner, and stock-personality slices. Display and research only. No orders, broker calls, pushes, or merges.

## Findings

### 1. High — catalyst phrase matching used raw substrings
- **File:** `schwab_skill/core/catalyst_tiers.py:320` (`_keyword_in_text`)
- **Root cause:** Multi-word keywords used `needle in blob`. `"phase 3"` matched `"phase 30"`, `"phase ii"` matched `"phase iii"`, and `"phase 2"` matched `"phase 2/3"`.
- **Fix commit:** `29dc543`
- **Regression:** `tests/test_catalyst_tiers.py::test_keyword_boundaries_and_combined_phase_labels`

### 2. High — 8-K item `2.02` matched `12.02`
- **File:** `schwab_skill/core/catalyst_tiers.py:347` (`_form_matches`) and Filing Intel enrichment
- **Root cause:** Item checks used `"2.02" in form` / `"2.02" in items`, so item `12.02` classified as Tier 2 earnings.
- **Fix commit:** `29dc543`
- **Regression:** `tests/test_catalyst_tiers.py::test_item_202_does_not_match_item_1202`

### 3. Medium — Phase 2/3 classified as Tier 2
- **File:** `schwab_skill/config/catalyst_tiers.json` and `_DEFAULT_CONFIG` in `catalyst_tiers.py`
- **Root cause:** Combined Phase 2/3 readouts only hit the Tier 2 `"phase 2"` phrase. Phase 2/3 is a registrational/binary path and belongs in Tier 1.
- **Fix commit:** `29dc543`
- **Regression:** `test_keyword_boundaries_and_combined_phase_labels` (`Phase 2/3`, `Phase 2-3`)

### 4. Medium — catalyst config cache could stay stale
- **File:** `schwab_skill/core/catalyst_tiers.py:245` (`load_catalyst_tiers_config`)
- **Root cause:** Cache invalidation used `st_mtime_ns` only. Two writes in the same Windows timestamp tick left the previous tier map in memory, including after the file became corrupt.
- **Fix commit:** `29dc543`
- **Regression:** `tests/test_catalyst_tiers.py::test_config_cache_follows_env_mtime_and_corrupt_fallback`
- Env override, missing file, and corrupt JSON already fell back safely; the stale-cache hole was the remaining defect.

### 5. Medium — conference-call and “upgrade cycle” false positives
- **File:** `schwab_skill/core/catalyst_tiers.py:320`
- **Root cause:** Tier 3 keyword `"conference"` matched earnings conference calls. Tier 4 `"upgrade"` matched `"upgrade cycle"`.
- **Fix commit:** `29dc543`
- **Regression:** same keyword-boundary test. `"Analyst rating change: upgrade"` still classifies as Tier 4. Earnings text that also mentions a price target still classifies as Tier 2.

### 6. High — capital-flow loader kept inverted OHLC bars
- **File:** `schwab_skill/core/capital_flow_scanner.py:201` (`load_ohlcv_bars`)
- **Root cause:** Bars with `high < low` or close/open outside `[low, high]` were scored. NaN/Inf/non-positive prices were already dropped.
- **Fix commit:** `42add2c`
- **Regression:** `tests/test_capital_flow_scanner.py::test_load_ohlcv_rejects_inverted_bars_and_keeps_last_duplicate`

### 7. Medium — duplicate session dates kept the first file row
- **File:** `schwab_skill/core/capital_flow_scanner.py:201`
- **Root cause:** Unsorted parquet files kept whichever duplicate date appeared first, so a later revision could be discarded.
- **Fix commit:** `42add2c`
- **Regression:** same loader test. Bars remain sorted and `as_of` still drops later sessions.

### 8. High — `--top` truncated the persisted snapshot
- **File:** `schwab_skill/core/capital_flow_scanner.py:703` (`run_scan`)
- **Root cause:** `top` sliced ranked rows before `persist_snapshot`, so a later dashboard GET could not see names outside that clip.
- **Fix commit:** `42add2c`
- **Regression:** `tests/test_capital_flow_scanner.py::test_top_does_not_truncate_persisted_snapshot`

### 9. High — nightly state file was not written atomically
- **File:** `schwab_skill/core/capital_flow_scanner.py:722` (`tick_nightly_scan`)
- **Root cause:** Snapshot writes already used a temp file + replace, but `capital_flow_scan_state.json` used `write_text`. A concurrent reader could see a half-written state file. The hook also needed to fail soft if persist/state IO failed.
- **Fix commit:** `42add2c`
- **Regression:** `tests/test_capital_flow_scanner.py::test_nightly_state_write_is_atomic_and_corrupt_state_fail_soft`
- `main.py` already wraps the minute tick in `try/except` and logs; blackout still returns before any scan.

### 10. Medium — flowscan followed symlink/reparse parquet files
- **File:** `schwab_skill/core/capital_flow_scanner.py:174`
- **Root cause:** Universe discovery used `Path.is_file()`, which follows symlinks. Personality loading already rejected reparse points.
- **Fix commit:** `42add2c`
- **Regression:** covered by the regular-file guard in discovery and `score_ticker_job`. Ticker normalization already rejected `../`, slashes, and NUL.

### 11. High — personality stats used future-dated cache bars
- **File:** `schwab_skill/core/stock_personality.py:100` and `:202`
- **Root cause:** `load_daily_ohlcv` / `compute_stock_personality` had no `as_of` cutoff. A compact CSV with a 2027 bar changed live SMA/CLV for 2026-12-31.
- **Fix commit:** `ce60880`
- **Regression:** `tests/test_stock_personality.py::test_future_bars_after_as_of_do_not_change_personality`
- Route now passes `market_today()`. Injected bars clip only when `as_of` is supplied.

### 12. Medium — personality accepted close outside the session range
- **File:** `schwab_skill/core/stock_personality.py:413`
- **Root cause:** `high < low` was rejected, but `close` above `high` still scored. CLV clamped the display value and hid the bad bar.
- **Fix commit:** `ce60880`
- **Regression:** `tests/test_stock_personality.py::test_close_outside_high_low_is_unreadable`

### 13. Medium — Filing Intel `escapeHtml` skipped apostrophes
- **File:** `schwab_skill/webapp/static/modules/filingIntel.js:3`
- **Root cause:** Local escape helper omitted `'`. Catalyst labels, sources, dates, and summaries are interpolated into HTML. SEC URLs also concatenated CIK/accession without encoding.
- **Fix commit:** `b2ae90b`
- **Regression:** `tests/js/filingIntel.test.mjs` (`catalyst labels, sources, dates, and apostrophes are escaped`)

## Areas audited with no remaining defect

- **Point-in-time / lookahead (flowscan):** `load_ohlcv_bars(..., as_of=)` drops later sessions; bars are sorted; absorption hold windows stay inside the loaded series; pivot confirmation does not use bars after `as_of`.
- **Blackout / DST:** `in_close_blackout` uses `America/Chicago`. 15:00 and 16:45 are inside the window; 16:46 is outside. Checked 2026-03-08 and 2026-11-01. Nightly hook skips weekends and the close blackout.
- **Auth:** Filing Intel, capital-flow, and personality routers all declare `Depends(require_api_key_if_set)`. Raw-auth tests deny missing/wrong keys.
- **Ticker path safety:** Personality and flowscan reject `../`, slashes, and NUL. Personality also rejects symlink/reparse cache files.
- **Flowscan / personality JS XSS:** `capitalFlowScanner.js` and `stockPersonality.js` escape ticker, error, and metric strings through `format.js`.
- **Short histories / CLV:** Personality returns unavailable for `< 2` bars; zero-range CLV stays `0.5`. Flowscan requires 60 bars.
- **Non-UTF8 CSV:** Personality `_read_ohlcv_file` returns `None` and does not crash.
- **Integration glue:** `index.html`, `app.js`, `router.js`, `researchTabs.js`, and `test_static_router.py` expose Flow scan and Personality on the Research desk. CSS for tier badges is in `readability.css`.
- **Precedence:** `explicit_tier` still wins over type/form/text. Earnings text that also mentions a price target stays Tier 2. Investor day plus earnings stays Tier 2.

## Files changed

- `schwab_skill/config/catalyst_tiers.json`
- `schwab_skill/core/catalyst_tiers.py`
- `schwab_skill/core/capital_flow_scanner.py`
- `schwab_skill/core/stock_personality.py`
- `schwab_skill/webapp/routes/stock_personality.py`
- `schwab_skill/webapp/static/modules/filingIntel.js`
- `schwab_skill/tests/test_catalyst_tiers.py`
- `schwab_skill/tests/test_capital_flow_scanner.py`
- `schwab_skill/tests/test_stock_personality.py`
- `schwab_skill/tests/js/filingIntel.test.mjs`

## Tests run

Pytest was run from `schwab_skill/` so `config` imports resolve. The repo-root invocation of the same files fails at collection with `ModuleNotFoundError: config`.

```
D:\TradingBot\schwab_skill\.venv\Scripts\python.exe -m pytest tests/test_catalyst_tiers.py tests/test_capital_flow_scanner.py tests/test_stock_personality.py tests/test_static_router.py -q --maxfail=0
```
**68 passed**, 2 warnings, 0 failed.

```
node --test tests/js/filingIntel.test.mjs tests/js/capitalFlowScanner.test.mjs tests/js/stockPersonality.test.mjs
```
**15 passed**, 0 failed.

```
D:\TradingBot\schwab_skill\.venv\Scripts\python.exe -m ruff check core/catalyst_tiers.py core/capital_flow_scanner.py core/stock_personality.py config.py webapp/routes/filing_intel.py webapp/routes/capital_flow_scanner.py webapp/routes/stock_personality.py webapp/main.py main.py scripts/run_capital_flow_scan.py tests/test_catalyst_tiers.py tests/test_capital_flow_scanner.py tests/test_stock_personality.py tests/test_static_router.py
```
All checks passed.

```
D:\TradingBot\schwab_skill\.venv\Scripts\python.exe -m mypy core/catalyst_tiers.py core/capital_flow_scanner.py core/stock_personality.py webapp/routes/filing_intel.py webapp/routes/capital_flow_scanner.py webapp/routes/stock_personality.py scripts/run_capital_flow_scan.py tests/test_catalyst_tiers.py tests/test_capital_flow_scanner.py tests/test_stock_personality.py
```
Success: no issues found in 10 source files.

## Signal-edge note (read-only)

These slices are display/research panels. They do not change `signal_scanner.py`, backtest, live sort, or plugin modes. `signal_edge_ledger.json` currently says `plugin_live: regime_v2_only`. No profit-factor numbers were recomputed in this review. `schwab_skill/phase1_progress_signal_gate.json` is not present at the skill root; the fixture copy ranks only measured samples.

## Caveats

- Dashboard UI was not re-verified on `https://127.0.0.1:8182/` because this slice forbids scheduler/uvicorn restarts.
- Personality disk loads now default to the New York `market_today()` cutoff. Callers that inject bars still own the series unless they pass `as_of`.
- Combined Phase 2/3 is now Tier 1 by keyword. Operators can still override with `explicit_tier`.
- Branch was not pushed or merged.
