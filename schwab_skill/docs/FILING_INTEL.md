# Filing Intelligence

Read-only research on free SEC EDGAR filings and local daily bars. It does not place orders, change scanner ranking, or enable Discord by default.

## Modules

Package: `core/filing_intel/`

- `edgar_client.py` — shared EDGAR client, ≤8 req/s, retry on 429/5xx
- `universe.py` / `ingest.py` — universe and incremental filing store
- `sections.py` / `diff.py` / `eightk.py` / `form4.py` / `dilution.py` / `changes.py` — change detection
- `fundamentals.py` / `chart_floor.py` / `earnings.py` / `floor_screen.py` — floor screen
- `filing_intel_overrides.json` — per-ticker floor method; `"cyclical": true` scores the FCF rule on 5-year (or 3-year) average annual FCF
- `llm.py` / `qa.py` — optional model calls and local retrieval
- `brief.py` / `jobs.py` — quiet brief and shared job entry

Dashboard: research screen, Quick check, `#filingIntelSection`. Deep links: `?screen=research&section=filings`.

## Config

Jobs stay off until enabled. Discord stays off until `FILING_INTEL_DISCORD_ENABLED=true`.

- `FILING_INTEL_ENABLED=false`
- `FILING_INTEL_DISCORD_ENABLED=false`
- `FILING_INTEL_ALLOW_PRICE_FETCH=false`
- `FILING_INTEL_NIGHTLY_TIME_CT=18:15`
- `FILING_INTEL_BRIEF_TIME_CT=07:45`
- `SEC_USER_AGENT` / `EDGAR_USER_AGENT` required before any live EDGAR request
- `FILING_INTEL_LLM_PRICE_IN_PER_M` / `FILING_INTEL_LLM_PRICE_OUT_PER_M` optional; unset keys use conservative defaults for the configured model so the $1.00 nightly and per-query caps still apply

Do not change `LLM_MODEL_NAME` or `LLM_BASE_URL` for this feature. Filing Intelligence uses `core.llm_endpoint.resolve_llm_endpoint`.

## Schedule

On weekdays, when `FILING_INTEL_ENABLED=true`:

- **18:15 CT** — incremental EDGAR ingest (new filings since the last accession per CIK) → sections/diffs/8-K/Form 4/dilution → fundamentals → floor screen
- **07:45–08:30 CT** — build the brief; send Discord only when `FILING_INTEL_DISCORD_ENABLED=true` and something is new

Jobs claim a once-per-day slot, skip 15:00–16:45 CT, and write `fi_runs`. If the process starts after 08:30 CT, that morning's brief is skipped and the slot is marked missed. There is no catch-up post.

The brief watermark lives in `fi_brief_log`. Before the first live brief, record a baseline:

```bash
python3 scripts/filing_intel.py brief --set-baseline
```

That row counts as posted for watermark purposes and sends nothing. Later briefs include only filing events after the watermark, and floor-screen entrants or verdict changes versus the screen snapshot stored on that baseline or last posted brief. If nothing is new, nothing is posted.

## Price fallbacks

The floor screen reads local bars only unless `FILING_INTEL_ALLOW_PRICE_FETCH=true`:

1. Fixture `bars.csv` (tests / seed-demo)
2. Backtest price cache (`BACKTEST_PRICE_CACHE_DIR`)
3. Dashboard / OS bar cache (`validation_artifacts/price_cache`, `research/cache`, `.price_cache`, `price_cache`)
4. Local EODHD compact files (`data/eodhd/compact`, including `eod/` and `eod_extra/`)
5. Local EODHD US-all compact files (`data/eodhd/us_all/compact`)
6. Optional network history only when price fetch is allowed

`no_bars` is reported for a ticker only when every local source is empty.

## CLI

