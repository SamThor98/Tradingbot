# Schwab Trading Bot - OpenClaw Skill

Dual-API OAuth2, guardrails, Stage 2 logic, and Discord notifications.

## Architecture

| Module | Purpose |
|--------|---------|
| `logger_setup.py` | Console + rotating 5MB `trading_bot.log` |
| `notifier.py` | Discord alerts via webhook — varied kinds (heartbeat, signal, order, guardrail, hold, etc.) |
| `schwab_auth.py` | **Dual sessions**: Market (OHLCV) + Account (orders/balances) |
| `market_data.py` | `get_daily_history()`, `get_current_quote()` — Market Session only |
| `stage_analysis.py` | `is_stage_2()`, `check_vcp_volume()` — TA-Lib or pandas SMAs |
| `signal_scanner.py` | Two-stage scan pipeline: Stage A fast filter + Stage B heavy enrichment |
| `execution.py` | Guardrail Wrapper, `place_order()` — Account Session only |
| `main.py` | Daily heartbeat 9:25 AM, crash alert |
| `TradingSkill.py` | OpenClaw @tool: analyze_ticker_trend, get_account_status, execute_trade |

## Documentation map

Use this order to avoid duplicate/conflicting guidance:

- `README.md` (this file): operator entrypoint and command quick-reference
- `docs/README.md`: index of detailed specs/checklists in `schwab_skill/docs/`
- `wiki/index.md`: canonical compiled architecture/strategy knowledge map
- `Brain/`: human planning, journals, and decision notes (secondary to wiki and
  executable runbooks)

## Setup

1. Copy `.env.example` to `.env` and fill in:
   - `DISCORD_WEBHOOK_URL`, `DISCORD_USER_ID`
   - `SCHWAB_MARKET_APP_KEY`, `SCHWAB_MARKET_APP_SECRET`
   - `SCHWAB_ACCOUNT_APP_KEY`, `SCHWAB_ACCOUNT_APP_SECRET`
   - `SCHWAB_CALLBACK_URL=https://127.0.0.1:8182/` (must match app registration; browser auth uses port 8182)

2. Run dual OAuth: `python run_dual_auth.py` (complete both sessions)

3. `pip install -r requirements.txt`  
   TA-Lib optional: `pip install TA-Lib` (fallback to pandas if missing)

Dedicated always-on mini PC (local dashboard + overnight backtests): run
`python scripts/setup_local_ops_box.py` then `--apply-env` once `.env` exists.
See `wiki/local-ops-box.md`. Do not point the live tree at OneDrive or a USB SSD.

## OAuth quickstart (fastest safe path)

For the lowest-risk local auth setup:

1. Set required env vars in `.env`:
   - `SCHWAB_MARKET_APP_KEY`, `SCHWAB_MARKET_APP_SECRET`
   - `SCHWAB_ACCOUNT_APP_KEY`, `SCHWAB_ACCOUNT_APP_SECRET`
   - `SCHWAB_CALLBACK_URL`
   - `SCHWAB_MARKET_CALLBACK_URL`
2. Run `python scripts/fix_schwab_auth.py`.
3. Complete both browser flows (market, then account).
4. Verify with `python healthcheck.py`.

Canonical OAuth flow:

1. Validate app credentials and callback config.
2. Remove stale token files.
3. Run market OAuth and write `tokens_market.enc`.
4. Run account OAuth and write `tokens_account.enc`.
5. Verify both token paths via healthcheck.

Common misconfigurations:

| Symptom | Likely cause | Safe fix |
|---|---|---|
| Callback mismatch in browser | Redirect URI mismatch | Ensure Schwab app registration matches env callback URLs exactly |
| Only one of market/account works | App key/secret mismatch between app registrations | Recheck each `SCHWAB_MARKET_*` and `SCHWAB_ACCOUNT_*` pair |
| Healthcheck fails after auth | Stale/invalid token files | Re-run `python scripts/fix_schwab_auth.py` to clean + re-auth |

Required vs legacy/optional:

