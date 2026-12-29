---
source: Brain/Runbooks/Schwab OAuth Setup.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [runbook, auth]
---

# Schwab OAuth Setup

> Step-by-step guide for setting up Schwab API authentication.

Source docs: `schwab_skill/COMPLETE_OAUTH.md` (complete OAuth guide), `schwab_skill/docs/CONNECT_SCHWAB_END_USERS.md` (end-user connection guide).

## Local Setup

1. Register two apps at Schwab Developer Portal (market + account); note app keys and secrets
2. Set env vars in `schwab_skill/.env`:
   ```
   SCHWAB_MARKET_APP_KEY=...
   SCHWAB_MARKET_APP_SECRET=...
   SCHWAB_ACCOUNT_APP_KEY=...
   SCHWAB_ACCOUNT_APP_SECRET=...
   SCHWAB_CALLBACK_URL=https://127.0.0.1:8182
   ```
3. Run `python run_dual_auth.py` — complete browser auth for both sessions
4. Verify token files: `tokens_market.enc`, `tokens_account.enc`
5. Test: `python healthcheck.py`

## SaaS Setup

1. Platform registers market and account developer apps
2. Set `SCHWAB_MARKET_*` and `SCHWAB_ACCOUNT_*` on API and workers
3. Set callback URLs: `SCHWAB_CALLBACK_URL` (account) and `SCHWAB_MARKET_CALLBACK_URL` (market)
4. Users connect via dashboard OAuth flow
5. Tokens stored encrypted in `user_credentials` table

## Token Refresh

`DualSchwabAuth` handles auto-refresh. Full expiry: re-run `run_dual_auth.py` (local) or reconnect via dashboard (SaaS).

## Troubleshooting

- Check `/api/health/deep` for token and quote health
- Run `python healthcheck.py` for local diagnostics
- See [[troubleshooting]] for common auth issues

## Related Pages

- [[local-ops-box]] — copy `.env` + `tokens_*.enc` onto the dedicated host
- [[schwab-auth]] — architecture overview
- [[schwab-api-keys]] — env var reference
- [[troubleshooting]] — common auth issues

---

*Last compiled: 2026-12-21*
