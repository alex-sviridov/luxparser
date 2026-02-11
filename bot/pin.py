# -*- coding: utf-8 -*-
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from bot.db import add_subscription, remove_subscription


async def pin_course(update: Update, context: ContextTypes.DEFAULT_TYPE, courseid: int):
    userid = update.effective_message.chat.id
    if courseid<0:
        remove_subscription(userid, -courseid)
        await update.message.reply_text(f"❌ Unsubscribed! I'll send no more notifications about this course.")        
    else:
        add_subscription(userid, courseid)
        await update.message.reply_text(f"✅ Subscribed! I'll notify you when course is available.")