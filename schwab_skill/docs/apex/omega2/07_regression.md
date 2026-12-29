# Omega II 07: Regression closure

Date: 2026-12-28. Status: **11 of 13 failures closed; 2 await an operator decision.**

## Summary

- Final suite `python -m pytest -q --override-ini addopts= --ignore=tests/test_property_historical_fixes.py --ignore=tests/test_property_invariants.py`: 2,545 passed, 2 failed, 3 skipped. The count grew from the original run because concurrent agents added tests.
- Property tests on the project venv: 32 passed.
- `python -m ruff check .` passes.
- All 13 original failures reproduce on `%TEMP%\omega2_baseline`.
- Machine-readable results: `validation_artifacts/omega2/regression.json`.

## Disposition

| Test | Disposition | Baseline | HEAD 39c02b8 |
|---|---|---|---|
| `tests/test_conviction_paper.py::test_flag_defaults_off_and_bear_regime_default_unchanged` | fixed: test isolation | fails | fails |
| `tests/test_conviction_paper.py::test_reply_parser_and_discord_hook_exist` | fixed: test portability | fails | fails |
| `tests/test_llm_endpoint.py::test_resolve_openai_default` | fixed: test isolation | fails | fails with operator .env |
| `tests/test_price_cache_sync.py::test_refresh_writes_compact_and_syncs_existing_cache` | open: operator decision | fails | passes |
| `tests/test_price_cache_sync.py::test_refresh_dry_run_leaves_compact_and_cache_untouched` | open: operator decision | fails | passes |
| `tests/test_saas_worker_busy.py::test_clear_worker_busy_is_token_scoped` | fixed: production defect | fails | fails |
| `tests/test_scan_detail_chart_ui.py::test_vendored_lightweight_charts_matches_pinned_sri` | fixed: repository defect | fails | fails on autocrlf export; HEAD blob matches |
| `tests/test_scan_detail_chart_ui.py::test_vendored_chart_library_is_served` | fixed: repository defect | fails | fails on autocrlf export; HEAD blob matches |
| `tests/test_sec_filing_archive.py::test_backfill_refuses_a_placeholder_user_agent` | fixed: test isolation | fails | fails with operator .env |
| `tests/test_static_router.py::test_app_js_sse_uses_builder_for_api_key_compat` | fixed: stale contract | fails | passes |
| `tests/test_swing_paper.py::test_fit_report_script_is_one_pass_and_does_not_fetch` | fixed: test portability and script encoding | fails | fails |
| `tests/test_tab_agent_override.py::test_reject_retires_shadow_and_promote_then_rollback` | fixed: stale contract | fails | passes |
| `tests/test_tab_agent_replay.py::test_research_replay_scores_a_winner_and_a_loser` | fixed: test isolation | fails | fails with operator .env |
| `tests/test_weekly_chart.py::test_daily_chart_stays_capped_and_weekly_is_one_resample` | fixed: test isolation | same code; not reproduced in isolation | same code; not reproduced in isolation |

## Failure details

### `tests/test_conviction_paper.py::test_flag_defaults_off_and_bear_regime_default_unchanged`

- Observed: get_sec_user_agent(tmp_path) returned the operator's configured SEC contact.
- Expected: Empty string when unset.
- Root cause: SEC_USER_AGENT is set in the Windows user environment and the test did not clear it.
- Predates Omega II: yes. Baseline: fails. HEAD: fails.
- Production impact: No.
- Corrective action: Clear CONVICTION_PAPER_*, SEC_USER_AGENT and EDGAR_USER_AGENT in the test.
- Verification: Passes in the targeted rerun after a dashboard import and in the final full suite.

### `tests/test_conviction_paper.py::test_reply_parser_and_discord_hook_exist`

