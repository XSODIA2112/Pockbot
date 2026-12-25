"""Telegram signal bot with explicit manual-approval logging; no broker execution."""
from __future__ import annotations
import argparse, logging, os
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (Application, CommandHandler, CallbackQueryHandler,
                          ContextTypes)
from market_data import MockMarketData, LiveMarketData
from analysis import analyze
from approval_store import create_pending, resolve

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

def make_provider():
    # Fail closed: never silently start on synthetic prices.
    mode = os.getenv("DATA_MODE", "disabled").lower()
    if mode == "mock":
        if os.getenv("ALLOW_SYNTHETIC_DATA", "").lower() not in {"1", "true", "yes"}:
            raise ValueError(
                "Synthetic data is blocked. Set ALLOW_SYNTHETIC_DATA=true only "
                "for local development/testing; it is never a live market feed."
            )
        return MockMarketData()
    if mode == "live":
        return LiveMarketData(os.getenv("LIVE_DATA_URL", ""), os.getenv("LIVE_DATA_API_KEY", ""))
    if mode == "disabled":
        raise ValueError(
            "No verified market-data provider is configured. Set DATA_MODE=live "
            "with a separately verified provider, or explicitly enable mock data "
            "for development only."
        )
    raise ValueError("DATA_MODE must be disabled, mock, or live")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Pockbot is running in signal/manual-approval mode. No broker orders are placed.\n"
        "Commands: /signal [SYMBOL], /status, /help"
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/signal [SYMBOL] — analyze (default EURUSD)\n/status — bot mode\n"
        "Confirm records your approval for you to place a trade manually; it does NOT place an order."
    )

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"Mode: MANUAL APPROVAL ONLY | Data: {os.getenv('DATA_MODE','disabled')} | "
        "Broker execution: DISABLED"
    )

async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    symbol = context.args[0].upper() if context.args else "EURUSD"
    try:
        provider = context.application.bot_data["provider"]
        candles = provider.get_candles(symbol, 1, 240)
        result = analyze(candles)
        text = (
            f"{symbol} — {result['signal']}\n"
            f"Confidence score: {result['score']}/5\n"
            f"Trend M15: {result['trend']} | Momentum M5: {result['momentum']}\n"
            f"RSI M1: {result['rsi']:.1f}\n"
            f"Price: {float(candles[-1]['close'])}\n"
            f"Data source: {provider.name}\n"
            "This is an analysis signal, not a guaranteed outcome. No order has been placed."
        )
        if result["signal"] == "WAIT":
            await update.message.reply_text(text + "\nNo approval buttons for WAIT.")
            return
        approval_id = create_pending(
            update.effective_user.id, update.effective_chat.id, symbol,
            result["signal"], float(candles[-1]["close"]), int(result["score"])
        )
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("I approve (manual only)", callback_data=f"approve:{approval_id}"),
            InlineKeyboardButton("Cancel", callback_data=f"cancel:{approval_id}")
        ]])
        await update.message.reply_text(
            text + "\n\nDo you want to record approval to place this manually in the platform? "
            "Approval expires in 90 seconds and does not execute a trade.",
            reply_markup=keyboard
        )
    except Exception:
        log.exception("Signal generation failed")
        await update.message.reply_text(
            "Could not generate a signal. Check the configured data provider and application logs."
        )

async def approval_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    action, approval_id = query.data.split(":", 1)
    decision = "approved_manual" if action == "approve" else "cancelled"
    result = resolve(approval_id, query.from_user.id, decision)
    messages = {
        "approved_manual": "Approval recorded. No trade was placed. If you choose, place it manually in Pocket Option after checking the live price.",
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
        print(analyze(provider.get_candles("EURUSD", 1, 240)))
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
