"""Telegram signal bot with explicit manual-approval logging; no broker execution."""
from __future__ import annotations

import argparse
import logging
import os

from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (Application, CommandHandler, CallbackQueryHandler,
                          ContextTypes)

from market_data import (MockMarketData, LiveMarketData,
                         OTChartsPocketOptionOTC)
from analysis import analyze
from approval_store import create_pending, resolve

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)


def make_provider():
    # Fail closed: never silently start on synthetic prices.
    mode = os.getenv("DATA_MODE", "disabled").lower()
    if mode == "mock":
        if os.getenv("ALLOW_SYNTHETIC_DATA", "").lower() not in {"1", "true", "yes"}:
            raise ValueError("Synthetic data is blocked unless explicitly enabled for tests.")
        return MockMarketData()
    if mode == "otcharts":
        return OTChartsPocketOptionOTC(os.getenv("OTCHARTS_API_KEY", ""))
    if mode == "live":
        return LiveMarketData(os.getenv("LIVE_DATA_URL", ""),
                              os.getenv("LIVE_DATA_API_KEY", ""))
    if mode == "disabled":
        raise ValueError("No market-data provider is configured. Set DATA_MODE=otcharts "
                         "with your OTCharts key, or use mock data for development only.")
    raise ValueError("DATA_MODE must be disabled, mock, live, or otcharts")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Pockbot is running in signal/manual-approval mode. No broker orders are placed.\n"
        "Commands: /signal [SYMBOL], /status, /help"
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/signal [SYMBOL] — analyze OTC pair (default EURUSD_otc)\n"
        "/status — bot mode\n"
        "Confirm records your manual approval only; it does NOT place an order."
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"Mode: MANUAL APPROVAL ONLY | Data: {os.getenv('DATA_MODE', 'disabled')} | "
        "Broker execution: DISABLED"
    )


async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    default_symbol = os.getenv("DEFAULT_SYMBOL", "EURUSD_otc")
    symbol = context.args[0].upper() if context.args else default_symbol.upper()
    try:
        provider = context.application.bot_data["provider"]
        candles = provider.get_candles(symbol, 1, 1500)
        result = analyze(candles)
        message = (
            f"{symbol} — {result['signal']}\n"
            f"Quality score: {result['score']}/5\n"
            f"Trend: {result['trend']} | M5 momentum: {result['momentum']} | "
            f"M15: {result['higher_timeframe']}\n"
            f"RSI14: {result['rsi']:.1f} | MACD histogram: {result['macd_histogram']:.6g}\n"
            f"EMA9/20/50/200: {result['ema9']:.6g} / {result['ema20']:.6g} / "
            f"{result['ema50']:.6g} / {result['ema200']:.6g}\n"
            f"Support: {result['support']:.6g} | Resistance: {result['resistance']:.6g}\n"
            f"ATR14: {result['atr']:.6g} | Volatility: {result['volatility']}\n"
            f"Price: {float(candles[-1]['close']):.8g}\n"
            f"Data source: {provider.name}\n"
            "Analysis only. No order has been placed."
        )
        if result["signal"] == "WAIT":
            await update.message.reply_text(message + "\nWAIT: no approval button.")
            return
        approval_id = create_pending(
            update.effective_user.id, update.effective_chat.id, symbol,
            result["signal"], float(candles[-1]["close"]), int(result["score"])
        )
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("Approve manual trade", callback_data=f"approve:{approval_id}"),
            InlineKeyboardButton("Cancel", callback_data=f"cancel:{approval_id}")
        ]])
        await update.message.reply_text(
            message + "\n\nRecord manual approval? Expires in 90 seconds; "
            "this does not execute a trade.",
            reply_markup=keyboard
        )
    except Exception:
        log.exception("Signal generation failed")
        await update.message.reply_text(
            "Could not generate a signal. Check provider access, symbol availability, "
            "candle history, and application logs."
        )


async def approval_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    action, approval_id = query.data.split(":", 1)
    decision = "approved_manual" if action == "approve" else "cancelled"
    result = resolve(approval_id, query.from_user.id, decision)
    messages = {
        "approved_manual": "Manual approval recorded. No trade was placed.",
        "cancelled": "Request cancelled. No trade was placed.",
        "expired": "This approval expired. Request a fresh analysis if needed.",
        "already_resolved": "This request was already resolved.",
        "unavailable": "This request is unavailable or belongs to another user."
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
        symbol = os.getenv("DEFAULT_SYMBOL", "EURUSD_otc")
        print(analyze(provider.get_candles(symbol, 1, 1500)))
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