```bash
python3 scripts/filing_intel.py seed-demo
python3 scripts/filing_intel.py backfill --tickers NTCT,KLIC,PLAB,STAA,PEGA,USLM,COLM,UFPI,BOOT,ITRI --days 400 --no-llm
python3 scripts/filing_intel.py backfill --tickers PLAB --dry-run
python3 scripts/filing_intel.py run-nightly
python3 scripts/filing_intel.py run-nightly --full
python3 scripts/filing_intel.py retry-summaries --dry-run
python3 scripts/filing_intel.py retry-summaries
python3 scripts/filing_intel.py doctor
python3 scripts/filing_intel.py doctor --db /path/to/filing_intel.db
python3 scripts/filing_intel.py run --job screen --as-of 2026-12-28
python3 scripts/filing_intel.py brief --set-baseline
python3 scripts/filing_intel.py brief --dry-run
python3 scripts/filing_intel.py brief --send
```

`backfill` writes by default. Live jobs skip with `edgar_user_agent_missing` when the SEC user agent is empty. Operator POST `/api/filing-intel/run` uses the same pipeline. The CLI loads the app-directory `.env` before importing configuration-dependent runtime modules, regardless of the working directory. Existing process environment variables retain precedence.

`doctor` is read-only, reports whether the configured model is available, its configuration source (not credential values), feature flags, database revision, summary counts, the current budget, and the last runs. It makes no paid model call. The optional `--db` selects another existing database. `retry-summaries --dry-run` reports eligible fallback work without modifying events or invoking a model.

Nightly change processing is incremental: filings with `processed_at` and the current processing version are skipped. Event extraction looks back 3 years; 10-Q/10-K diffs run on the latest comparable pair unless `--full` is set.

### Recovering existing deterministic fallback summaries

The nightly job summarizes new changes first, then drains eligible older fallback section diffs while the shared $1.00 / 400-call Chicago-day cap still has room. Recovery order is ready-bench tickers, then watchlist tickers, then everyone else, newest filing date first inside each band. Change prompts excerpt long MDA/legal/liquidity diffs so the model can finish compact JSON inside the completion limit. The parser accepts fenced, prose-wrapped, trailing-comma, and truncated JSON, and one retry asks again for valid JSON or a non-empty changes list. The targeted CLI retry also uses stored `fi_section_diffs` and the existing accession/section hash cache; it does not re-ingest or reprocess all filings. Successful summarization replaces the old fallback without duplicating genuine AI changes, retaining the original event identity and historical time. An unavailable model, malformed response, service failure, or exhausted budget leaves the deterministic excerpt intact. Each retry pass examines at most 100 candidates, with at most three actual attempts per stored diff. Nightly recovery may start up to three further 100-candidate passes while the shared cap still has room. Empty or conflicting diffs are treated as permanent and are not retried. Unavailable or capped work is deferred without consuming attempts. The job reports remaining fallback rows and retry outcomes, rather than silently treating a green run as full AI coverage. Already-successful summaries are not retried. `retry-summaries --dry-run` stays read-only and makes no model call.

After this release is deployed by the operator, run `doctor` and `retry-summaries --dry-run` first; only then run the targeted retry if approved. Do not reset an existing brief watermark or send a Discord test brief. The existing brief baseline (2026-12-29 10:39 AM CT in the operator installation) is retained; use `brief --dry-run` to check that upgraded old events do not appear as new. The scheduled brief remains confined to 07:45-08:30 CT, with no catch-up.

`/api/filing-intel/status` adds `summary_recovery` (fallback versus AI section-diff counts and latest retry outcomes) and `llm_budget` (shared usage); the `counts` object exposes `fallback_events` and `ai_summary_events`. Nightly logs and stored run details include the fallback count, retry attempts/upgrades, and model calls across new and retried changes.

## Cost

Fixture runs make no live model calls. Nightly caps are at most $1.00 and 400 calls; lower configured caps are honored. New filing summaries and manual/nightly retries share a persistent budget for each America/Chicago calendar day, so restarting the CLI or scheduler does not refresh it. Reservations are made before each actual provider attempt (including JSON retries); ambiguous failures retain their reserved cost. Reservations are stored in the existing database, without a schema migration. Ask-your-filings falls back to `passages_only` only when the LLM is unreachable or a cap is hit.

## Reviewer captures

Seed with `python3 scripts/filing_intel.py seed-demo`, then open `https://127.0.0.1:8182/?screen=research&section=filings`. Captures still pending: floor-screen table, filing-changes feed, PLAB timeline with the buyback 8-K, Full Notes “What changed in filings”, and Ask filings for “what did PLAB say about buybacks?”.
