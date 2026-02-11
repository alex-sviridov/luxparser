# -*- coding: utf-8 -*-
from telegram import Update, LinkPreviewOptions
from telegram.ext import Application, CommandHandler, ContextTypes
from db import add_subscription, remove_subscription, get_pinned_courses
from formatters import format_all_courses


async def pin_course(update: Update, context: ContextTypes.DEFAULT_TYPE, courseid: int):
    userid = update.effective_message.chat.id
    if courseid<0:
        remove_subscription(userid, -courseid)
        await update.message.reply_text(f"❌ Unsubscribed! I'll send no more notifications about this course.")        
    else:
        add_subscription(userid, courseid)
        await update.message.reply_text(f"✅ Subscribed! I'll notify you when course is available.")


async def pinned_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    userid = update.effective_message.chat.id
    courses = get_pinned_courses(userid)
    text = format_all_courses(courses)
    await update.message.reply_text(
        text, parse_mode="HTML",
        link_preview_options=LinkPreviewOptions(is_disabled=True)
    )