- **Required:** `SCHWAB_MARKET_APP_KEY`, `SCHWAB_MARKET_APP_SECRET`, `SCHWAB_ACCOUNT_APP_KEY`, `SCHWAB_ACCOUNT_APP_SECRET`, `SCHWAB_CALLBACK_URL`, `SCHWAB_MARKET_CALLBACK_URL`
- **Legacy/optional:** `SCHWAB_TOKEN_ENCRYPTION_KEY`, `SAAS_PLATFORM_MARKET_SKILL_DIR`

Legacy path (advanced only): `python run_dual_auth.py` or manual token injection workflows. Keep this for migrations/debugging; default path should remain `scripts/fix_schwab_auth.py`.

## Self-Study

The bot learns from trade outcomes: records filled BUY/SELL prices, computes round-trip returns, and analyzes performance by MiroFish conviction band and sector. With enough data (30+ round trips and 8+ samples in a band), it may suggest a minimum conviction floor using the first band where shrinkage-adjusted expectancy turns sustainably positive. `SELF_STUDY_MODE` is `off` / `shadow` / `live` (legacy `SELF_STUDY_ENABLED=true` maps to live). Shadow counts would-filter only. Demo calibration seeds and under-sampled books are refused. Runs automatically at 4:00 PM ET; or manually: `python scripts/run_self_study.py`.

## Hypothesis ledger & outcome scoring (calibration)

Use this to score **decision quality** for scanner signals (and optional full-report conclusions), separate from P&L.

1. Enable recording: set `HYPOTHESIS_LEDGER_ENABLED=true` in `.env`. Signals that actually send an alert append a row to `.hypothesis_ledger.json` with ticker, source, model id, input fingerprint, and structured prediction (direction, reference price, levels).
2. Full reports: `python full_report.py TICKER --record-hypothesis` appends one record when the flag above is on.
3. After enough calendar time, run `python scripts/score_hypothesis_outcomes.py` (scheduled or manual). Horizons default to T+1, T+5, T+20 trading days; override with `HYPOTHESIS_SCORE_HORIZONS=1,5,20` in `.env`.
4. Review aggregates: with `HYPOTHESIS_SELF_STUDY_MERGE=true`, `run_self_study()` adds `hypothesis_calibration` (hit rates by source) into `.self_study.json`.
5. Optional promotion gate: `HYPOTHESIS_PROMOTION_GUARD_ENABLED=true` causes `scripts/decide_and_promote_advisory_model.py` to veto promotion when combined scored hypotheses for **`signal_scanner` + `advisory`** fall below `HYPOTHESIS_PROMOTION_MIN_HIT_RATE` (requires at least `HYPOTHESIS_PROMOTION_MIN_N` scored outcome rows).

## Data quality & degraded execution

Market/SEC freshness is summarized as `data_quality` (`ok` | `degraded` | `stale` | `conflict`) plus `data_quality_reasons`. Scanner diagnostics, Discord scan summaries, and live order responses (`_data_quality` / shadow result) include this when available.

- **Defaults:** `DATA_QUALITY_EXEC_POLICY=off` — no execution change.
- **Strict:** set `DATA_QUALITY_EXEC_POLICY=block_risk_increasing` to block new BUY/opening risk at the **guardrail wrapper** when quality is not `ok` (exits/reducing orders still allowed). Use `warn` for log-only.
- Tunables: `DATA_QUOTE_MAX_AGE_SEC`, `DATA_BAR_MAX_STALENESS_DAYS`, `DATA_EDGAR_MAX_AGE_HOURS`, optional `DATA_CROSSCHECK_ENABLED` (Schwab quote vs yfinance last).
- Regime/data outage safety default is fail-closed: `RISK_FAIL_CLOSED_ON_DATA_OUTAGE=true` blocks new entries when regime data checks fail. Set to `false` only for explicit fail-open troubleshooting.

## Guardrails

- **Configurable via .env**: `MAX_TOTAL_ACCOUNT_VALUE`, `MAX_POSITION_PER_TICKER`, `MAX_TRADES_PER_DAY`
- Defaults: $500k total, $50k per ticker, 20 trades/day
- **Sector filter**: Only trades in sectors outperforming SPY (set `SECTOR_FILTER_ENABLED=false` to disable)

On block: returns error string, sends Discord warning. BUY orders get 7% trailing stop; success alert on fill. Trailing stop failure triggers error alert.

