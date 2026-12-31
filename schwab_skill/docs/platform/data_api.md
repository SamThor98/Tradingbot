# Platform data API

Stable JSON shapes for research data streams. Ticker hub and dashboard panels should consume these envelopes rather than raw vendor files.

All routes return `ApiResponse` `{ ok, data, error }`. Successful `data` always includes:

| Field | Meaning |
| --- | --- |
| `status` | `ok` or `no_data_yet` |
| `source` | Stream identifier |
| `as_of` / `accepted_at` | Point-in-time stamp from SEC acceptance datetime when available |
| `clock` | `acceptance_datetime` |
| `message` | `No data yet` when the cache cannot support a measurement |
| `query_as_of` | Optional caller cutoff |

Missing cache, unknown CIK, or offline mode fail closed with `status: "no_data_yet"`. Invalid tickers return `ok: false`. Dashboard routes read the cache only and do not call EDGAR. Invalid `as_of` values return `ok: false`.

Cache directory: `SECDATA_CACHE_DIR` (default `%USERPROFILE%/.tradingbot/secdata`, outside the repo). User-Agent: `Sam Thoresen samthoresen1@gmail.com`. Rate limit: `SECDATA_EDGAR_RPS` (default 6, max 10).

Refresh: `python scripts/refresh_secdata.py --tickers AAPL,MSFT --resume`

## SEC streams (WAVE 6 secdata)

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
