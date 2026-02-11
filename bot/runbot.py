# -*- coding: utf-8 -*-

import os
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from courses import build_courses_handler
from pin import pin_course, pinned_command

# Load environment variables from .env file
load_dotenv()

# Get config from environment variables
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = context.args # This will be ['pin_12345']
    if args and args[0].startswith("pin_"):
        course_id = args[0].replace("pin_", "")
        if course_id:
            await pin_course(update, context, int(course_id))
            return
    await update.message.reply_text(
        "👋 Welcome! \n Use /courses command to start navigating INL catalogue."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command"""
    await update.message.reply_text(
        "📖 How to use this bot:\n\n"
        "/courses - Browse all courses by language, level, and name\n"
        "/available - Browse available courses by language, level, and name\n"
        "/cancel - Cancel current selection"
    )


def main() -> None:
    """Start the bot"""
    if not BOT_TOKEN:
        print("Error: TELEGRAM_BOT_TOKEN environment variable not set")
        return

    # Create application
    application = Application.builder().token(BOT_TOKEN).build()

    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("pinned", pinned_command))
    application.add_handler(build_courses_handler())

    # Start polling
    print("Bot is running...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