## Simulation Viewer

Each MiroFish run gets a unique Simulation ID. Discord shows a link like `http://localhost:3000/simulation/sim_abc123` to open the interactive view. Run the viewer server:

```
python scripts/simulation_viewer.py
```

Configure `SIMULATION_VIEWER_URL` in `.env` if using a different host/port.

## Discord

- **Webhook:** Alerts use distinct types (heartbeat, signal, order_filled, guardrail, hold_reminder, etc.) with different colors and emojis.
- **Slash command:** Users run `/scan` in Discord to trigger a new signal scan on demand. Requires `applications.commands` scope when inviting the bot.

## Web Dashboard

A FastAPI-powered website is available under `webapp/` with a modern UI for:
- status (market/account token health)
- running scans + reviewing diagnostics
- queueing pending trades from scan results
- approve/reject workflows backed by SQLite persistence
- portfolio and sector snapshots
- quick ticker checks

The main dashboard (`webapp/static/index.html`) is organized around **today’s workflow** (health → blockers → scan & pending approvals → quick ticker check), with a **Tools** grid for jumping to deeper capabilities. **Simple / Standard / Pro** (saved in `localStorage`) trims or expands what appears above the fold; diagnostics, detailed status, SEC compare depth, and several panels use a shared **disclosure** pattern and **lazy-load** their backing API calls when sections scroll into view—**Refresh All** still loads everything. Preset **Expert** mode remains the server-backed `standard` vs `expert` setting on `/api/settings/profile` (separate from the display layout).

Run (from `schwab_skill/`):

```
python scripts/start_local_dashboard.py
```

Then open:

```
https://127.0.0.1:8182/
```

That HTTPS port is the operator dashboard (Schwab OAuth callback). Do not use `uvicorn --port 8000` for local UI work.

**Legal:** The dashboard footer links to **`/static/legal.html`** (not investment advice, third-party trademark notice, risk and “as is” terms). Operators should review **`docs/LEGAL_DISCLOSURES.md`** and have counsel adapt it for your jurisdiction and offering.

## Multi-tenant SaaS API (`webapp/main_saas.py`)

Production-oriented API: Supabase JWT auth, encrypted per-user Schwab tokens, Postgres-friendly pooling, Celery workers with **separate queues** (`scan`, `orders`), Redis-backed scan cooldown and rate limits, audit log table, and per-request `X-Request-ID`.

**Live execution defaults:** New users have `live_execution_enabled=false` until they call `POST /api/settings/enable-live-trading` (risk checkbox + typing `ENABLE`) with Schwab account **and** market materialization ready (same bar as scans). Broker orders are **not** accepted via `POST /api/orders/execute` (returns 410); use `POST /api/pending-trades` then `POST /api/trades/{id}/approve` with JSON `{"typed_ticker":"TICKER"}` so each live order requires an explicit in-app confirmation. The hosted dashboard exposes the same controls under Strategy Presets.

**Run API (from `schwab_skill/`):**

```
uvicorn webapp.main_saas:app --host 0.0.0.0 --port 8000
```

### Minimal production checklist (simple mode)

Set these env vars before first deploy (API + worker where applicable):

- `DATABASE_URL`, `REDIS_URL`
- `CREDENTIAL_ENCRYPTION_KEY`
- `OAUTH_STATE_SECRET`
- `SUPABASE_JWT_SECRET`, `SUPABASE_JWT_AUDIENCE`, `SUPABASE_JWT_ISSUER`
- `WEB_ALLOWED_ORIGINS`
- `SCHWAB_MARKET_APP_KEY`, `SCHWAB_MARKET_APP_SECRET`
- `SCHWAB_ACCOUNT_APP_KEY`, `SCHWAB_ACCOUNT_APP_SECRET`
- `SCHWAB_CALLBACK_URL`, `SCHWAB_MARKET_CALLBACK_URL`

Optional but recommended:

- `WEB_INTERNAL_API_KEY` (protects `/metrics`; use request header `X-Internal-Key`)

**Run workers** (same working directory, same env as API):

```
celery -A webapp.tasks worker -Q scan,orders,celery --loglevel=info
```

**Database migrations (Postgres or existing SQLite file):**

```
alembic upgrade head
```

