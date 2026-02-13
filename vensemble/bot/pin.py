# -*- coding: utf-8 -*-
from telegram import Update, LinkPreviewOptions
from telegram.ext import ContextTypes, CallbackQueryHandler
from bot.db import add_subscription, remove_subscription, get_pinned_courses, get_distinct_levels
from bot.courses import get_languages_keyboard
from bot.formatters import format_pinned_courses, send_long_message, get_flag

LINK_PREVIEW_OFF = LinkPreviewOptions(is_disabled=True)

# TODO: /pinall command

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

    text = format_pinned_courses(courses)
    await send_long_message(
        update.effective_chat, text,
        parse_mode="HTML",
        link_preview_options=LINK_PREVIEW_OFF,
    )

async def pinall_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    userid = update.effective_message.chat.id
    reply_markup = get_languages_keyboard(True, "pinall")
    if not reply_markup:
        await update.message.reply_text("\u274c No courses found.")
        return

    text = "\U0001f30d Select a language to subscribe to all its levels:"
    await update.message.reply_text(text, reply_markup=reply_markup)
    return

async def pinall_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    userid = update.effective_message.chat.id

    query = update.callback_query
    await query.answer()

    data = query.data  # e.g. "pinall:EN"
    language = data.split(":", 1)[1]

    levels = get_distinct_levels(language, show_unavailable=True)
    if not levels:
        await query.answer("\u274c No courses found.", show_alert=True)
        return

    for level in levels:
        add_subscription(userid, f"{language}_{level}")

    await query.edit_message_text(f"✅ Subscribed to all modules in {get_flag(language)} {language}!")
