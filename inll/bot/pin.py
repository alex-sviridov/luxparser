# -*- coding: utf-8 -*-
from telegram import Update, LinkPreviewOptions
from telegram.ext import ContextTypes
from bot.db import add_subscription, remove_subscription, get_pinned_courses
from bot.formatters import format_all_courses, send_long_message

LINK_PREVIEW_OFF = LinkPreviewOptions(is_disabled=True)


async def pin_course(update: Update, context: ContextTypes.DEFAULT_TYPE, courseid: str):
    userid = update.effective_message.chat.id
    add_subscription(userid, courseid)
    await update.message.reply_text("\u2705 Subscribed! I'll notify you when course is available.")

async def unpin_course(update: Update, context: ContextTypes.DEFAULT_TYPE, courseid: str):
    userid = update.effective_message.chat.id
    remove_subscription(userid, courseid)
    await update.message.reply_text("\u274c Unsubscribed! I'll send no more notifications about this course.")


async def pinned_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    userid = update.effective_message.chat.id
    courses = get_pinned_courses(userid)

    if not courses:
        await update.message.reply_text("\u274c No subscriptions yet.")
        return

    text = format_all_courses(courses)
    await send_long_message(
        update.effective_chat, text,
        parse_mode="HTML",
        link_preview_options=LINK_PREVIEW_OFF,
    )