Empty Postgres: run once `python scripts/saas_bootstrap.py` or set `SAAS_BOOTSTRAP_SCHEMA=1` for a single API boot (creates schema + stamps `saas002`). Set `SAAS_RUN_ALEMBIC=1` on API startup to auto-run `alembic upgrade head` (optional). Local SQLite still auto-creates tables via SQLAlchemy when `DATABASE_URL` is sqlite.

**Schwab + SaaS:**

- Platform registers **market** and **account** developer apps; set `SCHWAB_MARKET_*` and `SCHWAB_ACCOUNT_*` on API and workers.
- **Browser OAuth:** Set `SCHWAB_CALLBACK_URL` (account app) and `SCHWAB_MARKET_CALLBACK_URL` (market app, e.g. `…/api/oauth/schwab/market/callback`). The hosted dashboard shows **Connect Schwab (account)** and **Connect Schwab (market)** in **Connect Schwab & setup**, with plain-language copy and a default **Schwab setup guide** at `/static/connect-schwab-guide.html` unless `WEB_IMPLEMENTATION_GUIDE_URL` is set (`docs/CONNECT_SCHWAB_END_USERS.md`).
- **API upload:** Each user can POST `/api/credentials/schwab` with `account_oauth_json` and `market_oauth_json` (encrypted at rest), or legacy `access_token` / `refresh_token` (account only) plus **`SAAS_PLATFORM_MARKET_SKILL_DIR`** for a shared platform `tokens_market.enc` if you skip per-user market OAuth.

**Health:** `GET /api/health/live`, `GET /api/health/ready` (`/ready` checks DB, Redis, and reachable Celery workers on `scan` + `orders`; set `SAAS_HEALTH_REQUIRE_REDIS=0` to skip Redis in dev).

**Deploy:** see `docs/SAAS_DEPLOYMENT.md` and `docker-compose.saas.yml`. Supabase: start from `env.supabase.example` (copy to `.env`, fill `PASTE_*` placeholders).

## Run

- Heartbeat/scheduler: `python main.py`
- OpenClaw: copy to `~/.openclaw/skills/schwab-api/` or `workspace/skills/`

## Validation

**Single command of record (full strict pipeline, from `schwab_skill/`):**

```
python scripts/validate_all.py --profile local --strict
```

From the repository root you can run the same via `make validate` or `just validate` (see root `Makefile` / `Justfile`).

**Quick pre-push gate (ruff + unit tests + mypy error-count ratchet):**

```
python -m ruff check .
python -m pytest -q
python scripts/validate_typecheck_ratchet.py
```

Or from the repo root: `make check` / `just check`.

Hardening pipeline (includes plugin-mode checks, execution quality, exit manager, event risk, regime v2):

```
python scripts/validate_all.py --profile local --strict --skip-backtest
```

`validate_all.py` now includes `validate_data_integrity.py` in local/server/ci flows. Configure these when PM experiment fixtures are available:

- `DATA_INTEGRITY_UNIVERSE_FILE` (frozen universe JSON)
- `DATA_INTEGRITY_PM_HISTORICAL_FILE` (historical PM snapshots JSON)
- optional: `DATA_INTEGRITY_START_DATE`, `DATA_INTEGRITY_END_DATE`

If fixture paths are not set, the data-integrity step emits a skipped artifact (non-fatal) so the pipeline remains deterministic across environments.

Additional references:
- `VALIDATION_MATRIX.md` (environment gates and pass/fail criteria)
- `docs/GUARDRAIL_VALIDATION_MATRIX.md` (guardrail-specific test IDs, severities, and promotion-blocking criteria)
- `VALIDATION_RUNBOOK.md` (how to run validations in local/server/container/CI)
- `CANARY_RUNBOOK.md` (controlled live canary and rollback rules)
- `docs/AGENT_INTELLIGENCE_IMPLEMENTATION_PLAN.md` (dynamic weighting, meta-policy, uncertainty, and promotion gates)

## Continuous Strategy Improvement (Hybrid)

Fast CI checks (PR/push):