- Observed: UnicodeDecodeError from cp1252 while reading discord_confirm.py.
- Expected: Source files are read and the hook names are found.
- Root cause: Path.read_text() used the Windows locale encoding on UTF-8 source.
- Predates Omega II: yes. Baseline: fails. HEAD: fails.
- Production impact: No.
- Corrective action: Read the source files as UTF-8.
- Verification: Passes in the targeted rerun after a dashboard import and in the final full suite.

### `tests/test_llm_endpoint.py::test_resolve_openai_default`

- Observed: api_key was the operator's MIROFISH_API_KEY.
- Expected: api_key equals the test's OPENAI_API_KEY.
- Root cause: A lazy webapp.main import promoted the repo .env into os.environ after _pristine_process_env had run.
- Predates Omega II: yes. Baseline: fails. HEAD: fails with operator .env.
- Production impact: No.
- Corrective action: Clear MIROFISH_API_KEY and OPENAI_KEY in the test, and block repo .env promotion in conftest.
- Verification: Passes in the targeted rerun after a dashboard import and in the final full suite.

### `tests/test_price_cache_sync.py::test_refresh_writes_compact_and_syncs_existing_cache`

- Observed: AttributeError: refresh_backtest_bars has no attribute run_refresh.
- Expected: Refresh writes compact bars and syncs an existing price_cache file.
- Root cause: The uncommitted operator script replaced the HEAD script added by 8925570 (#131). The operator version has no run_refresh and writes compact/eod and compact/eod_extra.
- Predates Omega II: yes. Baseline: fails. HEAD: passes.
- Production impact: Yes. The scheduled nightly refresh does not sync price_cache, and core.trading_os.bars.load_compact cannot see the eod/eod_extra layout. Of 132 price_cache tickers, 44 agree with compact overlap, 87 mismatch, 1 is missing, and none of the agreeing tickers is behind compact.
- Corrective action: Left failing for an operator decision. The operator's scheduled script is preserved apart from the ruff E741 rename. Adding a dormant run_refresh would hide the gap, and wiring the sync in would flag 87 cache tickers.
- Verification: Still fails in the final full suite. Passes on HEAD 39c02b8. tests/test_backtest_data_refresh.py passes.

### `tests/test_price_cache_sync.py::test_refresh_dry_run_leaves_compact_and_cache_untouched`

- Observed: AttributeError: refresh_backtest_bars has no attribute run_refresh.
- Expected: Dry run writes neither compact nor price_cache.
- Root cause: The uncommitted operator script replaced the HEAD script added by 8925570 (#131). The operator version has no run_refresh and writes compact/eod and compact/eod_extra.
- Predates Omega II: yes. Baseline: fails. HEAD: passes.
- Production impact: Yes. The scheduled nightly refresh does not sync price_cache, and core.trading_os.bars.load_compact cannot see the eod/eod_extra layout. Of 132 price_cache tickers, 44 agree with compact overlap, 87 mismatch, 1 is missing, and none of the agreeing tickers is behind compact.
- Corrective action: Left failing for an operator decision. The operator's scheduled script is preserved apart from the ruff E741 rename. Adding a dormant run_refresh would hide the gap, and wiring the sync in would flag 87 cache tickers.
- Verification: Still fails in the final full suite. Passes on HEAD 39c02b8. tests/test_backtest_data_refresh.py passes.

### `tests/test_saas_worker_busy.py::test_clear_worker_busy_is_token_scoped`

- Observed: Clearing the older token removed the newer busy stamp.
- Expected: The newer stamp survives.
- Root cause: Tokens were task:time_ns(), so two calls in one clock tick produced the same token.
- Predates Omega II: yes. Baseline: fails. HEAD: fails.
- Production impact: Yes, in SaaS mode: a same-tick collision could clear a newer worker's busy stamp.
- Corrective action: Append a uuid4 suffix to the token in webapp/saas_redis.py.
- Verification: Passes in the targeted rerun after a dashboard import and in the final full suite.

### `tests/test_scan_detail_chart_ui.py::test_vendored_lightweight_charts_matches_pinned_sri`

- Observed: Vendored file hash did not match the pinned SRI.
- Expected: Hash matches the pinned SRI.
- Root cause: core.autocrlf=true converted 7 line endings to CRLF on checkout. The HEAD blob matches the pin.
- Predates Omega II: yes. Baseline: fails. HEAD: fails on autocrlf export; HEAD blob matches.
- Production impact: No functional impact. The fallback loader strips integrity before loading the local file.
- Corrective action: Add schwab_skill/.gitattributes marking webapp/static/vendor/** as -text and restore the LF bytes.
- Verification: Passes in the targeted rerun after a dashboard import and in the final full suite.

### `tests/test_scan_detail_chart_ui.py::test_vendored_chart_library_is_served`

- Observed: Served bytes did not match the pinned SRI.
- Expected: Served bytes match the pinned SRI.
- Root cause: Same CRLF conversion of the vendored file.
- Predates Omega II: yes. Baseline: fails. HEAD: fails on autocrlf export; HEAD blob matches.
- Production impact: No functional impact.
- Corrective action: Same .gitattributes and LF restoration.
- Verification: Passes in the targeted rerun after a dashboard import and in the final full suite.

### `tests/test_sec_filing_archive.py::test_backfill_refuses_a_placeholder_user_agent`

- Observed: backfill_filing_archive returned ok=True.
- Expected: ok=False and no request.
- Root cause: The repo .env EDGAR_USER_AGENT was promoted into os.environ, and backfill falls back to the configured contact.
- Predates Omega II: yes. Baseline: fails. HEAD: fails with operator .env.
- Production impact: No. The placeholder is never sent; only a real configured contact is used.
- Corrective action: Clear EDGAR_USER_AGENT and SEC_USER_AGENT in the test.
- Verification: Passes in the targeted rerun after a dashboard import and in the final full suite.

### `tests/test_static_router.py::test_app_js_sse_uses_builder_for_api_key_compat`

- Observed: app.js calls new EventSource(buildSseUrl(), { withCredentials: true }).
- Expected: The literal new EventSource(buildSseUrl()).
- Root cause: SSE auth moved from a query-string API key to the HttpOnly session cookie; /api/events rejects query keys.
- Predates Omega II: yes. Baseline: fails. HEAD: passes.
- Production impact: No. The new behavior is the intended auth hardening.
- Corrective action: Update the contract to require the builder, withCredentials, and no api_key in the URL.
- Verification: Passes in the targeted rerun after a dashboard import and in the final full suite.

### `tests/test_swing_paper.py::test_fit_report_script_is_one_pass_and_does_not_fetch`

- Observed: Exit 9009: python3 resolved to the Microsoft Store alias.
- Expected: The report script exits 0 and writes the expected report.
- Root cause: Hardcoded python3. Behind it, the script wrote locale-encoded output and read the operator's price cache.
- Predates Omega II: yes. Baseline: fails. HEAD: fails.
- Production impact: Minor. On Windows the report file was written in the locale encoding.
- Corrective action: Use sys.executable, write UTF-8, and add an optional --skill-dir that defaults to the repo.
- Verification: Passes in the targeted rerun after a dashboard import and in the final full suite.

### `tests/test_tab_agent_override.py::test_reject_retires_shadow_and_promote_then_rollback`

- Observed: promote exited 2: sample size 0 is below the floor of 30.
- Expected: promote exits 0.
- Root cause: The Wave III manual-promotion sample gate now refuses unsampled candidates.
- Predates Omega II: yes. Baseline: fails. HEAD: passes.
- Production impact: No. The gate is intended.
- Corrective action: Assert the refusal first, then supply an eligible score and keep the promote and rollback checks.
- Verification: Passes in the targeted rerun after a dashboard import and in the final full suite.

### `tests/test_tab_agent_replay.py::test_research_replay_scores_a_winner_and_a_loser`

- Observed: sortino was None.
- Expected: A non-zero sortino.
- Root cause: The repo .env BACKTEST_PRICE_CACHE_DIR was promoted into os.environ, so scoring read the operator's price cache.
- Predates Omega II: yes. Baseline: fails. HEAD: fails with operator .env.
- Production impact: No.
- Corrective action: Clear BACKTEST_PRICE_CACHE_DIR in the test.
- Verification: Passes in the targeted rerun after a dashboard import and in the final full suite.

### `tests/test_weekly_chart.py::test_daily_chart_stays_capped_and_weekly_is_one_resample`

- Observed: Intermittent full-suite failure: calls[-1]['days'] was 215.
- Expected: 365.
- Root cause: A scan in an earlier test ran core.outcome_backfill.run_local_backfill on the operator's 1,854 decision packets. needed_history_days for that store is 215, and the pytest write block keeps its daily stamp from advancing.
- Predates Omega II: yes. Baseline: same code; not reproduced in isolation. HEAD: same code; not reproduced in isolation.
- Production impact: No. Test runs were fetching market history for operator packets.
- Corrective action: Redirect run_local_backfill for the repo skill dir to the pytest sandbox.
- Verification: Passes in the final full suite.

## Test isolation

`tests/conftest.py` now guards these operator side effects when they target the repo skill dir. Calls with a throwaway skill dir run unchanged.

- core.entry_timing_live_compare.write_live_entry_shadow_compare_report
- core.experiment_collector.harvest_scan
- core.ops_automation active and interrupted scan markers
- operator_desk.tick_operator_desk and core.tradeable_brief.tick_tradeable_brief (skipped)
- core.outcome_backfill.run_local_backfill
- core.observability and execution_persistence metric and exit-manager paths
- webapp.main.AUDIT_LOG_PATH
- retest_status and government_news snapshot paths
- config.bootstrap_dotenv_into_environ for the repo .env

A before-and-after file snapshot around `tests/test_scan_to_execute.py` showed no writes to the entry-timing compare report, the evidence log, or the experiment collector.

## Environment

The project venv already had the runtime requirements and hypothesis 6.179.0. pytest-cov, mypy, pip-audit, pytest-playwright and playwright were installed into that venv only. `pip check` reports no broken requirements. Playwright browsers were not downloaded.

## Changed files

- `tests/conftest.py`
- `tests/test_conviction_paper.py`
- `tests/test_llm_endpoint.py`
- `tests/test_sec_filing_archive.py`
- `tests/test_static_router.py`
- `tests/test_swing_paper.py`
- `tests/test_tab_agent_override.py`
- `tests/test_tab_agent_replay.py`
- `webapp/saas_redis.py`
- `scripts/swing_paper_fit_report.py`
- `scripts/refresh_backtest_bars.py`
- `.gitattributes`
- `webapp/static/vendor/lightweight-charts-4.1.3.standalone.production.js`

The vendored chart file now has the same bytes as the HEAD blob. No forbidden file was edited and no patch to one is required.

## Limitations

- The full suite ran while other agents edited the tree and the live dashboard and bot were running, so some runtime file changes during the run cannot be attributed.
- `.earnings_cache.json` and `.sector_map_cache.json` changed during one run and are not isolated.
- `tests/test_tab_agent_replay.py::test_parse_failure_retries_once_and_logs_the_raw_reply` fails when run directly after a dashboard import because log capture is empty. It passes alone and in the full suite and was left unchanged.
- `notifier._load_env` can still copy the repo `.env` into `os.environ` during a test.
- Files that were already unformatted at baseline were not reformatted, to keep the diffs small.
- `validate_all.py` was not run.

## Required next action

The operator should decide whether the scheduled `scripts/refresh_backtest_bars.py` should sync `price_cache`. If it should, `core/price_cache_sync.py` and `core/trading_os/bars.py` need to read `compact/eod` and `compact/eod_extra`, and the 87 overlapping mismatches need review before any write. If it should not, the two `run_refresh` tests should be retired.
