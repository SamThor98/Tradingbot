---
source: schwab_skill/data/themes.json
created: 2026-12-15
updated: 2026-12-15
tags: [config, themes, dashboard]
---

# Theme baskets

> Version-controlled map from Sam's themes to tickers and reference ETFs. Display config only.

## File

`schwab_skill/data/themes.json`, loaded by `core/themes.py` (`load_themes`).

| Theme | Kind | Reference | Members |
|-------|------|-----------|---------|
| Semicap equipment | basket | SMH | SMH only. No constituent list is in the repo. |
| Chips | basket | SOXX | SOXX only. |
| Cybersecurity | basket | CIBR, HACK | Those two ETFs only. |
| Quantum computing | basket | QTUM | QTUM only. |
| Tokenization | basket | none | ICE, COIN, CRCL, FIGR, SECZ, TW. A member that does not resolve stays in the file with `unresolved: true` and is left out of any price series. |
| Government news | placeholder | none | Not a ticker basket. It will be a headline-to-sector tracker. Not built. |

Checked on 2026-12-15 against the daily price-history path (`market_data` yfinance fallback). ICE, COIN, CRCL, FIGR, SECZ, and TW all returned daily bars. SECZ is Securitize Corp. Schwab quotes were unauthenticated in that environment for every symbol, so the quote path did not confirm or reject a single name.

## Related Pages

- [[sector-strength]] — SPDR sector ETFs, shown beside these themes on the Stage 2 panel
- [[local-dashboard-endpoints]] — `GET /api/theme-stage2`

---

*Last compiled: 2026-12-15*
