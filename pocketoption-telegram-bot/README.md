# Pockbot — Telegram Signal Bot

Pockbot is a technical-analysis and manual-approval logging bot. It does not connect to your Pocket Option account and does not place broker orders.

## Current features
- Telegram commands: `/start`, `/help`, `/status`, `/signal [SYMBOL]`
- Technical analysis: EMA 9/20/50/200, Wilder RSI14, MACD, ATR, support/resistance
- M1 analysis with M5/M15 confirmation and candle-gap checks
- Inline manual approval/cancel buttons for non-WAIT signals
- Approval records stored in SQLite, bound to the Telegram user, and expire after 90 seconds
- Broker execution remains disabled

## Install and run
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m pytest -q
python bot.py
```

Set `TELEGRAM_BOT_TOKEN` and, when using OTCharts, `OTCHARTS_API_KEY` in your local `.env`. Never commit this file or paste credentials into chat. The root `.gitignore` excludes `.env`.

## Pocket Option OTC market data
Set:
```env
DATA_MODE=otcharts
DEFAULT_SYMBOL=EURUSD_otc
OTCHARTS_API_KEY=your_key_in_local_env_only
```

The provider reads the OTCharts `otc` venue only. It checks the venue symbol catalogue, refuses symbols reported closed, and stops when candle gaps are reported. It does not substitute Forex quotes for OTC quotes.

Important limitations:
- OTCharts is an independent third-party read-only data service, not an official Pocket Option API. Pocket Option does not publish a developer API.
- OTCharts Free provides 200 requests in the first month, five instruments on one chosen book, and no live streaming. The bot therefore requests candles only when a user explicitly asks for `/signal`; do not schedule frequent polling.
- The free tier does not provide a live stream. Signals are based on the latest returned candles and may not be real-time.
- The free tier may not return payout percentages. Pockbot does not invent payout or break-even values.
- OTCharts documents Pocket Option OTC candle timestamps on its broker clock. Do not merge these candles with external Forex data.
- Check OTCharts usage and plan limits before repeated use.

## Other data modes
- `DATA_MODE=disabled` is the safe default.
- `DATA_MODE=mock` is deterministic synthetic test data and requires `ALLOW_SYNTHETIC_DATA=true`. Never use it for live decisions.
- `DATA_MODE=live` is a generic JSON REST adapter only. It is not a Pocket Option integration.

## Approval and execution
An approval button only records your intention to place a trade manually. It does not place, modify, or close any order. No login automation, session-cookie handling, broker order API, or emergency-stop order router is implemented. Always verify the live asset, price, expiry, and stake directly in the platform.

Trading is risky. Signals are not guarantees and are not financial advice.
