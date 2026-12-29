# Filing Intelligence

Read-only research on free SEC EDGAR filings and cached daily bars. It does not place orders, change scanner ranking, or enable Discord by default.

## Modules

Package: `core/filing_intel/`

- `edgar_client.py` — shared EDGAR client, ≤8 req/s, retry on 429/5xx
- `universe.py` / `ingest.py` — universe and incremental filing store
- `sections.py` / `diff.py` / `eightk.py` / `form4.py` / `dilution.py` — change detection
- `fundamentals.py` / `chart_floor.py` / `earnings.py` / `floor_screen.py` — floor screen
- `llm.py` / `qa.py` — optional model calls and local retrieval
- `brief.py` / `jobs.py` — quiet brief and shared job entry

Dashboard: research screen, Quick check, `#filingIntelSection`. Deep links: `?screen=research&section=filings`.

## Config

All flags default off except the LLM helper, which still needs a key and token prices:

- `FILING_INTEL_ENABLED=false`
- `FILING_INTEL_DISCORD_ENABLED=false`
- `FILING_INTEL_ALLOW_PRICE_FETCH=false`
- `SEC_USER_AGENT` / `EDGAR_USER_AGENT` required before any live EDGAR request

## Backfill

```bash
python3 scripts/filing_intel.py seed-demo
python3 scripts/filing_intel.py backfill --tickers NTCT,KLIC,PLAB,STAA,PEGA,USLM,COLM,UFPI,BOOT,ITRI --days 400 --no-llm
python3 scripts/filing_intel.py run --job screen --as-of 2026-12-28
python3 scripts/filing_intel.py brief --dry-run
```

Live jobs skip with `edgar_user_agent_missing` when the SEC user agent is empty. Weekday blackout is 15:00–16:45 CT.

## Cost

Fixture runs make no live model calls. Without `FILING_INTEL_LLM_PRICE_IN_PER_M` and `FILING_INTEL_LLM_PRICE_OUT_PER_M`, summaries stay deterministic. Nightly caps default to $1.00 and 400 calls.

## Reviewer captures

Seed with `python3 scripts/filing_intel.py seed-demo`, then open `https://127.0.0.1:8182/?screen=research&section=filings`. Captures still pending: floor-screen table, filing-changes feed, PLAB timeline with the buyback 8-K, Full Notes “What changed in filings”, and Ask filings for “what did PLAB say about buybacks?”.
