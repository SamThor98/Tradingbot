# Omega II 04 — Configuration sovereignty

Date: 2026-12-28. Status: **release blocked** on two unresolved authority discrepancies. No plugin mode, `.env` value, ledger, or order path was changed.

## Verdict

**Critical operational warning.** Two enforced scan filters are running without a signed live approval, while live orders remain possible (`EXECUTION_SHADOW_MODE=false`, no kill switch, no user halt).

1. `QUALITY_GATES_MODE=soft` is enforced from `.env`. The latest signed entry for that key is `QUALITY_GATES_MODE=shadow` (promotion ledger seq 13, 2026-07-13). The code default and `env.example` are both `shadow`. This is a genuine execution-mode mismatch against the recorded approval.
2. `PTS_52W_CAP_MODE=live` is enforced. `SIGNAL_QUALITY_ROLLOUT.md` Stage 2b-ii documents it and `signal_edge_ledger.json` relies on the capped book, but `scripts/promotion_ledger.jsonl` has no entry for it.

The rest of the broader LIVE roster is an **incorrect interpretation** of the label `plugin_live=regime_v2_only`. That label records the one plugin promoted in the 2026-10-06 step (seq 20, "One plugin this step"). Five other LIVE modes were signed earlier and are part of the documented operating stack. `signal_edge_ledger.json` itself cites the "July buffer-plus-exit p76 row" as the live stack measurement and says `RANK_FILTER_V2_MODE` stays unchanged. `README.md` Recommended Rollout Sequence lists the same stack.

| Class | Finding |
|---|---|
| Genuine execution-mode mismatch | `QUALITY_GATES_MODE=soft` versus signed `shadow` (seq 13) |
| Unresolved authority | `PTS_52W_CAP_MODE=live` has no promotion-ledger entry |
| Incorrect interpretation | `EXIT_MANAGER`, `EXEC_QUALITY`, `EVENT_RISK`, `ENTRY_TIMING_SHADOW`, `RANK_FILTER_V2` are prior signed promotions |
| Non-trading | `MARKET_MOVERS_MODE`, `OPTIONS_INTEL_MODE`, `INSTRUMENTS_MODE` default live as data providers |
| Configuration drift | The 20:48 UTC validator inherited a leftover shell override `ENTRY_TIMING_SHADOW_MODE=off` |
| Stale presentation | Scoreboard prefers last-scan diagnostics; saved `aggressive` profile is not applied |

No runtime code reads `signal_edge_ledger.json`. `plugin_live` is a declaration only. `scripts/validate_plugin_modes.py` checks parsing and defaults for eight keys and does not compare the live roster with either ledger.

## Enforced roster

| Key | Runtime | Source | Approval | Authority |
|---|---|---|---|---|
| `REGIME_V2_MODE` | live | `.env` | seq 20; ledger-declared | order gating |
| `EXIT_MANAGER_MODE` | live | `.env` (default live) | seq 6, seq 11 | exit management |
| `EXEC_QUALITY_MODE` | live | default | seq 1 | order gating |
| `EVENT_RISK_MODE` | live | default | seq 2 | order gating |
| `ENTRY_TIMING_SHADOW_MODE` | live | `.env` (default live) | seq 9 | scan selection |
| `RANK_FILTER_V2_MODE` | live | `.env` (default live) | seq 15, p76 seq 16 | scan selection |
| `PTS_52W_CAP_MODE` | live | `.env` (default live) | none signed | scan selection |
| `QUALITY_GATES_MODE` | soft | `.env` (default shadow) | seq 13 says shadow | scan selection |

`CORRELATION_GUARD_MODE=off` and `SCAN_LIVE_SORT_KEY=signal_score` match the ledger. Older signed rows that no longer match runtime are superseded or demoted: `RANK_SCORE_V2_MODE=live` (seq 8, now shadow), `CORRELATION_GUARD_MODE=live` (seq 17, now off), `STRATEGY_PEAD_PRIMARY_MODE=live` (seq 19, now shadow).

The last stored scan (2026-12-28T19:59:36Z, weekly, `data_quality=ok`) recorded `entry_timing_blocked=231`, `pts_52w_cap_blocked=2`, `rank_filter_v2_dropped=4`, `quality_gates_filtered=0`, and `quality_gates_would_filter=6`. Soft quality gating is wired to drop names; none qualified on that scan. `QUALITY_SOFT_MIN_REASONS` resolves to 1.