```
python scripts/validate_docs_governance.py
python scripts/validate_ops_excellence.py
python scripts/validate_decision_dashboard_contract.py
python scripts/validate_typecheck_ratchet.py
python scripts/validate_signal_quality.py
python scripts/validate_scanner_parallelization.py
python scripts/validate_shadow_mode.py
```

Scheduled CI validation (artifact-producing):

```
python scripts/validate_all.py --profile ci --skip-backtest --strict
```

Server heavy cycle (nightly/weekly):

```
python scripts/run_continuous_strategy_cycle.py --strict
```

This heavy cycle runs:
- `validate_all.py --profile server --strict`
- `run_strategy_tune_cycle.py` (dry-run promotion decision)
- `validate_backtest.py --promotion --warn-on-regression`

A compact status artifact is written to:
- `validation_artifacts/continuous_validation_status.json`

Dashboard/API exposure:
- `GET /api/status` -> `validation_status`
- `GET /api/validation/status`

### Promotion Guard (Signed Approval Ledger)

Promotion apply is blocked by default in unattended environments. The
preferred approval mechanism is the **signed promotion ledger** — an
append-only, SHA-256-chained JSONL file at
`scripts/promotion_ledger.jsonl`. Every apply requires a fresh, matching
ledger entry; the chain is re-verified on every run so a tamper rejects
the apply outright.

Operator workflow:

```
# 1. Drop a signed approval into the ledger.
python scripts/promotion_ledger.py append \
    --target strategy_champion_params \
    --reason "Sprint 7 walk-forward green; PF +0.04 on 5/5 windows"

# 2. Optional pre-flight (exit 0 iff fresh + chain intact).
python scripts/promotion_ledger.py check --target strategy_champion_params

# 3. Apply. No env var needed when a recent ledger entry exists.
python scripts/decide_strategy_promotion.py --challenger-artifact <artifact> --apply
python scripts/decide_and_promote_advisory_model.py --apply --strict --promotion
```

Approvals expire after 24h by default (callers may pass a different
`max_age_hours`). Inspect or audit the chain anytime:

```
python scripts/promotion_ledger.py tail --n 20
python scripts/promotion_ledger.py verify
```

**Target strings** are how each script binds to its ledger entry. Keep
them stable and grep-friendly:
- `scripts/decide_strategy_promotion.py`         → `strategy_champion_params`
- `scripts/decide_and_promote_advisory_model.py` → `advisory_model`
- `scripts/run_advisory_retrain_cycle.py`        → `advisory_retrain_cycle`
- `scripts/run_strategy_tune_cycle.py`           → `strategy_tune_cycle`

**Legacy fallback (deprecated):** `MANUAL_PROMOTION_APPROVED=1` still
unblocks an apply during the transition window, but emits a deprecation
warning. Prefer the ledger so the audit trail captures who, what, and
when. Remove the env var from runbooks once every operator has migrated.

**Local-dev escape hatch:** set `PROMOTION_LEDGER_SKIP=1` to bypass the
ledger entirely (only safe for local sandboxing — never set in CI).

## Advisory Model (Phase 1)

Phase 1 is advisory-only and adds calibrated `P(up in 10d)` to scan results.
Execution behavior is unchanged.

Champion/challenger workflow:

```
python scripts/train_and_evaluate_challenger.py --profile promotion --allow-model-upgrades --strict --promotion
python scripts/decide_and_promote_advisory_model.py --strict --promotion
```

Apply a promotion (atomic backup + activate):

```
python scripts/decide_and_promote_advisory_model.py --strict --promotion --apply --notify
```

Scheduled wrappers:

```
python scripts/scheduled_advisory_weekly.py         # dry-run by default
python scripts/scheduled_advisory_weekly.py --apply # apply if challenger qualifies
python scripts/scheduled_advisory_daily_report.py
```

Train model artifact:

```
python scripts/train_advisory_model.py --max-tickers 250
```

Promotion-grade training (denser folds + model-upgrade candidate path):

```
python scripts/train_advisory_model.py --profile promotion --allow-model-upgrades --max-tickers 250
```

Validate model gates:

```
python scripts/validate_advisory_model.py --strict
```

Promotion gate validation:

```
python scripts/validate_advisory_model.py --strict --promotion
```

Promotion flow and scanner concurrency checks:

```
python scripts/validate_scanner_parallelization.py
python scripts/validate_promotion_flow.py
```

