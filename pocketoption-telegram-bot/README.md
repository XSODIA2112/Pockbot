# Pocket Option Telegram Paper Signal Bot

A **paper-only signal demonstrator**. It does not log in to Pocket Option, place orders,
handle deposits, or execute trades. Signals are not guarantees or financial advice.

## Features
- Telegram commands: `/start`, `/help`, `/status`, `/signal [SYMBOL]`
- EMA, RSI, and M1-derived closed M5/M15 multi-timeframe analysis
- Deterministic synthetic mock feed, clearly labeled as mock
- Separate generic REST live-data adapter (disabled by default)
- Tests for indicators and aggregation

## Install
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```
Edit `.env` and set `TELEGRAM_BOT_TOKEN` from Telegram's BotFather. Keep the token secret.
Never replace an existing `.env`; merge settings manually if you already have one.

## Run tests and dry-run
```bash
python -m pytest -q
python bot.py --dry-run
```

## Start Telegram bot
```bash
python bot.py
```
Open your bot in Telegram and send `/start`, then `/signal EURUSD`.

## Data modes
`DATA_MODE=mock` is the safe default and produces synthetic data, not market prices.
`DATA_MODE=live` enables a generic HTTP adapter. Set `LIVE_DATA_URL` only after
verifying the provider, its terms, and its exact API schema. It must return JSON:
```json
{"candles":[{"timestamp":1700000000,"open":1.1,"high":1.2,"low":1.0,"close":1.15}]}
```
The adapter validates OHLC fields. It is not an official Pocket Option integration.
No live feed is bundled or represented as verified. M1 candles cannot validate a
5-second expiry; this project deliberately does not generate 5-second trade calls.

## Safety and limitations
- Paper analysis only; no order execution code exists.
- No martingale, stake sizing, or claims of profitability.
- M5 and M15 are aggregated from completed M1 bars; real providers must supply
  chronological, gap-checked candles for meaningful results.
- The simple indicator agreement is educational and has no demonstrated trading edge.
- Binary-options trading is high risk and may be restricted by local law or platform terms.