Every mode value in `.env` is unchanged across all seven `.env.bak*` snapshots since 2026-11-02. The 2026-12-28 22:02 UTC `.env` mtime comes from `start_local_dashboard.py` rewriting the callback URLs.

## The 20:48 UTC Stage 2b lead

`validation_artifacts/omega2/stage2b_evidence/validate_all_20261228T204824Z_local.json` shows `validate_entry_timing_experiment_env` reporting `profile=off, mode=off` and `compare_live_entry_shadow_to_offline` reporting `Profile: breakout_buffer_only_0.010 mode=live` with `source=live_enforcement`.

- The compare step reads the stored 19:59 UTC scan. The validator step reads its own process environment.
- Because the default is `live`, `off` requires an explicit value. The Omega session set `$env:ENTRY_TIMING_SHADOW_MODE='off'` in its persistent PowerShell session to debug clock tests and never cleared it.
- Validation runs through 19:37 UTC reported `live`. The runs at 20:11, 20:18, 20:40, and 20:48 UTC all reported `off`.
- Dashboard restarts and the 12-ticker `validate_backtest.py` run in that same session were launched as background commands, and the 20:48 background `validate_all` still inherited `off`. Those launches likely carried the override too. No dashboard scan was stored after 19:59 UTC, so there is no scan evidence either way.
- The current dashboard (pid 18992) and bot loop (pid 5636) both resolve `ENTRY_TIMING_SHADOW_MODE=live` and match `.env` on every inspected mode.

## Backtest overlays versus clock tests

`webapp/backtest_spec.run_strategy_backtest` calls `run_backtest` without `intelligence_overlay`, so `BacktestIntelligenceConfig.from_env` applies `meta_policy=shadow`, `event_risk=live`, `exit_manager=live`, `exec_quality=live`. The latest stored successful dashboard run (2026-10-10) records exactly that. `tests/test_next_open_clock.py` passes `all_off()` and also forces `ENTRY_TIMING_SHADOW_MODE=off`, quality gates off, and forensic off. Clock tests therefore verify chronology on a stripped configuration and do not cover the dashboard backtest configuration.

**Isolation risk (high).** Local backtests run in a thread of the dashboard process (`_kick_next_local_backtest_locked`) and apply `StrategyOverrides` to process-global `os.environ` through `env_overrides.temporary_env`. Scans do the same. `POST /api/trades/{id}/approve` calls `place_order` in that process with no interlock. A backtest override such as `exit_manager_mode=off` or `event_risk_mode=off` would be visible to a concurrent live approval, and overlapping scan and backtest overrides can restore stale values. The weekend campaign and auto studies queue these runs through the same API. Of 1,518 stored runs, 1,513 carry some override and 67 override a mode (`quality_gates_mode` 48, `scan_vcp_gate_mode` 19). None was running at inspection time. The inspector treats this as a release blocker only while a run is active.

## Configuration sources