Spec:
- `ADVISORY_MODEL_SPEC.md` (feature/label schema, walk-forward setup, acceptance gates)

## Plugin Modes (OFF | SHADOW | LIVE)

All new plugins follow the same rollout pattern:
- `off`: legacy behavior preserved.
- `shadow`: compute + diagnostics only, no behavior changes.
- `live`: enforce gates/resize/actions.

Current plugin modes:
- `EXEC_QUALITY_MODE`
- `EXIT_MANAGER_MODE`
- `EVENT_RISK_MODE`
- `CORRELATION_GUARD_MODE` (config-ready)
- `REGIME_V2_MODE`

Defaults: `EXEC_QUALITY_MODE` and `EVENT_RISK_MODE` were promoted to `live`
(2026-Q2) — see `docs/RELEASE_NOTES_PLUGIN_PROMOTIONS.md` and the signed
`scripts/promotion_ledger.jsonl`. All other plugins still default to `off`,
so production behavior for those remains legacy until explicitly enabled.

## Recommended Rollout Sequence

1. ✅ `EXEC_QUALITY_MODE=shadow` -> `live` (promoted 2026-Q2; bare default is now `live`)
2. ✅ `EVENT_RISK_MODE=shadow` -> `live` (promoted 2026-Q2; bare default is now `live`)
3. ✅ `REGIME_V2_MODE=live` (operator-signed 2026-10-06; ledger seq 20). Correlation guard stays off.
4. ✅ `EXIT_MANAGER_MODE=shadow` -> `live` (operator-promoted after shadow run; ledger seq 6)
5. 🟡 `CORRELATION_GUARD_MODE=shadow` (entered shadow 2026-06-10 via `.env`; ledger seq 5)

Step 3 is live as of ledger seq 20. Step 5 (`CORRELATION_GUARD_MODE`) stays
off until a later signed week. The 2026-10-06 capped replay of
`stage2_pts52w_cap37` says `proceed` (PF mean 1.2137, worst era 1.1054, worst
drawdown 15.61% at 10% size and 100% gross). The cap37 unsorted shadow beats
the live cut on point estimates; the week-block intervals overlap, so
`SCAN_LIVE_SORT_KEY` stays `signal_score`.

P0 operating stack (Stages 2c–2d): live 1% breakout buffer + live exit grace
+ live rank-v2 p76 trim + live pts_52w≤37
(`python scripts/apply_signal_stack_enforced_env.py`). Offline combined stack
clears PF gates under the cap (p76; p75 fails `late_bull`). Rank filter
promoted 2026-07-16 (ledger seq 15) and retuned to p76 2026-07-22; keep
`SCAN_LIVE_SORT_KEY=signal_score` until a separate sort-key promotion.

Promote one plugin at a time, hold for at least one full market week, then proceed.
Every promotion appends a signed entry to `scripts/promotion_ledger.jsonl`
(`python scripts/promotion_ledger.py append --target <KEY>=live --reason "<why>"`).

## Env Var Reference (New Plugins)

Execution Quality:
- `EXEC_QUALITY_MODE=off|shadow|live` (default `live` — promoted 2026-Q2)
- `EXEC_SPREAD_MAX_BPS` (default `35`)
- `EXEC_SLIPPAGE_MAX_BPS` (default `20`)
- `EXEC_REPRICE_ATTEMPTS` (default `2`)
- `EXEC_REPRICE_INTERVAL_SEC` (default `3`)
- `EXEC_USE_LIMIT_FOR_LIQUID` (default `true`)

Exit Manager:
- `EXIT_MANAGER_MODE=off|shadow|live` (default `off`)
- `EXIT_PARTIAL_TP_R_MULT` (default `1.5`)
- `EXIT_PARTIAL_TP_FRACTION` (default `0.5`)
- `EXIT_BREAKEVEN_AFTER_PARTIAL` (default `true`)
- `EXIT_MAX_HOLD_DAYS` (default `12`)

