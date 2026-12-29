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
python3 scripts/filing_intel.py run --job screen --as-of 2026-12-28
python3 scripts/filing_intel.py brief --set-baseline
python3 scripts/filing_intel.py brief --dry-run
python3 scripts/filing_intel.py brief --send
```

`backfill` writes by default. Live jobs skip with `edgar_user_agent_missing` when the SEC user agent is empty. Operator POST `/api/filing-intel/run` uses the same pipeline.

Nightly change processing is incremental: filings with `processed_at` and the current processing version are skipped. Event extraction looks back 3 years; 10-Q/10-K diffs run on the latest comparable pair unless `--full` is set. After pulling this change, run `python3 scripts/filing_intel.py brief --set-baseline` if needed, then one `run-nightly` so missing section-diff events are created. Backfilled events dated before the brief watermark stay out of the next brief.

## Cost

Fixture runs make no live model calls. Nightly caps default to $1.00 and 400 calls. Ask-your-filings falls back to `passages_only` only when the LLM is unreachable or a cap is hit.

## Reviewer captures

Seed with `python3 scripts/filing_intel.py seed-demo`, then open `https://127.0.0.1:8182/?screen=research&section=filings`. Captures still pending: floor-screen table, filing-changes feed, PLAB timeline with the buyback 8-K, Full Notes “What changed in filings”, and Ask filings for “what did PLAB say about buybacks?”.