| Source | Location | Effect |
|---|---|---|
| Process environment | `os.environ` | Highest precedence for `config.py` getters |
| `.env` | `schwab_skill/.env` | Used when the process value is unset or empty |
| Defaults | `config.py` getters | Used when unset or unparseable |
| Legacy aliases | `SELF_STUDY_ENABLED`, `QUALITY_GATES_ENABLED`, `PAPER_TRADING_ENABLED`, `VOLATILITY_SIZING_ENABLED` | Fallback mappings |
| Bootstrap copies | `config.bootstrap_dotenv_into_environ`, `notifier`, `auth`, `schwab_auth`, `discord_confirm` | Pin `.env` into the process at startup |
| File-only readers | `execution._load_guardrail_config`, `execution.get_position_size_usd` | Ignore process env |
| Process-only readers | `SCAN_PRIMARY_PROVIDER_MODE`, `approve_trade` kill-switch check | Ignore `.env` unless bootstrapped |
| Templates | `env.example`, `.env.example`, `core/env_local.py` presets | Written to `.env` by apply scripts or `start_local_dashboard.py` flags |
| Workbench writes | `core/plugin_mode_workbench.set_plugin_mode` | Writes `.env`, reloads dashboard process, audits to `validation_artifacts/plugin_mode_audit/mode_writes.jsonl` |
| Operator profile | `webapp/preset_catalog.py`, `route_helpers.apply_profile_to_runtime` | Writes process env on save only |
| Database | `app_state.ui_settings`, `users.trading_halted`, `users.live_execution_enabled` | `automation_opt_in` relaxes `confirm_live`; user flags gate SaaS |
| Halt file | `.user_trading_halt.json` | Pauses new buys; fails closed |
| SaaS | `webapp/tenant_runtime.py`, `render.yaml`, `docker-compose.saas.yml` | Ephemeral tenant `.env`; plugin modes come from worker env or defaults |
| Plugin registration | `core/plugin_mode_workbench.plugin_catalog` (22), `strategy_plugins.py`, `core/horizon_strategies.py` | Roster and per-signal plugin modes |
| Strategy manifest | `core/scan_catalog.STRATEGIES` (20) | `trend_breakout` live, `breakout_confirm` live overlay, others shadow or research |
| Runtime overlays | `env_overrides.temporary_env`, `backtest._override_env`, `backtest_intelligence`, onboarding paper order | Process-global for the call |
| Research profiles | `research/env_overrides/*.json`, `webapp/tasks._phase2_stage1_overrides` | Research runs |
| Background workers | `main.py` schedule, `core/ops_automation.py`, weekend campaign, Celery `webapp/tasks.py`, `run_trading_os_loop.py` | Inherit process env |
| Adaptive writers | `evolve_logic.py --apply`, `challenger_mode.py` | Threshold keys only; scheduled evolve runs with `apply=False` |
| Policy files | `backtest_guardrail_policy.json`, `os_bar.json`, `core/paper_book_rules_v1.json`, `.tab_agent_policy.json`, `artifacts/hardware_profile.json` | Subsystem parameters; no plugin modes |
| Test fixtures | `tests/conftest.py`, `monkeypatch.setenv`, `BacktestIntelligenceConfig.all_off` | Test-scoped |
| Ledgers | `signal_edge_ledger.json`, `scripts/promotion_ledger.jsonl` | Declaration and approval record |

## Resolution graph

```text
env templates / workbench write / evolve --apply ---> .env
SaaS tenant materializer ---------------------------> tenant .env
.env --bootstrap------------------------------------> os.environ
dashboard profile save -----------------------------> os.environ
StrategyOverrides / scan catalog / research JSON ---> temporary_env ---> os.environ
shell or test override -----------------------------> os.environ

os.environ (non-empty) > .env > legacy alias > config.py default
        |
        v
consumer policy (coerce, refuse, dependency gate) ---> effective mode
        |
        +--> signal_scanner / stage_analysis / execution
        +--> BacktestIntelligenceConfig.from_env (unless caller pins an overlay)

signal_edge_ledger.json  (no runtime edge)
promotion_ledger.jsonl -> workbench LIVE write gate only
```

## Per-mode resolution

Precedence for every row is runtime overlay, process env, `.env`, legacy alias, then `config.py` default. "Research only" means the mode has no live authorization or its consumer refuses or ignores live.

