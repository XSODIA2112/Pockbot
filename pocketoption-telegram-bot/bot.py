"""Telegram paper-trading signal bot. No real-money execution."""
from __future__ import annotations
import argparse, logging, os
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from market_data import MockMarketData, LiveMarketData
from analysis import analyze

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

def make_provider():
    mode = os.getenv("DATA_MODE", "mock").lower()
    if mode == "mock":
        return MockMarketData()
    if mode == "live":
        return LiveMarketData(os.getenv("LIVE_DATA_URL", ""), os.getenv("LIVE_DATA_API_KEY", ""))
    raise ValueError("DATA_MODE must be mock or live")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Paper Signal Bot is running. No trades are placed.\\n"
        "Commands: /signal [SYMBOL], /status, /help"
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("/signal [SYMBOL] — analyze (default EURUSD)\\n/status — bot mode\\n"
                                    "Signals are educational paper-only output, not financial advice.")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"Mode: PAPER ONLY | Data: {os.getenv('DATA_MODE','mock')} | Execution: DISABLED")

async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    symbol = context.args[0].upper() if context.args else "EURUSD"
    try:
        provider = context.application.bot_data["provider"]
        candles = provider.get_candles(symbol, 1, 240)
        result = analyze(candles)
        await update.message.reply_text(
            f"{symbol} — {result['signal']}\\n"
            f"Confidence score: {result['score']}/5\\n"
            f"Trend M15: {result['trend']} | Momentum M5: {result['momentum']}\\n"
            f"RSI M1: {result['rsi']:.1f}\\n"
            f"Paper idea only; no order was placed. Data: {provider.name}"
        )
    except Exception as exc:
        log.exception("Signal generation failed")
        await update.message.reply_text(f"Could not generate signal: {exc}")

def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if args.dry_run:
        provider = make_provider()
        print(analyze(provider.get_candles("EURUSD", 1, 240)))
        return
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN in .env (see .env.example)")
    app = Application.builder().token(token).build()
    app.bot_data["provider"] = make_provider()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("signal", signal))
    app.run_polling()

if __name__ == "__main__":
    main()
