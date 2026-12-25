"""Telegram signal bot with manual approval logging; broker execution is disabled."""
from __future__ import annotations

import argparse
import logging
import os

from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

from market_data import MockMarketData, LiveMarketData
from analysis import analyze
from approval_store import create_pending, resolve

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)


def make_provider():
    mode = os.getenv("DATA_MODE", "unconfigured").lower()
    if mode == "mock":
        return MockMarketData()
    if mode == "live":
        return LiveMarketData(
            os.getenv("LIVE_DATA_URL", ""),
            os.getenv("LIVE_DATA_API_KEY", ""),
            int(os.getenv("MAX_CANDLE_AGE_SECONDS", "180")),
        )
    raise ValueError("DATA_MODE is unconfigured. Configure a verified provider; mock is test-only.")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Pockbot: analysis and manual approval logging only. Broker execution is DISABLED.\n"
        "Commands: /signal [SYMBOL], /status, /help"
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/signal [SYMBOL] — analyse verified provider data\n"
        "/status — bot and data mode\n"
        "Approval only records your intention; it never places a broker order."
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"Mode: MANUAL APPROVAL ONLY | Data: {os.getenv('DATA_MODE', 'unconfigured')} | "
        "Broker execution: DISABLED"
    )


async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    symbol = context.args[0].upper() if context.args else "EURUSD"
    try:
        provider = context.application.bot_data["provider"]
        candles = provider.get_candles(symbol, 1, 600)
        result = analyze(candles)
        last_price = float(candles[-1]["close"])
        message = (
            f"{symbol} — {result['signal']}\n"
            f"Confluence score (not win probability): {result['score']}/5\n"
            f"Trend M15: {result['trend']} | Momentum M5: {result['momentum']}\n"
            f"RSI14: {result['rsi']:.2f}\n"
            f"EMA9/20/50/200: {result['ema']['9']:.6f} / {result['ema']['20']:.6f} / "
            f"{result['ema']['50']:.6f} / {result['ema']['200']:.6f}\n"
            f"MACD histogram: {result['macd']['histogram']:.6f}\n"
            f"Support / resistance: {result['support']:.6f} / {result['resistance']:.6f}\n"
            f"Volatility: {result['volatility']:.6f} | Noisy: {result['noisy']}\n"
            f"Price: {last_price:.6f}\n"
            f"Last candle timestamp: {result['timestamp']}\n"
            f"Data source: {provider.name}\n"
            "Analysis is not a guarantee. No broker order has been placed."
        )
        if result["signal"] == "WAIT":
            await update.message.reply_text(message + "\nWAIT: no approval action is available.")
            return
        approval_id = create_pending(
            update.effective_user.id, update.effective_chat.id, symbol,
            result["signal"], last_price, int(result["score"])
        )
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("Record manual approval", callback_data=f"approve:{approval_id}"),
            InlineKeyboardButton("Cancel", callback_data=f"cancel:{approval_id}")
        ]])
        await update.message.reply_text(
            message + "\n\nThis records approval only; it does NOT execute a trade. "
            "Approval expires in 90 seconds.",
            reply_markup=keyboard
        )
    except Exception:
        log.exception("Signal generation failed")
        await update.message.reply_text(
            "Could not generate a signal. Check provider configuration, data freshness and candle history."
        )


async def approval_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    action, approval_id = query.data.split(":", 1)
    decision = "approved_manual" if action == "approve" else "cancelled"
    result = resolve(approval_id, query.from_user.id, decision)
    messages = {
        "approved_manual": "Manual approval recorded. No trade was placed. Verify the live quote and place manually only if you decide.",
        "cancelled": "Request cancelled. No trade was placed.",
        "expired": "This approval expired. Request a fresh analysis.",
        "already_resolved": "This request was already resolved.",
        "unavailable": "This request is unavailable or belongs to another user.",
    }
    await query.edit_message_reply_markup(reply_markup=None)
    await query.message.reply_text(messages[result])


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        provider = make_provider()
        print(analyze(provider.get_candles("EURUSD", 1, 600)))
        return
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN in .env (see .env.example)")
    app = Application.builder().token(token).build()
    app.bot_data["provider"] = make_provider()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("signal", signal))
    app.add_handler(CallbackQueryHandler(approval_callback, pattern=r"^(approve|cancel):"))
    app.run_polling()


if __name__ == "__main__":
    main()
