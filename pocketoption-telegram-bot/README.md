# Pockbot — Telegram Signal Assistant

Pockbot currently provides technical analysis and a Telegram manual-approval log. **It does not place Pocket Option orders.** The generic REST adapter is not an official Pocket Option connector.

## Current capabilities
- Telegram: `/start`, `/help`, `/status`, `/signal [SYMBOL]`
- RSI14, EMA9/20/50/200, MACD, M5/M15 trend and momentum checks
- Basic support/resistance, volatility/noise checks and candle confirmation
- Conservative CALL / PUT / WAIT decision; WAIT is used when data/history is insufficient or conditions do not align
- Approval/cancel buttons stored in SQLite, bound to the Telegram user and expiring after 90 seconds
- Broker execution is disabled; approval only records intent to trade manually

## Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m pytest -q
python bot.py
```

Set `TELEGRAM_BOT_TOKEN` in the local `.env`. Never commit credentials.

## Market data modes
- `DATA_MODE=unconfigured` (default): fail closed; no signals are generated.
- `DATA_MODE=mock`: synthetic test data only. Never use it for trading.
- `DATA_MODE=live`: generic JSON REST adapter for a provider you independently verified. It expects timestamped OHLC candles and checks chronology, OHLC validity and data freshness. This does **not** make it a Pocket Option feed.

No public developer API or supported order endpoint has been verified for Pocket Option in this project. Do not use unofficial session-cookie, password-scraping, browser-control or reverse-engineered integrations. The broker's agreement reserves the right to cancel or revise trades executed with unauthorized bot software. Confirm the current agreement and your account's regional terms before using any automation.

## OTC warning
OTC prices are broker-specific. Do not feed external Forex quotes into an OTC symbol or label an unverified provider as Pocket Option OTC. The current repository has no verified Pocket Option OTC feed, so OTC market data must be treated as unavailable.

## Approval semantics
The Telegram approval button records your manual approval only. It does not execute, modify or close an order. Always verify the symbol, OTC status, live quote, stake and expiry directly in the broker terminal.

## Testing
Run `python -m pytest -q`. The repository's GitHub Actions CI also runs the tests on pushes and pull requests.
