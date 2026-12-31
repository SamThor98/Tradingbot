# WAVE 6 — Signal Lab

Research-only event-study engine and Lab screen. Users pick a registered signal (or AND two or more) and get forward returns from the local bar cache. Nothing here places orders or labels a result as edge.

## What was built

- Pluggable signal registry that emits point-in-time `(symbol, event_date)` pairs.
- Price/volume signals from local bars: 1.5x volume breakout, 20-day accumulation 1.35, 5% gap on 2x volume, 252-session closing high, IWM vs 200-day regime.
- Feature-flagged adapters, empty until a local source exists: insider cluster buys, short-interest declines, tier 1/2 catalysts, XBRL revenue acceleration, Filing Intel event types.
- Event study: next-open entry after the event close; raw and excess vs SPY, IWM, and RSP at 5/20/60 sessions; hit rate, median, mean, bootstrap 95% CI, sample size, year-by-year. Total return is used only when `adj_close` is in the cache; otherwise the payload is labeled price-only.
- Honesty rules in code and UI: default dev window 2012-2019, 2020+ labeled holdout, session test count with Bonferroni/BH note, n < 30 warning, survivorship flag when the cache has no delisted marker, verdict is `candidate` only when the 20-session excess-vs-SPY CI excludes 0 in both dev and holdout. The word edge is not used as a verdict.
- Combination builder: AND of two or more signals.
- `GET /api/signal-lab/signals` and `POST /api/signal-lab/run` with timeout, result cache, and process-pool universe scans.
- Dashboard section `#signalLabSection` under Lab / Backtest. Deep links: `?section=signal-lab`.

## Files

- `schwab_skill/core/signal_lab.py`
- `schwab_skill/webapp/routes/signal_lab.py`
- `schwab_skill/webapp/main.py`
- `schwab_skill/config.py`
- `schwab_skill/env.example`
- `schwab_skill/webapp/static/index.html`
- `schwab_skill/webapp/static/app.js`
- `schwab_skill/webapp/static/modules/router.js`
- `schwab_skill/webapp/static/modules/signalLab.js`
- `schwab_skill/webapp/static/modules/commandPalette.js`
- `schwab_skill/webapp/static/panels/signalLab.js`
- `schwab_skill/webapp/static/signalLab.css`
- `schwab_skill/tests/test_signal_lab.py`
- `schwab_skill/tests/js/signalLab.test.mjs`
- `schwab_skill/tests/test_static_router.py`
- `wiki/frontend-route-contract.md`

## Tests

From `schwab_skill/`:

- `python -m ruff check core/signal_lab.py webapp/routes/signal_lab.py tests/test_signal_lab.py config.py webapp/main.py` — pass
- `python -m pytest -q --override-ini addopts= -p no:cacheprovider tests/test_signal_lab.py tests/test_static_router.py` — 18 passed
- `node --test tests/js/signalLab.test.mjs tests/js/router.test.mjs` — 9 passed

Worktree dashboard was started on `https://127.0.0.1:61258` (`--no-pull --no-replace --no-sync-env`). HTML included `#signalLabSection`. Static JS/CSS returned 200. Unauthenticated `/api/signal-lab/signals` and `/run` returned 401. Live ports 8000/8182/8183/8765 were not used.

Synthetic fixtures in unit tests are not real performance.

## Open issues

- Adapter streams stay `no data yet` until the matching `SIGNAL_LAB_*_ENABLED` flag is on and a local source file or Filing Intel rows exist. Parallel WAVE 6 slices may land those sources later.
- This worktree may not have a populated `BACKTEST_PRICE_CACHE_DIR`. Missing cache fails closed with `no data yet`.
- Local bar caches typically lack delisted names, so the survivorship flag stays on unless a `_delisted.txt` marker is present.
- SaaS/`main_saas.py` was not wired; this slice is the local operator Lab screen.
- Browser click-through of the Lab form was not available in this session; HTML, static assets, auth fail-closed, pytest, and JS unit tests were the verification path.
- `phase1_progress_signal_gate.json` is not in `schwab_skill/` on this checkout. Ledger `plugin_live` remains `regime_v2_only`. This slice does not change scanner, backtest, scoring, or promotion gates.
