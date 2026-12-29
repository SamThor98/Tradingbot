---
source: n/a (repository governance policy)
created: 2026-04-30
updated: 2026-12-21
tags: [governance, docs, rules, skills, obsidian]
---

# Governance Source Of Truth

> Precedence and ownership model for rules, wiki pages, and skill contracts.

## Precedence

1. **Executable contracts and validation scripts** (`schwab_skill/scripts/*.py`): enforceable truth.
2. **Repository rules** (`.cursor/rules/*.mdc`): coding/runtime standards for agents.
   - **Strategic orchestrator**: `.cursor/rules/tradingbot-orchestrator.mdc` — north star, priority stack (P0–P3), promotion gates, session workflow (`alwaysApply: true`).
   - **Conventions**: `.cursor/rules/project-conventions.mdc` — architecture, config, plugins, code style.
   - **Scoped rules**: e.g. `webapp-frontend.mdc`, `signal-edge-priority.mdc`, `validation-release.mdc` — activate by file glob when editing those areas.
3. **Canonical skills** (`.cursor/skills/ACTIVE_SKILLS.md` + referenced active skills).
4. **Operational runbooks/wiki** (`wiki/*.md`): context, rationale, and procedures.
5. **Tactical prompts** (`schwab_skill/agent_mode_prompt.md`, feature specs under `schwab_skill/docs/`): module capabilities; reference, do not override validators.
6. **Vendor/reference skills** (`.cursor/skills/awesome-claude-skills/**`): non-canonical.

## Canonical Skill Model

- Canonical Schwab architecture contract: `.cursor/skills/schwab-api/SKILL.md`.
- OpenClaw execution specialization: `schwab_skill/SKILL.md`.
- Skill frontmatter `name:` values must remain unique across active skills.

## Obsidian Vault and `Brain/`

- The Obsidian vault lives outside the repo at `%USERPROFILE%\Documents\TradingBot Vault`. It holds only `.obsidian/` config plus directory junctions: `wiki` → `D:\TradingBot\wiki`, `Brain` → `D:\TradingBot\Brain`, `schwab_skill-docs` → `D:\TradingBot\schwab_skill\docs`. Edits in Obsidian write to the repo files.
- Why not the repo root: `schwab_skill/` holds ~90k data files (`mirofish_sims/`, `validation_artifacts/`, `research_store/`) that Obsidian scans even when excluded, and `D:` does not support junctions, so the vault and its links must sit on `C:`.
- Search and graph exclude wiki backup copies (`index_backup_*`, `*.backup-*`, `*_backup_*`).
- `wiki/` is the only home for system knowledge. Agents compile and lint it; edit system facts here, not in `Brain/`.
- `Brain/` is personal working space only: `Home.md`, `Journal/` (daily notes), `Decisions/`, `Inbox/` (default new-note folder), and `Templates/`. Settled conclusions get folded into the matching wiki page.
- 2026-12-21: the 38 duplicate `Brain/` notes (Architecture, Config, API, Runbooks, Strategies) and their MOCs were retired after their still-true content was merged into the wiki pages that cite them in `source:`. Recover originals from git history if needed.
- `schwab_skill/core/catalyst_scorecard.py` still reads `Brain/catalyst-scorecard.json` and `Brain/catalyst-journal.json` as candidate paths; keep the `Brain/` folder.

## Drift Prevention

- Run `python scripts/validate_docs_governance.py` to check:
  - wiki frontmatter completeness
  - broken wikilinks
  - index-orphan pages
  - path consistency in project rules
  - active skill references
  - canonical/extension Schwab skill identity split
- `validate_docs_governance` is included in `scripts/validate_all.py`.

## Agent prompt map

| Prompt / rule | When to use |
|---------------|-------------|
| `tradingbot-orchestrator.mdc` | Every Agent session — prioritization and safety |
| `signal-edge-priority.mdc` | Editing scanner, backtest, scoring, or exit logic (P0) |
| `validation-release.mdc` | Validators, promotion scripts, pre-PR / pre-promotion gate |
| `agent_mode_prompt.md` | Live research, DCF/comps, SEC review, manual scan/order workflows |
| `openclaw_operator_prompt.txt` | OpenClaw tool-only operator (analyze / account / execute) |
| `session-handoff` | One unreviewed note after a `schwab_skill` change |
| `signal-edge-review` | Read-only pass on scanner, backtest, scoring, or exit diffs |
| `backtest-result-review` | Quote hypothesis-card results; do not sign a promotion |

## Related Pages

- [[validation]] — full validation pipeline
- [[project-overview]] — system context
- [[signal-scanner]] — two-stage pipeline context for P0 work
- [[quality-gates]] — shadow-first signal filtering rollout
- [[agent-session-handoff]] — how session notes stay unreviewed until wiki ingest
- [[hypothesis-cards]] — card schema the backtest-result-review skill reads

---

*Last compiled: 2026-10-05*
