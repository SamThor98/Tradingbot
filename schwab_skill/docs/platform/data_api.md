# Platform data API

Stable JSON shapes for research data streams. Ticker hub and dashboard panels should consume these envelopes rather than raw vendor files.

All routes return `ApiResponse` `{ ok, data, error }`. Successful `data` always includes `status` (`ok` or `no_data_yet`). Missing cache fails closed. Numbers are never invented.

Dashboard GET routes read the local cache only. They do not call EDGAR, FINRA, or FRED.

## SEC streams (WAVE 6 secdata)

Successful SEC `data` also includes:

| Field | Meaning |
| --- | --- |
| `status` | `ok` or `no_data_yet` |
| `source` | Stream identifier |
| `as_of` / `accepted_at` | Point-in-time stamp from SEC acceptance datetime when available |
| `clock` | `acceptance_datetime` |
| `message` | `No data yet` when the cache cannot support a measurement |
| `query_as_of` | Optional caller cutoff |

Missing cache, unknown CIK, or offline mode fail closed with `status: "no_data_yet"`. Invalid tickers return `ok: false`. Invalid `as_of` values return `ok: false`.

Cache directory: `SECDATA_CACHE_DIR` (default `%USERPROFILE%/.tradingbot/secdata`, outside the repo). User-Agent: `Sam Thoresen samthoresen1@gmail.com`. Rate limit: `SECDATA_EDGAR_RPS` (default 6, max 10).

Refresh: `python scripts/refresh_secdata.py --tickers AAPL,MSFT --resume`

### `GET /api/data/profile/{symbol}`

SIC sector/industry from `data.sec.gov/submissions`.

```json
{
  "status": "ok",
  "symbol": "ACME",
  "cik": "0000000001",
  "name": "ACME CORP",
  "sic": "3674",
  "sic_description": "Semiconductors & Related Devices",
  "sic_division": "Manufacturing",
  "tickers": ["ACME"],
  "exchanges": ["Nasdaq"],
  "source": "sec_edgar_submissions",
  "accepted_at": "2026-03-20T16:05:00Z"
}
```

### `GET /api/data/insiders/{symbol}`

Form 4 non-derivative transactions. Codes include `P` buy, `S` sell, `A` award, `M` exercise.

```json
{
  "status": "ok",
  "symbol": "ACME",
  "transactions": [
    {
      "owner_name": "Jane Buyer",
      "role": "director",
      "code": "P",
      "shares": 1000,
      "price": 10.5,
      "value_usd": 10500,
      "filing_date": "2026-03-10",
      "accepted_at": "2026-03-10T16:01:00Z",
      "transaction_date": "2026-03-08"
    }
  ],
  "cluster_buy": {
    "detected": true,
    "window_days": 30,
    "latest": {"insider_count": 2, "owners": ["Jane Buyer", "John Officer"]}
  },
  "source": "sec_edgar_form4"
}
```

Cluster buy: 2 or more distinct insiders with open-market `P` buys within 30 days.

### `GET /api/data/insiders/cluster-buys`

Universe list of cached cluster buys:

```json
{
  "status": "ok",
  "items": [
    {
      "symbol": "ACME",
      "insider_count": 2,
      "window_start": "2026-03-08",
      "window_end": "2026-04-07",
      "owners": ["Jane Buyer", "John Officer"],
      "accepted_at": "2026-03-20T16:05:00Z"
    }
  ]
}
```

### `GET /api/data/institutions/{symbol}`

Quarter-over-quarter 13F-HR holder and share changes from the free SEC Form 13F data sets.

CUSIP mapping limits:

- `company_tickers.json` maps ticker to CIK and issuer title; it does not publish CUSIP.
- CUSIP is taken from cached issuer filings when a cover-page CUSIP is present.
- Otherwise issuer-name matching is used and can collide across share classes and ADRs.
- Option rows are excluded.
- Quarterly 13F data sets publish filing date, not acceptance datetime; PIT uses filing date.

```json
{
  "status": "ok",
  "symbol": "ACME",
  "cusip": "000000001",
  "mapping": {"method": "issuer_name", "cusip": "000000001"},
  "period": "2025-12-31",
  "prior_period": "2025-09-30",
  "holder_count": 2,
  "holder_count_change": 0,
  "shares": 19000,
  "shares_change": 1000,
  "changes": {
    "new_count": 1,
    "exited_count": 1,
    "increased_count": 1,
    "decreased_count": 0
  },
  "source": "sec_edgar_13f_data_sets"
}
```

### `GET /api/data/fundamentals/{symbol}`

Quarterly XBRL from companyfacts: revenue, gross profit, operating income, net income, shares outstanding, YoY/QoQ growth, margins, dilution, inflection score.

Inflection flags:

- revenue growth accelerating
- margins turning up
- losses narrowing
- dilution 10% or less