Event Risk:
- `EVENT_RISK_MODE=off|shadow|live` (default `live` — promoted 2026-Q2)
- `EVENT_BLOCK_EARNINGS_DAYS` (default `2`)
- `EVENT_MACRO_BLACKOUT_ENABLED` (default `false`)
- `EVENT_ACTION=block|downsize` (default `block`)
- `EVENT_DOWNSIZE_FACTOR` (default `0.5`)
- Optional macro date sources:
  - `EVENT_MACRO_BLACKOUT_DATES=YYYY-MM-DD,YYYY-MM-DD`
  - `.macro_event_blackouts.json` (`{"dates": [...]}`)

Regime v2:
- `REGIME_V2_MODE=off|shadow|live` (default `off`)
- `REGIME_V2_ENTRY_MIN_SCORE` (default `55`)
- `REGIME_V2_SIZE_MULT_HIGH` (default `1.0`)
- `REGIME_V2_SIZE_MULT_MED` (default `0.7`)
- `REGIME_V2_SIZE_MULT_LOW` (default `0.4`)

Strategy Tune/Promotion:
- `python scripts/run_strategy_tune_cycle.py`
- `python scripts/run_optimization_batch.py --runs 24 --timeout-seconds 3600`
- `python scripts/rank_optimization_candidates.py --min-oos-pf 1.15 --min-trades 35`
- `python scripts/validate_pf_robustness.py --fast-smoke`

## Canary and Rollback

Canary:
1. Set plugin mode to `shadow`, run for 3-5 sessions.
2. Confirm diagnostics trend is stable (no sharp jump in block/error rates).
3. Promote to `live` for a reduced-size canary account/session.
4. Run `python scripts/validate_all.py --profile local --strict --skip-backtest` daily during canary week.

Rollback:
1. Switch affected plugin mode back to `off`.
2. Re-run validation pipeline.
3. Verify execution events return to baseline (`validate_observability_gates` details).
4. If strategy promotion was applied, restore prior champion params/artifact.

## Weekly Operational Checklist

Review these every week before increasing rollout scope:
- PF (`profit_factor_net`) trend and OOS PF stability.
- Expectancy (`avg_return_net_pct`) non-negative and not degrading.
- Worst drawdown (`max_drawdown_net_pct`) within cap.
- Slippage/spread pressure (`exec_quality_*` events and diagnostics).
- Block/resize rates:
  - event risk (`event_risk_blocked`, `event_risk_downsized`)
  - regime v2 (`regime_v2_blocked`, `regime_v2_sized`)
  - guardrails (`guardrail_blocked_order`)

## Engineering Baseline

Standard local tooling (run from **`schwab_skill/`** unless noted):

- Lint: `python -m ruff check .`
- Format: `python -m ruff format .`
- Test: `python -m pytest -q`
- Typecheck: `python -m mypy` (behavior is pinned in `pyproject.toml`; use **`python scripts/validate_typecheck_ratchet.py`** to enforce the repo’s error budget)
- Quick gate from repo root: `make check` or `just check` (ruff + pytest + ratchet)

On **Windows**, use `just`/PowerShell or your venv’s `python`; GNU `make` may require a separate install (see root `Makefile` commentary).

Install dependencies:

```
pip install -r requirements-dev.txt
```

## How the new TradingBot OS works and how to run it on my PC

This is the plain-language guide. You do not need to be an engineer to use it.

### What changed

Your backtests used to land in lots of places: dashboard history, CSV files, and folders of JSON. The OS now keeps **one catalog** and **one folder per run**.

- **Catalog (the source of truth):** local SQLite at `schwab_skill/webapp/webapp.db`. You do not need Supabase or `DATABASE_URL` for the OS. A later move to Postgres is optional and is not required to run this on the PC. The run folders stay on disk either way, because trades and equity curves are files you can open.
- **Folders:** `schwab_skill/strategies/<strategy>/<YYYY-MM-DD>_<run-id>/` holds `config.json`, `metrics.json`, `trades.csv`, `equity.csv`, `provenance.json` (code version and date range), and a short `summary.md`.
- **The bar:** `schwab_skill/os_bar.json`. A run is kept when it clears the safety and trust floors and its **expectancy** is within 10% of the best run so far for that strategy. Trust means at least `min_trades` (default 30) and `min_years` (default 3). Ranking uses average R. A separate ready-for-small-live flag is stricter and is what Discord uses for a live recommendation. Making money in both up years and down years is a bonus, not a requirement. A drawdown worse than 30% is never kept. A wide-gap fill is shrunk so account risk stays at or under 2%. Misses move to `strategies/_purge` and can be restored for 14 days.
- **Dashboard:** open the Backtest tab after the usual dashboard start. The OS home sits at the top of that tab: Trading first, plus Job hunt and Errands placeholders. The library filters by strategy and date and draws the equity curve. `https://127.0.0.1:8182/os` still works and opens that same Backtest section.