| Key | Effective | Ledger | Registered | Source | Scope | Last modification | Authority now | Research only | Consumers |
|---|---|---|---|---|---|---|---|---|---|
| `REGIME_V2_MODE` | live | live | regime_v2=live | dotenv | scan+execution | .env since <= 2026-11-02; audit 2026-10-06 | order_gating | no | `signal_scanner.py`, `execution.py` |
| `CORRELATION_GUARD_MODE` | off | off | correlation_guard=off | config_default | scan | config.py default; promo seq 17 2026-07-28 | none | yes | `signal_scanner.py` |
| `EXIT_MANAGER_MODE` | live | not_declared_live | exit_manager=live | dotenv | execution | .env since <= 2026-11-02 | exit_management | no | `execution.py`, `backtest.py`, `backtest_intelligence.py` |
| `EXEC_QUALITY_MODE` | live | not_declared_live | exec_quality=live | config_default | execution | config.py default; promo seq 1 2026-04-18 | order_gating | no | `execution.py`, `backtest_intelligence.py` |
| `EVENT_RISK_MODE` | live | not_declared_live | event_risk=live | config_default | scan+execution | config.py default; promo seq 2 2026-04-18 | order_gating | no | `signal_scanner.py`, `execution.py`, `backtest_intelligence.py` |
| `ENTRY_TIMING_SHADOW_MODE` | live | not_declared_live | entry_timing=live | dotenv | scan | .env since <= 2026-11-02 | scan_selection | no | `signal_scanner.py`, `stage_analysis.py`, `core/entry_timing_live_compare.py` |
| `RANK_FILTER_V2_MODE` | live | not_declared_live | rank_filter_v2=live | dotenv | scan | .env since <= 2026-11-02 | scan_selection | no | `signal_scanner.py`, `backtest.py` |
| `PTS_52W_CAP_MODE` | live | not_declared_live | pts_52w_cap=live | dotenv | scan | .env since <= 2026-11-02 | scan_selection | yes | `signal_scanner.py`, `stage_analysis.py` |
| `QUALITY_GATES_MODE` | soft | not_declared_live | quality_gates=soft | dotenv | scan | .env since <= 2026-11-02 | scan_selection | yes | `signal_scanner.py`, `backtest.py` |
| `FORENSIC_FILTER_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | observe_only | yes | `signal_scanner.py`, `backtest.py`, `sharadar_research.py` |
| `SCAN_VCP_GATE_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | score_penalty | yes | `signal_scanner.py`, `backtest.py` |
| `SCAN_SECTOR_GATE_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | score_penalty | yes | `signal_scanner.py`, `backtest.py` |
| `EARLY_STOP_GATE_MODE` | shadow | not_declared_live | early_stop_gate=shadow | config_default | scan | config.py default | observe_only | yes | `signal_scanner.py`, `stage_analysis.py` |
| `CONFLUENCE_GATE_MODE` | shadow | not_declared_live | confluence_gate=shadow | config_default | scan | config.py default | observe_only | yes | `signal_scanner.py`, `backtest.py` |
| `WEEKLY_SWING_ENTRY_BUFFER_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | observe_only | yes | `signal_scanner.py`, `stage_analysis.py` |
| `SELF_STUDY_MODE` | shadow | not_declared_live | unregistered | dotenv | scan | .env since <= 2026-11-02 | observe_only | yes | `self_study.py` |
| `META_POLICY_MODE` | shadow | not_declared_live | meta_policy=shadow | config_default | scan | config.py default | observe_only | yes | `agent_intelligence.py`, `signal_scanner.py`, `backtest_intelligence.py` |
| `UNCERTAINTY_MODE` | shadow | not_declared_live | uncertainty=shadow | config_default | scan | config.py default | observe_only | yes | `agent_intelligence.py`, `signal_scanner.py`, `backtest_intelligence.py` |
| `PROB_RANK_MODE` | off | not_declared_live | prob_rank=off | config_default | scan | config.py default | none | yes | `signal_scanner.py`, `backtest.py`, `research/runtime.py` |
| `PRED_MARKET_MODE` | off | not_declared_live | unregistered | config_default | scan | config.py default | none | yes | `prediction_market.py`, `signal_scanner.py`, `backtest.py` |
| `RANK_SCORE_V2_MODE` | shadow | not_declared_live | rank_score_v2=shadow | config_default | scan | config.py default; promo seq 8 2026-06-25 | observe_only | yes | `signal_scanner.py` |
| `SIGNAL_EDGE_SHADOW_MODE` | shadow | not_declared_live | signal_edge=shadow | config_default | scan | config.py default | observe_only | yes | `signal_scanner.py` |
| `HISTORICAL_RANK_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | observe_only | yes | `signal_scanner.py` |
| `ANALOG_OVERLAY_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | observe_only | yes | `signal_scanner.py` |
| `CONFIDENCE_RANK_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | observe_only | yes | `signal_scanner.py`, `core/scoring_confidence.py` |
| `EXTENSION_SORT_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | observe_only | yes | `core/extension_sort.py` |
| `PEAD_EXTENSION_DROP_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | observe_only | yes | `core/pead_extension_drop.py` |
| `NEUTRAL_RANK_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | observe_only | yes | `signal_scanner.py`, `backtest.py`, `core/neutral_rank.py` |
| `STRATEGY_PULLBACK_MODE` | shadow | not_declared_live | strategy_pullback=shadow | config_default | scan | config.py default | observe_only | yes | `signal_scanner.py`, `strategy_plugins.py` |
| `STRATEGY_PEAD_PRIMARY_MODE` | shadow | not_declared_live | strategy_pead_primary=shadow | dotenv | scan | .env since <= 2026-11-02; audit 2026-07-28 | observe_only | yes | `signal_scanner.py` |
| `STRATEGY_REGIME_ROUTER_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | observe_only | yes | `strategy_plugins.py` |
| `STRATEGY_ENSEMBLE_MODE` | shadow | not_declared_live | strategy_ensemble=shadow | config_default | scan | config.py default | observe_only | yes | `strategy_plugins.py` |
| `MANAGEMENT_INTEGRITY_MODE` | off | not_declared_live | management_integrity=off | config_default | scan | config.py default | none | yes | `signal_scanner.py` |
| `MIROFISH_WEIGHTING_MODE` | off | not_declared_live | unregistered | config_default | scan | config.py default | none | yes | `agent_intelligence.py`, `engine_analysis.py`, `signal_scanner.py` |
| `MIROFISH_ABSTAIN_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | observe_only | yes | `core/research_wave.py` |
| `DEBATE_GRADE_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | observe_only | yes | `core/debate_grade.py` |
| `DEBATE_COMMITTEE_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | observe_only | yes | `core/debate_committee.py` |
| `FRED_REGIME_MODE` | off | not_declared_live | unregistered | config_default | research | config.py default | none | yes | `research/fred_regime.py` |
| `LIQUID_OVERLAY_MODE` | shadow | not_declared_live | unregistered | dotenv | scan | .env since <= 2026-11-02 | observe_only | yes | `core/liquid_positioning/settings.py`, `backtest.py`, `main.py`, `webapp/routes/liquid.py` |
| `OPTIONS_SCORING_MODE` | shadow | not_declared_live | unregistered | config_default | scan | config.py default | observe_only | yes | `signal_scanner.py`, `core/options_scoring.py` |
| `ALLOCATOR_MODE` | shadow | not_declared_live | allocator=shadow | dotenv | execution | .env since <= 2026-11-02 | observe_only | yes | `execution.py`, `core/portfolio_allocator.py` |
| `EXEC_POLICY_MODE` | shadow | not_declared_live | unregistered | config_default | execution | config.py default | observe_only | yes | `execution.py`, `core/execution_policies.py` |
| `PRE_TRADE_GATES_MODE` | shadow | not_declared_live | pre_trade_gates=shadow | config_default | execution | config.py default | observe_only | yes | `core/pretrade_gates.py` |
| `MARKET_MOVERS_MODE` | live | not_declared_live | unregistered | config_default | dashboard | config.py default | data_provider | no | `market_data.py`, `webapp/main.py` |
| `OPTIONS_INTEL_MODE` | live | not_declared_live | unregistered | config_default | dashboard | config.py default | data_provider | no | `market_data.py`, `core/options_scoring.py`, `webapp/main.py` |
| `INSTRUMENTS_MODE` | live | not_declared_live | unregistered | config_default | dashboard | config.py default | data_provider | no | `market_data.py` |
| `MINUTE_HISTORY_MODE` | off | not_declared_live | unregistered | config_default | none | config.py default | none | yes | none |
| `EVENT_PROB_MODE` | off | not_declared_live | unregistered | config_default | dashboard | config.py default | none | no | `core/event_probability/settings.py` |
| `COCKPIT_PROVIDERS_MODE` | off | not_declared_live | unregistered | config_default | dashboard | config.py default | none | no | `core/providers/__init__.py` |
| `OPERATOR_DESK_MODE` | shadow | not_declared_live | unregistered | dotenv | scheduler | .env since <= 2026-11-02 | observe_only | no | `main.py`, `operator_desk.py` |
| `GROK_AGENT_MODE` | shadow | not_declared_live | unregistered | dotenv | research | .env since <= 2026-11-02 | observe_only | no | `core/grok_agent.py`, `core/hybrid_orchestrator.py`, `webapp/strategy_chat.py` |

