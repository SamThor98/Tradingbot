---
source: Brain/Architecture/Discord Integration.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [architecture, discord, alerts]
---

# Discord Integration

> Webhook-based alerts for signals, crashes, and system events.

Discord is the primary notification channel for the bot: scans, trades, guardrail events, and system health.

## Alert Types

- Signal alerts with conviction and score
- Crash alerts with error details
- System status notifications

`send_alert(message, kind=...)` in `notifier.py` styles each alert from `ALERT_KINDS`. Main kinds:

| Kind | Color | When |
|------|-------|------|
| `heartbeat` | Blue | Daily heartbeat (account and token status) |
| `signal` | Green | New trading signal found |
| `order_filled` | Green | Successful order execution |
| `guardrail` | Amber | Order blocked by risk limits or trading halt |
| `sector_block` | Amber | Order blocked by sector exposure |
| `hold_reminder` | Yellow | Reminder to review open positions |
| `order_rejected`, `data_failure`, `crash`, `trailing_stop_failed` | Red | Broker rejection, data or system failure |
| `self_study` | Purple | Trade outcome analysis results |
| `scan_complete` | Blue | Scan summary |

`main.py` also sends embeds directly: Morning Brief at 9:25 AM ET (blue) and the Weekly Digest on Sunday 6 PM ET (purple).

## Setup

1. Create a Discord webhook in your target channel
2. Set `DISCORD_WEBHOOK_URL` in `.env`
3. Set `DISCORD_USER_ID` for @mention pings

## Configuration

| Env Var | Default | Description |
|---------|---------|-------------|
| `DISCORD_WEBHOOK_URL` | none | Discord webhook URL |
| `DISCORD_USER_ID` | none | User ID for @mention pings |
| `ALERT_MIN_CONVICTION` | 20 | Min conviction for any alert |
| `ALERT_PING_CONVICTION` | 50 | Conviction threshold for @ping |
| `ALERT_PING_SCORE` | 60 | Score threshold for @ping |
| `SIMULATION_VIEWER_URL` | `http://127.0.0.1:3000` | Base URL for MiroFish simulation links |

## Ping Logic

Signals with conviction >= `ALERT_PING_CONVICTION` AND score >= `ALERT_PING_SCORE` trigger an @mention. Below `ALERT_MIN_CONVICTION`, no alert is sent.

Error and critical kinds (`error`, `order_rejected`, `order_timeout`, `data_failure`, `crash`, `trailing_stop_failed`, `sector_block`) always prefix `<@DISCORD_USER_ID>` when the user ID is set.

## Slash Commands

The Discord bot in `discord_confirm.py` (requires `DISCORD_BOT_TOKEN` and `DISCORD_CONFIRM_CHANNEL_ID`) registers slash commands, including `/scan` to trigger a signal scan on demand. Invite the bot with the `bot` and `applications.commands` scopes.

## Simulation Links

When [[mirofish-engine]] results carry a simulation id, the bot embed links to `{SIMULATION_VIEWER_URL}/simulation/{sim_id}`.

## Key Files

- `schwab_skill/notifier.py` — webhook alerts
- `schwab_skill/discord_confirm.py` — bot, slash commands, trade confirmations

## Related Pages

- [[signal-scanner]] — source of signal alerts
- [[execution-engine]] — order and guardrail alerts
- [[operator-desk]] — advisory scan and grade brief
- [[feature-flags]] — alert threshold config
- [[system-overview]] — where Discord fits
- [[tradingbot-os]] — OS alerts for a passing run, a crash, a decision, a progress card, a data-health outage, or live drift

---

*Last compiled: 2026-12-21*
