# Project Apex — System audit (wave 1)

Date: 2026-12-28. Local dashboard: `https://127.0.0.1:8182/`. No orders were placed. Ledger quote from `signal_edge_ledger.json` (`updated` 2026-10-08): `plugin_live` is `regime_v2_only`. Phase-1 gate file still ranks only measured samples; empty books are not a profit factor.

This is a forensic baseline plus the first implementation wave. It is not a claim that Apex is complete.

## Architecture (as inspected)

- Local FastAPI dashboard (`webapp/main.py`) on HTTPS 8182, SQLite, optional API key.
- Five operator tabs: Today / Research / Intel / System / Backtest.
- Scanner: Stage A → shortlist → Stage B. Human approval required before `place_order`.
- Capital path: pending trade → typed ticker → guardrails → Schwab. Kill switch, shadow mode, and `typed_ticker` remain in force.
- Agents (tab agents, Grok, debate) do not place orders. Research output stays advisory.

## Baseline measurements

Environment: Windows local, dashboard already running, then restarted with `python scripts/start_local_dashboard.py --no-pull --no-sync-env`. Self-signed TLS. Sample counts are small (1–6). These are observations, not SLOs.

| Surface | Before (observed) | After restart (observed) |
|---|---|---|
| `GET /` | 20 ms, 213,433 bytes | served |
| `GET /api/health` | 1.8 ms | 1–2 ms in server logs |
| `GET /api/public-config` | 1.09 s isolated; 5.6 s during page boot | 1–8 ms in later logs |
| `GET /api/status` | 11.5 s under contention; 1.08 s isolated | ~10 ms warm; ~120–250 ms after restart |
| `GET /api/health/deep` | 4.4 s isolated; 20.6 s during a contended boot | ~0.6 s in later logs |
| `GET /api/job-heartbeat` | 20 s timeout under contention; 3.63 s isolated | 2.4–2.7 s after log-pass change |
| `GET /api/position-intel` | first compute 9.97 s, then cache ~2 ms | same pattern |
| Today HTML boot | chips stayed on “Checking …” for several seconds | still waits on `/api/health/deep` |
| Page background | `rgb(228, 239, 232)` sage wash | `rgb(245, 241, 232)` ivory |

Today loaded 156 resources. Slow boot companions included `/api/government-news` (25 s on one load) and `/api/settled-lessons` (19.9 s).

## Issue register (priority)

| ID | Issue | Location | Severity | Financial integrity | Status |
|---|---|---|---|---|---|
| A1 | Regime-blocked scan labeled “Scan · ok” / “no qualified names” | `todayBoot.js`, `landingTrust.js`, `scanTable.js` | Critical | Operator can read a blocked scan as a valid empty book | Fixed in wave 1 |
| A2 | Missing money/percent rendered as `$0.00` / `0.00%` | `modules/format.js` | High | Misleading P/L and returns | Fixed in wave 1 |
| A3 | Unloaded alert feed rendered as “None” | `app.js` research summary | High | Looks like a measured zero | Fixed in wave 1 |
| A4 | System said TRADE READY / Can trade while last scan was regime-blocked | `app.js` `collectSystemBlockers` | High | Entry gate not reflected in trade-ready verdict | Fixed in wave 1 |
| A5 | Kill-switch config read failure failed open | `execution.py` | High | Risk-increasing order could proceed if halt state unreadable | Fixed: fail closed for new risk |
| A6 | Sage wash (`#e4efe8`) overrode ivory/forest tokens | `readability.css` last layer | Medium | None directly; trust/readability | Wave 1 palette restored |
| A7 | Heartbeat re-read log tails once per job | `core/job_heartbeat.py` | Medium | Ops lag, not a price | Single corpus pass; still ~2.5 s |
| A8 | `/api/health/deep`, government news, settled lessons stall boot | routes + threadpool | High | Stale “checking” can hide blockers | Open |
| A9 | Survivorship fallback when `sp1500_membership.csv` is absent | `backtest.py` | Critical for edge claims | Inflated historical PF | Open; do not relax promotion floors |
| A10 | Paper-book ablation same-close fills / survivor universe | `docs/audit-2026-12-09.md` | Critical for those books | Not usable as edge | Open; locked rules unchanged |
| A11 | Local writes allowed when `WEB_API_KEY` is unset | `require_trade_api_key` | High if not loopback | Direct | Open; dashboard binds 127.0.0.1 |
| A12 | Portfolio GETs unauthenticated | `webapp/main.py` | Medium on loopback | Account data exposure | Open |
| A13 | Empty backtest PF `0.0` | `backtest.py` | High | Zero treated as measured PF | Open |
| A14 | Quality/VCP gates “unknown”; universe size unreported on last blocked scan | scan diagnostics UI | Medium | Incomplete provenance | Open |

## Capital safeguards observed

- Dashboard approve still requires `typed_ticker`.
- `LIVE_TRADING_KILL_SWITCH` still blocks.
- No live orders were sent in this session.
- Plugin LIVE remains `regime_v2_only` per the ledger. Further plugin LIVE stays unsigned.

## Score (wave 1, evidence-based)

Not 98. Wave 1 repaired several truthfulness bugs and the washed palette. Remaining quant, auth, boot-latency, and full UX reconstruction keep the composite well below the Apex target.

Rough current composite: **64 / 100**. Deductions: financial methodology issues still open (survivorship, paper-book fills, empty PF); boot still multi-second; Intel/Backtest still generic loading; docs governance already failing on unrelated wiki files; accessibility and full viewport matrix not completed.