```json
{
  "status": "ok",
  "symbol": "ACME",
  "latest": {
    "period_end": "2026-03-31",
    "revenue": 160,
    "gross_profit": 72,
    "operating_income": 22,
    "net_income": 3,
    "shares_outstanding": 10200000,
    "revenue_yoy": 0.6,
    "gross_margin": 0.45
  },
  "inflection": {
    "score": 4,
    "max_score": 4,
    "revenue_growth_accelerating": true,
    "margins_turning_up": true,
    "losses_narrowing": true,
    "dilution_ok": true
  },
  "source": "sec_edgar_companyfacts"
}
```

Optional query on every symbol route: `?as_of=YYYY-MM-DD` or an aware datetime. Facts and filings accepted after that clock are excluded. Unreadable `as_of` values are rejected. SIC profile is the current submissions snapshot; `as_of` is recorded on that payload.

## Market-data streams (WAVE 6 mktdata)

Every payload carries `status`, `as_of`, `source`, and `retrieved_at`. Missing cache returns `status: "no_data_yet"` and `message: "no data yet"`.

Cache directory: `TRADINGBOT_PLATFORM_DATA_DIR` (default `~/.tradingbot/platform_data`). `PLATFORM_DATA_ALLOW_FETCH` gates the refresh script, not dashboard reads.

Refresh: `python scripts/refresh_platform_mktdata.py --as-of YYYY-MM-DD --tickers AAPL,MSFT`

### Short interest

Source: FINRA twice-monthly equity short interest files  
`https://cdn.finra.org/equity/otcmarket/biweekly/shrtYYYYMMDD.csv`

| Route | Purpose |
| --- | --- |
| `GET /api/data/short-interest/{symbol}?as_of=` | Latest settlement on or before `as_of` |
| `GET /api/data/short-interest-movers?as_of=&limit=` | Biggest share declines and increases vs the prior period |

Symbol payload (`data`):

- `symbol`, `settlement_date`, `prior_settlement_date`
- `row.short_interest`, `row.previous_short_interest`, `row.average_daily_volume`
- `row.days_to_cover` and `row.days_to_cover_source` (`finra_file`, `finra_adv`, or `local_bar_cache`)
- `row.change_shares`, `row.change_percent`

Movers payload: `increases[]`, `declines[]`, `universe_size`, `settlement_date`.

Point-in-time rule: a settlement date after `as_of` is withheld.

### Earnings calendar

Source: SEC EDGAR submissions, 8-K Item 2.02. User-Agent `Sam Thoresen samthoresen1@gmail.com`, 6 requests/second.

| Route | Purpose |
| --- | --- |
| `GET /api/data/earnings/{symbol}?as_of=` | Confirmed Item 2.02 history plus the next date |
| `GET /api/data/earnings-upcoming?as_of=` | Upcoming list for cached / covered names |

- `history[]`: `{date, status: "confirmed", accession, accepted_at}`
- `next_earnings_date`, `next_earnings_status` (`confirmed` or `estimated`)
- `next_earnings_label`: the date, or `"YYYY-MM-DD est."` until a later Item 2.02 confirms it
- Covered CIO names also merge confirmed dates from the existing research-desk calendar

The next date is last year's Item 2.02 day plus 364 days, rolled off weekends. It stays labeled `est.` until confirmed.

### Macro supplement

Extends the existing macro view. Does not replace `/api/research-desk/macro-canonical` (BEA GDP, PCE, G.17, ECI, JOLTS) or the pinned FRED receipts DGS10, DGS2, DCOILWTICO, DTWEXBGS.

`GET /api/data/macro?as_of=`

Series (public FRED CSV, no key required):

| Id | Slot |
| --- | --- |
| `T10Y2Y` | yield curve (10y-2y) |
| `BAMLH0A0HYM2` | high-yield credit spread |
| `INDPRO` | industrial production (ISM PMI/`NAPM` is discontinued on FRED) |
| `ICSA` | initial claims |
| `DTWEXBGS` | dollar index |

Each series row: `id`, `label`, `level`, `observation_date`, `status`, `source_url`. Observations after `as_of` are withheld. Vintage is `latest_vintage_non_pit`.

### Sector / industry relative strength

`GET /api/data/sector-strength?as_of=`

Computed from the local daily bar cache. Groups are 2-digit SIC. SIC comes from Filing Intelligence when present, otherwise the local fallback map. This is separate from the SPDR ETF heatmap at `/api/sectors`.

Each group:

- `sic2`, `label`, `members`, `member_count`
- `return_1m` / `return_3m` / `return_6m` (21 / 63 / 126 sessions)
- `rs_1m` / `rs_3m` / `rs_6m` versus SPY
- `rank_1m` / `rank_3m` / `rank_6m`

Fails closed when SPY bars or group history are missing.

## Tenant mode

SaaS tenant routes return `status: "unavailable"`, `reason: "tenant_local_reads_forbidden"` and do not read the operator cache.
