# Pockbot — Telegram Signal Bot

Pockbot generates technical-analysis signals and supports a user-confirmed **manual-only approval log**. It does not connect to a Pocket Option account or place broker orders.

## Features
- Telegram commands: `/start`, `/help`, `/status`, `/signal [SYMBOL]`
- EMA, RSI, and M1-derived M5/M15 analysis
- Inline approval/cancel buttons for non-WAIT signals
- Approval records are stored in SQLite, bound to the Telegram user, and expire after 90 seconds
- No order execution, login automation, session-cookie handling, or broker API calls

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

## Data modes and important limitations
`DATA_MODE=mock` is synthetic test data and must not be treated as market quotes.
`DATA_MODE=live` uses a generic REST adapter only when you configure a separately verified provider. It is not a Pocket Option integration. No verified Pocket Option live feed or official order API is bundled.

An approval button only records your intention to place a trade manually. It does not place, modify, or close any order. Always verify the live asset, price, expiry, and stake directly in the platform. Trading is risky; signals are not guarantees or financial advice.
