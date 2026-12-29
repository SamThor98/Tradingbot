# 11 — Market provenance

Date: 2026-12-28. Status: **implemented, awaiting dashboard restart and a new scan**. The scanner now records the market cutoffs it used, and the local cockpit routes pass their provenance arguments. Scans stored before this change still show an unknown cutoff. No plugin mode, `.env` value, ledger, or strategy threshold was changed.

## Findings

- Cockpit market freshness was the age of the last scan. `MarketContextProvider.normalize` stamped `utc_now()` and inferred a `live` badge, and `cockpit.js` overwrote the envelope with `last_scan.at`.
- The portfolio and blotter providers also stamp `utc_now()` as `as_of`.
- `is_market_regime_bullish` and `get_regime_v2_snapshot` use `df.iloc[-1]` and discard the bar date.
- `diagnostics.session_data_health.details.bar_last_date` comes from a separate SPY probe. It is shown as its own observation and is not used as the regime cutoff.
- The System ribbon said "market data live" whenever the quote probe returned a price.

## Clock vocabulary

Cockpit payloads carry a `timeline` with `clocks` and per-observation entries. Every clock is present and is `null` when unrecorded.

| Clock | Meaning |
|---|---|
| `market_observed_at` | Quote print time, or the session close of a completed daily bar |
| `last_completed_bar` | Latest completed NYSE session inside the input |
| `provider_retrieved_at` | When the provider call succeeded |
| `scan_completed_at` | When the scan finished |
| `calculated_at` | When the value was computed |
| `snapshot_generated_at` | When the payload was assembled |
| `requested_at` | When the caller asked for it; the cockpit fills this from the page request |

Each observation names its `basis`, `clock`, `source_at`, `state` (`fresh`, `stale`, `unknown`), and `live`. `provenance.as_of` now holds only the observation's own time. `provenance.notes.fetched_at_basis` says whether `fetched_at` is a provider retrieval or the snapshot time.

## Staleness rules

`core/providers/market_provider.py` and `webapp/static/modules/freshness.js` share one NYSE calendar with weekends, holidays, the recorded ad hoc closures, and 13:00 ET early closes.

- A daily bar is fresh when it is on or after the latest completed session. Otherwise it is stale and reports `sessions_behind`. A missing, future, or non-session date is unknown.
- A bar captured before its session close is marked partial. Its `market_observed_at` stays unknown and `last_completed_bar` is the prior session. Fresh and stale are then judged from `last_completed_bar`, and the reason names the partial session. A partial bar is never described as the latest completed session.
- `unknown` is not fresh. A missing scan stamp or missing regime cutoff keeps `freshness_state` as `unknown` and sets `is_stale` to true. Cockpit, Intel, and the provenance badge treat only `fresh` as fresh.
- A quote is live only when its own print is at most 600 s old during the 04:00–20:00 ET session. Outside that window a print from the last session's close is fresh but not live.
- A `live` badge is downgraded to `delayed` or `missing` unless the observation itself is live.

## Surface coverage

| Surface | Behavior |
|---|---|
| Today | Scan labels read `scan <age>`. `scanSurface` appends scan completion and accepts optional `diagnostics` for the regime cutoff. |
| Cockpit | Each lane badge shows its source time. The market lane lists regime, regime v2, SPY, VIX, sector, HMM, chart, and movers times plus all seven clocks. Older backend payloads render the cutoff as unknown. |
| Research | Portfolio freshness uses the quote clock. Quick check shows its daily-bar cutoff and ignores the request-time fallback in `lastQuickCheckAt`. The daily chart badge is judged by sessions. |
| Intel | Calculation time and the daily-bar cutoff are shown separately. Chain quotes use the quote clock. |
| System | The quote probe is live only with a current print. The summary separates scan completion from the regime cutoff. |

## Scanner and route wiring

These additions are diagnostic. Regime decisions, scores, gates, and signal selection are unchanged. A key is written only when its value is known.

| Key | Recorded from |
|---|---|
| `regime_market_cutoff`, `spy_prev_bar_date` | The SPY frame used by `is_market_regime_bullish` |
| `spy_retrieved_at`, `regime_calculated_at` | Return of the SPY history fetch and completion of the regime check |
| `regime_v2_market_cutoff`, `regime_v2_calculated_at` | The SPY frame and completion time of `get_regime_v2_snapshot` |
| `vix_market_cutoff` | The VIX frame used by regime v2 |
| `sector_market_cutoff` | Oldest last-bar date among the symbols read by `get_winning_sector_etfs` |
| signal `bar_date` | Last bar of the candidate's daily frame |

