# -*- coding: utf-8 -*-

import argparse
import asyncio
import logging

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from bot.config import BOT_TOKEN, setup_logging
from bot.courses import build_courses_handler
from bot.pin import pin_course, unpin_course, pinned_command

from bot.parser import main as parser_main
from bot.notifybot import main as notifier_main

log = logging.getLogger(__name__)


# --- Scheduled jobs (run in thread pool via asyncio.to_thread) ---

async def parser_job(context: ContextTypes.DEFAULT_TYPE):
    """Scrape courses periodically."""
    try:
        await asyncio.to_thread(parser_main)
    except Exception:
        log.exception("Parser job failed")


async def notifier_job(context: ContextTypes.DEFAULT_TYPE):
    """Check for course updates and notify subscribers periodically."""
    try:
        await asyncio.to_thread(notifier_main)
    except Exception:
        log.exception("Notifier job failed")


# --- Bot command handlers ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = context.args
    if args and args[0].startswith("pin_"):
        course_id = args[0].replace("pin_", "")
        if course_id:
            await pin_course(update, context, course_id)
            return
    if args and args[0].startswith("unpin_"):
        course_id = args[0].replace("unpin_", "")
        if course_id:
            await unpin_course(update, context, course_id)
            return
    await help_command(update, context)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command"""
    await update.message.reply_text(
        "👋 <b>Welcome to the unofficial 🇱🇺INL🇱🇺 Notification Bot</b>\n\n"
        "👀 I monitor course availability and notify you as soon as spots open.\n"
        "⏰ Courses are checked every <b>minute</b>.\n\n"
        "\U0001f4d6 How to use this bot:\n\n"
        "/courses — Browse all courses and subscribe\n"
        "/available — Show currently available courses\n"
        "/pinned — View your subscriptions\n"
        "/cancel - Cancel current selection"
    )


# --- Main ---

def main() -> None:
    """Start the bot with scheduled parser and notifier jobs."""
    parser = argparse.ArgumentParser(description="INLL Telegram Bot")
    parser.add_argument(
        "--disable_scheduler",
        action="store_true",
        help="Disable scheduled jobs (parser, notifier)",
    )
    args = parser.parse_args()

    setup_logging()

    if not BOT_TOKEN:
        log.error("TELEGRAM_BOT_TOKEN environment variable not set")
        return

    # Create application
    application = Application.builder().token(BOT_TOKEN).build()

    # Add command handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("pinned", pinned_command))
    application.add_handler(build_courses_handler())

    if not args.disable_scheduler:
        # Schedule periodic jobs
        job_queue = application.job_queue

        # Parser
        job_queue.run_repeating(parser_job, interval=120, first=60, name="parser")

        # Notifier
        job_queue.run_repeating(notifier_job, interval=120, first=300, name="notifier")

        log.info("Bot starting with periodic jobs: parser (2m), notifier (5m)")
    else:
        log.info("Bot starting with scheduler disabled")

    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
