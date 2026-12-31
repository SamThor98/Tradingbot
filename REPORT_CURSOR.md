# Wave 5b catcal report

Read-only Forward Catalyst Calendar for Ready Bench, scanner, and capital-flow names. Display and research only. Spend is $0. Branch `tb/w5b-catcal`. Not pushed or merged.

Pillar 4 follow-up (Dec 31): Pillar 4 is **Business about to inflect**. The calendar never hardcodes that label in the UI. It reads the shared config chain and stamps Tier 1/2 events for inflection eligibility.

## Files changed

- `schwab_skill/core/catalyst_calendar.py` — universe discovery, SEC/FDA/IR parsers, Tier 1/2 filter, provenance, cache, config-driven Pillar 4 label lookup, event stamps, inflection scoring helper
- `schwab_skill/config.py` — getters for `READY_BENCH_CONFIG_PATH`, `CAPITAL_FLOW_SCANNER_OUTPUT`, `CATALYST_CALENDAR_TICKERS`, `CATALYST_CALENDAR_CACHE_PATH`, `FOUR_PILLARS_CONFIG_PATH`
- `schwab_skill/webapp/routes/catalyst_calendar.py` — authenticated `GET /api/catalyst-calendar` including `pillar_4_label` and `pillar_labels`
- `schwab_skill/webapp/main.py` — router registration
- `schwab_skill/webapp/static/modules/catalystCalendar.js` — XSS-safe config-driven Pillar 4 badge
- `schwab_skill/webapp/static/panels/catalystCalendar.js`
- `schwab_skill/webapp/static/catalystCalendar.css`
- `schwab_skill/webapp/static/index.html`, `app.js`, `modules/router.js`, `modules/researchTabs.js`
- `schwab_skill/tests/test_catalyst_calendar.py`
- `schwab_skill/tests/js/catalystCalendar.test.mjs`
- `schwab_skill/tests/test_static_router.py`
- `schwab_skill/tests/js/driverStudiesNavigation.test.mjs` — tab-order contract after inserting Catalysts
- `.gitignore`, `schwab_skill/.gitignore` — ignore `schwab_skill/state/` cache

Reused, not duplicated: `core/catalyst_tiers.py` (`classify_catalyst_tier`, `load_catalyst_tiers_config`), `core/filing_intel/edgar_client.py` (`RateLimiter`, `ALLOWED_HOSTS`, `DEFAULT_TIMEOUT`, `EdgarError`), filing-intel close blackout helper.

## Commits on `tb/w5b-catcal`

- `51439bf` feat(catalyst): add read-only forward catalyst calendar core
- `49fd154` feat(api): expose authenticated read-only catalyst calendar route
- `448e1ef` feat(ui): add Research Catalysts tab for upcoming Tier 1-2 dates
- `840198b` test(catalyst): cover hermetic calendar parsers, API auth, and renderer
- `4e50400` docs: record Wave 5b catalyst calendar verification
- `ef45c74` feat(catalyst): load Pillar 4 label from shared config and stamp inflection events
- `1bccd33` feat(ui): show the config-driven Pillar 4 label on the catalyst calendar
- `f448395` test(catalyst): cover Pillar 4 label lookup, inflection scoring, and renderer
- `02443fb` docs: record Wave 5b catcal Pillar 4 label verification

## Tests run

Python: `D:\TradingBot\schwab_skill\.venv\Scripts\python.exe -m pytest -q tests/test_catalyst_calendar.py tests/test_catalyst_tiers.py tests/test_static_router.py`

- **52 passed**, 2 warnings, 0 failed

Breakdown:

- `tests/test_catalyst_calendar.py`: **25 passed**

JS: `node --test tests/js/catalystCalendar.test.mjs`

- **5 passed**, 0 failed

Lint: `python -m ruff check` on touched Python files — **All checks passed**

Types: `python -m mypy core/catalyst_calendar.py webapp/routes/catalyst_calendar.py tests/test_catalyst_calendar.py tests/test_static_router.py config.py` — **Success: no issues found**

## Behavior notes

- SEC requests send `User-Agent: Sam Thoresen samthoresen1@gmail.com` and honor the shared EDGAR `RateLimiter`.
- Every candidate is classified through `catalyst_tiers`. Only Tier 1 and Tier 2 are kept. Tier 3/4 and unclassified rows increment `dropped_low_tier_count`.
- Optional Ready Bench / flowscan / filing-intel files fall back cleanly. Default bench is `NTCT, KLIC, PLAB, STAA, PEGA, USLM`.
- Cache default: `schwab_skill/state/catalyst_calendar_cache.json` (gitignored, never committed).
- `refresh=true` during 3:00–4:45 PM CT returns the cached snapshot with a blackout note.
- Unit tests inject fetchers and block default network fetchers.
- Pillar 4 label lookup order: `FOUR_PILLARS_CONFIG_PATH` → `schwab_skill/config/four_pillars.json` → `schwab_skill/config/catalyst_tiers.json`. Supported keys include `pillars.pillar_4.label`, `pillar_4.label`, `pillar_labels.pillar_4`, and list entries with `id=='pillar_4'` or `number==4`. If no file defines a label, the fallback is `Business about to inflect`.
- Each kept Tier 1/2 event is stamped `pillar4_inflection_eligible: true`. `allows_shrinking_revenue_exception` is true only for Tier 1.
- Inflection scoring helper: accelerating revenue, expanding gross or operating margin, narrowing operating/net losses, and a pending Tier 1–2 catalyst. Heavy dilution still fails. Shrinking revenue fails unless a Tier 1 catalyst is pending.
- `GET /api/catalyst-calendar` returns `pillar_4_label` and `pillar_labels`. The Catalysts renderer shows that label as an escaped badge.

## Caveats

- Dashboard UI was not exercised on `https://127.0.0.1:8182/` because this slice forbids uvicorn/scheduler restarts, and the process currently bound to 8182 is not this worktree.
- Live FDA HTML and company IR pages are best-effort public parsers. Network errors degrade that source and leave the rest of the snapshot intact.
- Upcoming dates depend on announced dates in 8-K text, the FDA calendar, or IR feeds. A filing with no future date is omitted.
- `schwab_skill/config/four_pillars.json` is not in this worktree yet. Until the wave-5 shared config lands, lookup uses `catalyst_tiers.json` if it defines a Pillar 4 label, otherwise the fallback.
- `schwab_skill/phase1_progress_signal_gate.json` is not present in this worktree. `signal_edge_ledger.json` currently records `plugin_live: regime_v2_only`. This slice does not change scanner, backtest, scoring rank, exits, or quality gates.
- No orders, broker calls, secrets, `LLM_MODEL_NAME`, `LLM_BASE_URL`, or `SCAN_ALLOW_BEAR_REGIME` changes.
