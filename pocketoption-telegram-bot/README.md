# Pockbot — Telegram Signal Bot

Pockbot is a technical-analysis and manual-approval logging bot. It does not connect to a Pocket Option account and does not place broker orders.

## Current features
- Telegram commands: `/start`, `/help`, `/status`, `/signal [SYMBOL]`
- EMA/RSI analysis and M1-derived M5/M15 trend/momentum checks
- Inline approval/cancel buttons for non-WAIT signals
- Approval records stored in SQLite, bound to the Telegram user, and expire after 90 seconds
- No broker order execution, login automation, session-cookie handling, or Pocket Option API calls

## Install and run
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m pytest -q
python bot.py
```

Set `TELEGRAM_BOT_TOKEN` in your local `.env`; never commit it. Optional `APPROVAL_DB_PATH` selects the SQLite database path.

## Market-data safety and limitations
The bot now fails closed by default: `DATA_MODE=disabled` means it will not start market analysis until a data mode is explicitly configured.

- `DATA_MODE=mock` is deterministic synthetic test data. It is blocked unless `ALLOW_SYNTHETIC_DATA=true` is explicitly set. Use only for local development and tests, never as live quotes.
- `DATA_MODE=live` uses a generic JSON REST adapter only when you configure a separately verified provider. Its expected response schema is documented in `market_data.py`. This adapter is not a Pocket Option integration.
- No official Pocket Option public market-data API, OTC feed, or order-execution API has been verified or implemented in this project. Do not substitute third-party Forex quotes for Pocket Option OTC prices.
- If a provider cannot verify source, symbol mapping, candle timestamps, and freshness, do not use its output for live decisions.

## Approval and execution
An approval button only records your intention to place a trade manually. It does not place, modify, or close any order. The current interface does not implement stake/expiry risk controls or a broker order API. Always verify the live asset, price, expiry, and stake directly in the platform.

Pocket Option's published offer agreement states that it may cancel or revise trading results for operations performed with unauthorized bot software. Check the current agreement and obtain written clarification from the platform before using any third-party automation.

Trading is risky. Signals are not guarantees and are not financial advice.
