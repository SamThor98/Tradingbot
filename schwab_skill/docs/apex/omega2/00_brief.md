# Omega II shared brief

Date: 2026-12-28. Work from `d:\TradingBot\schwab_skill` (Windows PowerShell). Prior state: `docs/apex/WAVE_OMEGA_EVIDENCE.md`.

## Constraints

- Preserve `plugin_live = regime_v2_only`, existing strategy thresholds, promotion floors (PF mean >= 1.20, worst-era PF >= 1.00), locked paper-book rules, live-order typed-ticker confirmation, auth safeguards, and historical research artifacts.
- Do not change plugin modes or `.env`. Do not place live orders. Do not commit, stash, reset, or checkout git state.
- The working tree holds operator-owned uncommitted changes. Edit only the files your assignment owns. Never revert someone else's hunks.
- Do not edit operator-owned `webapp/static/panels/threeMindsPaper.js` or `webapp/static/panels/agentMonitor.js`.
- Never fabricate prices, filings, or results. Never print or store credentials.
- Do not restart the dashboard (`https://127.0.0.1:8182/`) or the `main.py` bot loop. The orchestrator restarts the dashboard later. Never use port 8000.
- Do not overwrite `.backtest_results.json`, `signal_edge_ledger.json`, or `phase1_progress_signal_gate.json`.
- Phase-1 `control_legacy` PF mean 1.089 / worst era 0.903 is the documented same-close measurement. The 12-ticker PF 1.195 run is diagnostic only.
- `validation_artifacts/` is ignored by the editor file tools; read and write it through the shell or Python.
- Style: `from __future__ import annotations`, `%s` logging, no bare except, `python -m ruff check` and `ruff format` on files you touch.
- Do not spawn further subagents and do not write session handoffs.
- Baseline snapshot of the pre-Omega-II source tree: `%TEMP%\omega2_baseline`.

## Reporting

Write your report to `docs/apex/omega2/<NN>_<name>.md` with status, supporting evidence (commands and artifact paths), limitations, and required next action. Put machine-readable outputs under `validation_artifacts/omega2/`.
