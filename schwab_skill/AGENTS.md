# AGENTS.md

This file defines how autonomous coding agents should operate in this repository.

## Cursor rules and prompts

Strategic and tactical guidance is split on purpose:

| Artifact | Role |
|----------|------|
| `.cursor/rules/tradingbot-orchestrator.mdc` | **Strategy** — north star, P0–P3 priorities, safety gates, session-start ritual (always applied) |
| `.cursor/rules/project-conventions.mdc` | **Architecture & style** — scanner pipeline, config, plugins, testing |
| `.cursor/rules/webapp-frontend.mdc` | **Dashboard JS/CSS** — state, `api` object, module layout |
| `.cursor/rules/signal-edge-priority.mdc` | **P0 signal edge** — backtest/scanner/scoring; auto-applies on those file globs |
| `.cursor/rules/validation-release.mdc` | **Release gate** — validate_all, promotion ledger, ship/no-ship; auto-applies on `scripts/` |
| `agent_mode_prompt.md` | **Operator capabilities** — module map and “when user says X, do Y” for live research/trading |

See `wiki/governance-source-of-truth.md` for precedence when docs conflict.

## Repository Scope

- Application/runtime code lives under `schwab_skill/`.
- Repository governance artifacts may also live in parent paths:
  - `.cursor/rules/`
  - `.cursor/skills/`
  - `wiki/`
  - `CLAUDE.md`
- When a task explicitly targets governance, documentation, or skill/rule policy,
  edits to those parent-level paths are allowed.
- Never commit secrets, token files, certs, or local runtime caches.

## Safe Working Rules

- Prefer small, reversible changes grouped by intent.
- Preserve existing behavior unless the task explicitly asks for behavior changes.
- If unexpected unrelated changes appear, stop and ask for direction.
- Never use destructive git commands without explicit approval.

## Standard Delivery Loop

1. **Inspect**: Read relevant files, identify constraints, and confirm assumptions.
2. **Implement**: Make the minimum coherent code/doc/config change.
3. **Verify**: Run `lint`, `test`, and `typecheck` commands when available.
4. **Summarize**: Report changed files, verification results, risks, and next steps.

## Quality Commands

**Fast loop (typical pre-push / IDE):**

- Lint: `python -m ruff check .`
- Format: `python -m ruff format .`
- Test: `python -m pytest -q`
- Typecheck: `python -m mypy` (see `pyproject.toml`)
- Type ratchet: `python scripts/validate_typecheck_ratchet.py`
- Shortcut from repo root: `make check` or `just check` (ruff + pytest + ratchet)
- Docs/rules governance: `python scripts/validate_docs_governance.py`
- Fixture chain smoke: `python scripts/validate_hypothesis_chain.py`

**Full validation (release / server profile):**

- `python scripts/validate_all.py --profile ci` (runs plugin validators, optional backtest, observability gates, etc.; see script `--help`).

If a tool is not installed, install from `requirements-dev.txt` before rerunning checks.

Frozen Schwab-shaped samples and scanner diagnostics live under `tests/fixtures/` for regression checks; extend `scripts/validate_hypothesis_chain.py` when adding new shapes the pipeline must accept.

## Cursor Cloud specific instructions

All work runs from `schwab_skill/` (in Cursor Cloud that is often `/workspace/schwab_skill`). Use `python3` — there is typically no `python` symlink.

### Local operator dashboard (mandatory)

The dashboard operators actually use is **HTTPS port 8182**, not 8000.

| Item | Value |
|------|--------|
| **Start** | `python3 scripts/start_local_dashboard.py` |
| **Load new code** | `python3 scripts/start_local_dashboard.py --dashboard-reload` replaces only the web process and refuses while a scan or backtest is active |
| **URL** | `https://127.0.0.1:8182/` |
| **Do not use** | `uvicorn webapp.main:app --port 8000` for UI work or screenshots |

Schwab OAuth callbacks are registered to `https://127.0.0.1:8182/`. Verifying Scan studio or any dashboard change on port 8000 is wrong.

### Services

| Service | How to run | Notes |
|---------|-----------|-------|
| **Local dashboard** | `python3 scripts/start_local_dashboard.py` | HTTPS `https://127.0.0.1:8182/` — this is the operator UI |
| **SaaS API** | `python3 -m uvicorn webapp.main_saas:app --host 0.0.0.0 --port 8000` | Multi-tenant mode; Postgres + Redis + Celery (see `docker-compose.saas.yml`). Port 8000 here is SaaS/debug only. |

### Quality checks

See **Quality Commands** above. Ruff may report a pre-existing import-sort warning in `webapp/main_saas.py` (`--fix`). Mypy reports ~90 pre-existing type errors (e.g. `None`-safety in `forensic_accounting.py` and `signal_scanner.py`); known and not treated as blocking for routine work.

### SQLite + Alembic circular-dependency gotcha

When `webapp.main` is first imported, it runs `Base.metadata.create_all()` then `alembic upgrade head`. On a **fresh** SQLite file, batch migrations can hit a `CircularDependencyError`. **Before first dev server or full pytest run:**

```bash
cd /workspace/schwab_skill   # or your local path to schwab_skill
rm -f webapp/webapp.db
python3 -c "from webapp.db import Base, engine; Base.metadata.create_all(bind=engine)"
python3 -m alembic stamp head
```

This builds schema from the ORM and stamps Alembic to `head` so the problematic migration is skipped. After this, `python3 -m pytest -q` is the usual full suite; `python3 -m pytest -q --ignore=tests/test_smoke.py` skips smoke tests if you want to avoid DB setup.

### External credentials

Schwab, Discord, Stripe, and similar keys are **not** required for lint, tests, or dashboard UI exploration; broker integrations show as disconnected without them.
