---
source: Brain/Architecture/System Overview.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [architecture, overview]
---

# System Overview

> End-to-end pipeline from market data to trade execution, with two deployment modes.

## Pipeline Flow

```
Market Data → Signal Scanner → Advisory Model → Guardrails → Execution → Discord Alerts
     ↑              ↑                                              ↓
  Schwab API    Stage A + B                                   Trade Outcomes
  yfinance      (parallel)                                         ↓
  Polygon                                                    Self-Study
                                                             Hypothesis Ledger
```

Trades are human-approved: scan output becomes pending trades, and only an approval sends an order through guardrails to execution.

```mermaid
flowchart LR
    Auth[Schwab Auth] --> MD[Market Data]
    MD --> Scanner[Signal Scanner Stage A + B]
    Scanner --> Ranking[Signal Ranking]
    Ranking --> PT[Pending Trades]
    PT -->|human approve| Guardrails
    Guardrails --> Exec[Execution Engine]
    Exec --> Schwab[Schwab API]
    Exec --> Discord[Discord Alerts]
    Scanner --> Discord
```

Stage B enrichment includes the [[advisory-model]] overlay and [[quality-gates]] (see [[signal-scanner]]).

## Core Components

| Component | Responsibility |
|-----------|---------------|
| [[schwab-auth]] | Dual OAuth2 sessions (market + account) |
| [[signal-scanner]] | Two-stage scan pipeline (Stage A fast filter + Stage B enrichment) |
| [[execution-engine]] | Order placement with guardrail wrapper and plugin hooks |
| [[guardrails]] | Risk limits, circuit breaker, sector caps, position sizing |
| [[advisory-model]] | Calibrated P(up in 10 days) probability scoring |
| [[webapp-dashboard]] | FastAPI local dashboard (scan, approve, portfolio) |
| [[saas-api]] | Multi-tenant production API (Supabase, Stripe, Celery) |
| [[discord-integration]] | Webhooks, slash commands, notification types |

## Deployment Modes

- **Local**: single-user, SQLite, `schedule`-based bot loop, API key auth
- **SaaS**: multi-tenant, Postgres, Celery workers, Redis, Supabase JWT, Stripe billing

```mermaid
flowchart TB
    subgraph local [Local Mode]
        MainPy[main.py scheduler] --> Scanner2[Signal Scanner]
        Dashboard[FastAPI Dashboard] --> SQLite[(SQLite)]
    end
    subgraph saas [SaaS Mode]
        SaaSAPI[main_saas.py] --> Postgres[(Postgres)]
        SaaSAPI --> Redis[(Redis)]
        Workers[Celery Workers] --> Redis
        Workers --> Postgres
        SaaSAPI --> Supabase[Supabase Auth]
        SaaSAPI --> Stripe[Stripe Billing]
    end
    local -.->|same core logic| saas
```

## Key Files

All under `schwab_skill/`:

| File | Role |
|------|------|
| `schwab_auth.py` | [[schwab-auth]] — dual OAuth sessions |
| `market_data.py` | OHLCV history and real-time quotes |
| `stage_analysis.py` | [[stage-2-analysis]] and [[vcp-detection]] |
| `signal_scanner.py` | [[signal-scanner]] — two-stage pipeline |
| `execution.py` | [[execution-engine]] with the `GuardrailWrapper` ([[guardrails]]) |
| `advisory_model.py` | [[advisory-model]] — P(up) scoring |
| `full_report.py` | Multi-section ticker research report |
| `notifier.py` | [[discord-integration]] — webhook alerts |
| `main.py` | Scheduler: Morning Brief, scans, hold reminders, self-study, weekly digest |
| `TradingSkill.py` | OpenClaw `@tool` interface |
| `webapp/main.py` | [[webapp-dashboard]] |
| `webapp/main_saas.py` | [[saas-api]] |
| `config.py` | All tunables (see [[feature-flags]] and [[scanner-tunables]]) |

## Learning Loop

- [[self-study]] analyzes trade outcomes for calibration
- [[hypothesis-ledger]] tracks decision quality separately from P&L
- [[feature-store]] persists per-scan features → [[evolve-logic]] proposes env tweaks → challenger A/B testing

## Related Pages

- [[project-overview]] — high-level project summary
- [[multi-sleeve-trading-system-constitution]] — target multi-sleeve portfolio architecture
- [[database-schema]] — all tables and relationships
- [[deployment]] — how to deploy

---

*Last compiled: 2026-12-21*