Regime v2 cutoffs are copied only when the snapshot is available. The sector cutoff is collected through a context-scoped capture, so existing function signatures stay the same.

`webapp/main.py` now passes:

- `requested_at` to the market, opportunities, portfolio, and order-preview builders.
- The scan completion time to `build_opportunities`.
- The account retrieval time to `build_portfolio`.
- The quote's own timestamp and retrieval time to `build_order_intent_preview` through `quote_as_of` and `quote_retrieved_at`. `quote_age_sec` is still `None`, so the pre-trade gate verdict is unchanged.

## Trading OS identity

`core/trading_os/provenance.build_provenance` adds `code_content_hash`, `source_state`, and `source_identity` from `webapp/runtime_identity.py` next to `code_version`. A `skill_dir` without its own `core/` records the loaded backend identity.

## Changed files

- `core/providers/market_provider.py`
- `core/cockpit_service.py`
- `sector_strength.py`
- `signal_scanner.py`
- `webapp/main.py`
- `core/trading_os/provenance.py`
- `webapp/static/modules/freshness.js`
- `webapp/static/panels/cockpit.js`
- `webapp/static/panels/healthRibbon.js`
- `webapp/static/modules/todayBoot.js`
- `webapp/static/screens/research.js`
- `webapp/static/panels/positionIntel.js`
- `tests/test_cockpit_contracts.py`
- `tests/test_omega2_provenance.py` (new)
- `tests/js/omega2Provenance.test.mjs` (new)

## Evidence

- `python -m ruff check` on the five Python files: passed. `ruff format --check` passed on four; `core/cockpit_service.py` keeps one pre-existing unformatted hunk.
- `python -m mypy core/providers/market_provider.py core/cockpit_service.py core/trading_os/provenance.py tests/test_omega2_provenance.py`: no issues.
- Related pytest run: 238 passed. Log: `validation_artifacts/omega2/11_provenance_pytest.log`.
- `node --test tests/js/*.test.mjs`: 227 passed. Log: `validation_artifacts/omega2/11_provenance_node.log`.
- `test_frontend_calendar_matches_backend` compares the Python and JavaScript calendars and verdicts.
- After the wiring change, `ruff check` passed on `signal_scanner.py`, `sector_strength.py`, `webapp/main.py`, `core/cockpit_service.py`, `core/providers/market_provider.py`, and `tests/test_omega2_provenance.py`.
- Scanner, regime, sector, and cockpit tests after the wiring change: 354 passed. Log: `validation_artifacts/omega2/11_provenance_wiring_pytest.log`.
- RT-08 follow-up: 128 related pytest cases and 9 provenance JS tests passed. Log: `validation_artifacts/omega2/11_provenance_rt08_pytest.log`.
- Artifact: `validation_artifacts/omega2/11_provenance.json`.
- Browser check on `https://127.0.0.1:8182/` against the pre-restart backend: cockpit showed "Market-data cutoff unknown" beside "Scan completed 2h ago · stale", Research showed "Market observation unknown", Intel showed calculation time and an unknown cutoff, and System showed the quote-based verdict.

## Limitations

- Scans stored before this change have no cutoffs or `bar_date` and remain unknown.
- `bar_date` is the daily bar behind the signal. When breakout confirmation replaces `price` with a live quote, that quote time is not recorded.
- Account marks and movers have no recorded source time.
- SaaS routes in `webapp/tenant_dashboard.py` do not pass the new provenance arguments.
- `from_diagnostics` reads `regime_v2` and `winning_sectors`, which the scanner does not write. Regime classification was left unchanged.
- The calendar has no future ad hoc closures and no grace period after the close.
- Weekly chart provenance outside Quick check keeps its seven-day budget because the payload note does not distinguish weekly bars.
- `validate_all.py` was not run because it rewrites shared artifacts.

## Required next action

1. Orchestrator restarts the dashboard, runs a scan, and confirms the cockpit regime cutoff.
2. The `app.js` owner can pass `diagnostics: scanDiag` to `scanSurface` and `quoteHealth` to `renderHealthRibbonSummary`.
3. The SaaS owner can mirror the provenance arguments in `webapp/tenant_dashboard.py`.