## Other conflicts and drift

- Saved dashboard profile `aggressive` (2026-05-01) would set `EVENT_RISK_MODE=shadow`, `EXEC_QUALITY_MODE=shadow`, `EVENT_ACTION=downsize`. It is displayed but not applied after restart. Re-saving it applies those values to the dashboard process without a ledger check. On SaaS the same helper mutates the shared API process.
- `GET /api/cockpit/shadow-scoreboard` shows the last-scan mode ahead of the current getter value.
- `.env` edits made outside the workbench do not reach an already-running dashboard or bot loop, because both copied `.env` into `os.environ`.
- `webapp/tasks._phase2_stage1_overrides()["control_legacy_aug"]` omits the five stack-off keys present in `research/env_overrides/control_legacy_aug.json`.
- `core/env_local.py` readiness helpers use stale fallbacks (`EXIT_MANAGER_MODE` off, entry timing shadow, buffer 0.002) and do not strip quotes.
- `env.example` puts inline comments on `STRATEGY_PEAD_PRIMARY_MODE` and two PEAD limits. `config._parse_env_file` keeps the comment, so a copied template silently falls back to defaults.
- `README.md` lists `EXIT_MANAGER_MODE` default `off`; the code default is `live`.
- `HISTORICAL_RANK_MODE` is documented as not approved for live, but `signal_scanner` applies live sorting when an artifact exists.
- `POSITION_SIZE_MODE` and `MINUTE_HISTORY_MODE` have no runtime consumer.
- `DATA_QUALITY_EXEC_POLICY` resolves to its default `off`.
- SaaS deploy manifests set no plugin modes, so a SaaS worker runs the live defaults and leaves `REGIME_V2_MODE=off` unless the platform injects it. `render.yaml` uses a solo Celery worker; a threaded pool would share overlay state across tenants.

