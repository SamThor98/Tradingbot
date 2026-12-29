---
source: Brain/Architecture/Schwab Auth.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [architecture, auth, schwab]
---

# Schwab Auth

> Dual OAuth2 authentication with separate market and account sessions.

## Dual App Architecture

The system uses two separate Schwab Developer API app registrations to isolate market data access from account/trading access.

```mermaid
flowchart LR
    subgraph marketApp [Market App]
        MK[SCHWAB_MARKET_APP_KEY] --> MT[Market Token]
        MT --> Quotes[Quotes and OHLCV]
    end
    subgraph accountApp [Account App]
        AK[SCHWAB_ACCOUNT_APP_KEY] --> AT[Account Token]
        AT --> Orders[Orders and Balances]
    end
```

| Session | Purpose | Used By | Env Prefix | Token File |
|---------|---------|---------|------------|------------|
| Market | Quotes, chains, movers, price history | `market_data.py` | `SCHWAB_MARKET_*` | `tokens_market.enc` |
| Account | Positions, orders, account info | `execution.py` | `SCHWAB_ACCOUNT_*` | `tokens_account.enc` |

Token files live in `schwab_skill/` unless `SCHWAB_TOKEN_DIR` points elsewhere.

## `DualSchwabAuth`

Defined in `schwab_auth.py`:

- `get_market_token()` — market session access token
- `get_account_token()` — account session access token
- Automatic refresh on expiry; reads encrypted token payloads from disk

## Auth Flow

### Local
1. Register two apps at the Schwab Developer Portal
2. Set `SCHWAB_MARKET_APP_KEY`, `SCHWAB_MARKET_APP_SECRET`, `SCHWAB_ACCOUNT_APP_KEY`, `SCHWAB_ACCOUNT_APP_SECRET`
3. Set `SCHWAB_CALLBACK_URL=https://127.0.0.1:8182/` (must match the app registration; code default is `https://127.0.0.1`). `SCHWAB_MARKET_CALLBACK_URL` overrides the market app callback and defaults to `SCHWAB_CALLBACK_URL`.
4. `python run_dual_auth.py` → browser OAuth for both apps
5. Tokens saved as encrypted files
6. `DualSchwabAuth` auto-refreshes on expiry

### SaaS
1. `GET /api/oauth/schwab/authorize-url` (account) and `GET /api/oauth/schwab/market/authorize-url` (market) generate auth URLs
2. User completes browser OAuth
3. Callback (`/api/oauth/schwab/callback`, `/api/oauth/schwab/market/callback`) stores encrypted tokens in the `user_credentials` table (`account_token_payload_enc`, `market_token_payload_enc`), encrypted with `CREDENTIAL_ENCRYPTION_KEY`
4. Per-tenant `DualSchwabAuth` created from DB credentials

## Token Refresh

Automatic via `DualSchwabAuth`. Full expiry requires re-auth (local: `run_dual_auth.py`, SaaS: dashboard reconnect).

OAuth code exchange (`auth.exchange_code_for_tokens` / `schwab_auth.exchange_code`) must **not** fast-fail on `schwab_circuit`. A scan timeout can open the breaker; finishing the Schwab login is how the operator recovers. A successful token response resets the breaker. See [[guardrails]].

## Health Monitoring

- `GET /api/health/deep` reports `market_token_ok`, `account_token_ok`, `last_quote_age_sec`
- `python healthcheck.py` for local CLI diagnostics

## Related Pages

- [[schwab-api-keys]] — credential environment variables
- [[schwab-oauth-setup]] — step-by-step runbook
- [[execution-engine]] — uses the account session
- [[signal-scanner]] — uses the market session
- [[tenant-dashboard-endpoints]] — SaaS OAuth routes
- [[system-overview]] — where auth fits in the pipeline
- [[saas-api]] — SaaS OAuth callback routes
- [[guardrails]] — circuit breaker must not block OAuth recovery

---

*Last compiled: 2026-12-21*