The live scanner, Discord slash commands, and the Today scan table are unchanged. The OS never places orders and never promotes a plugin.

### One-time setup on DESKTOP-B7O4H9H

1. Open PowerShell.
2. Go to the skill folder. If the repo is on the external drive:

```
cd D:\TradingBot\schwab_skill
```

If you later move the live tree to the internal disk, use that path instead. Do not point the running bot at a sleeping USB disk if you can avoid it.

3. Optional: keep run folders on D: even if the code lives elsewhere:

```
$env:OS_STRATEGIES_DIR = "D:\TradingBot\schwab_skill\strategies"
```

4. Start the dashboard the usual way:

```
python scripts/start_local_dashboard.py
```

5. In the browser open `https://127.0.0.1:8182/?screen=backtest&section=os`, or click **Backtest**, then **OS**.

If that section is missing or blank:

- Use **https**, not http. `http://127.0.0.1:8182/` fails because this dashboard is HTTPS-only.
- Accept the certificate warning once. The localhost certificate is self-signed.
- Restart the dashboard after pulling this branch: `python scripts/start_local_dashboard.py`. An old process started from `main` does not have the OS panels.
- Confirm the terminal printed `OS home : https://127.0.0.1:8182/?screen=backtest&section=os`.
- The main dashboard header also has an **OS** button. `/os` redirects to the Backtest tab.

### Bring old files into the catalog

Dry run first. This only prints what it would copy:

```
python scripts/migrate_backtest_runs.py
```

If your old CSVs live outside the repo, add that folder (repeat `--scan-root` if needed):

```
python scripts/migrate_backtest_runs.py --scan-root D:\TradingBot
```

When the list looks right:

```
python scripts/migrate_backtest_runs.py --apply --scan-root D:\TradingBot
```

### Keep only runs that clear the bar

Dry run:

```
python scripts/purge_trading_os_runs.py
```

Move misses into `strategies/_purge` (you can still restore them for 14 days):

```
python scripts/purge_trading_os_runs.py --apply
```

Restore one run:

```
python scripts/purge_trading_os_runs.py --restore RUN_ID --apply
```

After 14 days, permanently delete expired purge folders:

```
python scripts/purge_trading_os_runs.py --expire --apply
```

### Leave the research loop running

The loop first tests new ideas: different entries, exits, universes, and filters. It fine-tunes an idea only after that idea beats the legacy breakout-plus-retest winner. A trustworthy pass is marked ready for small live size. You place the order. There is no paper-trading stage. The loop does not trade.

Smoke test with fake prices (safe, no Schwab):

```
python scripts/run_trading_os_loop.py --smoke --once
```

Real run, using cached prices or Yahoo if a cache file is missing:

```
python scripts/run_trading_os_loop.py
```

Stop it from another PowerShell window:

```
python scripts/run_trading_os_loop.py --stop
```

If the PC reboots, start the same command again. Finished jobs are not re-run. A job that was mid-flight is put back on the queue.

Discord only pings for a pass, a crash, a decision, or the periodic progress card. The webhook stays in `.env` as `DISCORD_WEBHOOK_URL`. Do not paste that URL into chat or git.

### What you still need to confirm

Clearing the bar keeps a research run. It does not make the strategy live. Change `keep_within_best_pct` in `os_bar.json` if you want a band other than 10%.

## Agent Execution Loop

Use this repeatable loop for safe autonomous changes:

1. **Inspect**: Identify the minimal set of files/symbols needed.
2. **Implement**: Make targeted, reversible changes.
3. **Verify**: Run lint, tests, and type checks.
4. **Summarize**: Report changed files, command outcomes, risks, and next actions.

See `AGENTS.md` for repository-specific agent rules.