## Inspector

`core/effective_config.py` resolves all 51 mode keys without mutating state and reports ledger-declared mode, runtime-effective mode, registered plugin mode, research-only eligibility, execution authority, source, precedence, scope, last modification, consumers, and conflicts. Output is allowlisted by key and by permitted value shape. Unknown keys are counted and never echoed.

```powershell
python scripts/inspect_effective_config.py --dashboard --processes --out validation_artifacts/omega2/effective_config.json
python scripts/inspect_effective_config.py --overlay research/env_overrides/control_legacy_aug.json
python scripts/inspect_effective_config.py --strict
```

`--dashboard` sends an authenticated GET to `https://127.0.0.1:8182/api/cockpit/shadow-scoreboard` using the local operator key and never creates or prints one. `--processes` reads only allowlisted keys from the running dashboard and bot loop.

### Proposed API wiring

Add this to `webapp/main.py` beside `/api/config`. It is not wired.

```python
@app.get("/api/config/effective", response_model=ApiResponse)
def effective_config(_auth: dict[str, str] = Depends(require_api_key_if_set)) -> ApiResponse:
    try:
        from core.effective_config import inspect_effective_config

        return _ok(inspect_effective_config(SKILL_DIR))
    except Exception as e:
        return _err("effective_config", e)
```

Running inside the dashboard process reports that process's live environment, including any active overlay. `LocalOperatorAuthMiddleware` already protects `/api/*`. Do not add the path to `PUBLIC_EXACT_PATHS`.

## Evidence

- `python scripts/inspect_effective_config.py --dashboard --processes --out validation_artifacts/omega2/effective_config.json`
- `python scripts/promotion_ledger.py verify` — 20 entries, chain intact
- `python -m ruff check core/effective_config.py scripts/inspect_effective_config.py tests/test_omega2_effective_config.py` — passed
- `python -m mypy` on the same files — no issues
- `python -m pytest -q tests/test_omega2_effective_config.py` — 17 passed
- `validation_artifacts/omega2/stage2b_evidence/validate_all_20261228T204824Z_local.json`
- `validation_artifacts/plugin_mode_audit/mode_writes.jsonl`

## Limitations

- `validate_all.py` was not run because it rewrites shared artifacts and sends a heartbeat.
- Consumer lists and authority classes are curated from the current source. Defaults are checked against `config.py` on every inspection.
- Last-modification times for `.env` keys are bounded by available backups.
- SaaS production environment variables were not queried.
- The snapshot reflects the moment it was taken.

## Required next action

1. Operator decides `QUALITY_GATES_MODE`: sign a `QUALITY_GATES_MODE=soft` approval or return it to `shadow`.
2. Operator records a signed `PTS_52W_CAP_MODE=live` approval or revisits that mode.
3. Clarify the scope of `plugin_live` in a future signed ledger revision so the prior stack is listed explicitly.
4. Isolate dashboard backtests and scan overrides from the order-approval process.
5. Rerun the 12-ticker diagnostic backtest and the validators from a clean shell, then rerun `python scripts/inspect_effective_config.py --dashboard --processes --strict`.
