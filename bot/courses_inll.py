# -*- coding: utf-8 -*-
import logging
from enum import IntEnum
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions
from telegram.ext import (
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
    ConversationHandler,
)
from bot.db import (
    get_distinct_languages, get_distinct_locations, get_distinct_levels,
    get_distinct_names, get_courses_by_filter, get_courses_by_level,
)
from bot.formatters import get_flag, format_courses, format_all_courses

# --- Configuration & States ---
class State(IntEnum):
    LANGUAGE = 0
    LOCATION = 1
    LEVEL = 2
    NAME = 3

PREFIX_LOC = "INLL "
CALLBACK_ALL = "all"
CALLBACK_ELEARNING = "eLearning"

# --- Keyboard Builders ---

def get_languages_keyboard(show_unavailable: bool):
    languages = get_distinct_languages(show_unavailable=show_unavailable)
    if not languages:
        return None

    # Grid: Row of 3 (Flags only)
    buttons = [InlineKeyboardButton(get_flag(lang), callback_data=f"lang:{lang}") for lang in languages]
    keyboard = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]
    return InlineKeyboardMarkup(keyboard)

def get_locations_keyboard(language: str, show_unavailable: bool):
    locations = get_distinct_locations(language, show_unavailable=show_unavailable)

    has_elearning = False
    if CALLBACK_ELEARNING in locations:
        has_elearning = True
        locations.remove(CALLBACK_ELEARNING)

    # Row of 3 for locations (Shortened names)
    buttons = [InlineKeyboardButton(loc.removeprefix(PREFIX_LOC), callback_data=f"loc:{loc}") for loc in locations]
    keyboard = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]

    # Row: eLearning + All
    special_row = []
    if has_elearning:
        special_row.append(InlineKeyboardButton("\U0001f5a5\ufe0f eLearning", callback_data=f"loc:{CALLBACK_ELEARNING}"))
    special_row.append(InlineKeyboardButton("\U0001f4cd All locations", callback_data=f"loc:{CALLBACK_ALL}"))
    keyboard.append(special_row)

    keyboard.append([InlineKeyboardButton("\u25c0 Back", callback_data="back_to_lang")])
    return InlineKeyboardMarkup(keyboard)

def get_levels_keyboard(levels: list):
    # Row of 2
    buttons = [InlineKeyboardButton(lvl, callback_data=f"lvl:{lvl}") for lvl in levels]
    keyboard = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    keyboard.append([InlineKeyboardButton("\u25c0 Back", callback_data="back_to_loc")])
    return InlineKeyboardMarkup(keyboard)

def get_names_keyboard(names: list):
    # Column of 1
    keyboard = [[InlineKeyboardButton(name, callback_data=f"name:{i}")] for i, name in enumerate(names)]
    keyboard.append([InlineKeyboardButton("\U0001f4cb All courses", callback_data=f"name:{CALLBACK_ALL}")])
    keyboard.append([InlineKeyboardButton("\u25c0 Back", callback_data="back_to_lvl")])
    return InlineKeyboardMarkup(keyboard)

# --- Handlers ---

async def start_courses(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Entry point for /courses (all) and /available (filtered)."""
    context.user_data.clear()

    # Determine mode from command
    command = update.message.text.split()[0].lower()
    show_unavailable = "available" not in command
    context.user_data['show_un'] = show_unavailable

    reply_markup = get_languages_keyboard(show_unavailable)
    if not reply_markup:
        await update.message.reply_text("\u274c No courses found matching your criteria.")
        return ConversationHandler.END

    text = "\U0001f30d Select a language:" + (" (Available only)" if not show_unavailable else "")
    await update.message.reply_text(text, reply_markup=reply_markup)
    return State.LANGUAGE

async def select_location(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    show_un = context.user_data.get('show_un', True)
    if "lang:" in query.data:
        context.user_data['language'] = query.data.split(":")[1]

    lang = context.user_data['language']
    reply_markup = get_locations_keyboard(lang, show_un)

    await query.edit_message_text(
        f"{get_flag(lang)} {lang} \u2192 Select location:",
        reply_markup=reply_markup
    )
    return State.LOCATION

async def select_level(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    show_un = context.user_data.get('show_un', True)
    if "loc:" in query.data:
        val = query.data.split(":")[1]
        context.user_data['location'] = None if val == CALLBACK_ALL else val

    lang = context.user_data['language']
    loc = context.user_data['location']

    levels = get_distinct_levels(lang, loc, show_unavailable=show_un)
    if not levels:
        await query.answer("\u274c No levels found.", show_alert=True)
        return State.LOCATION

    loc_label = "All" if loc is None else loc.removeprefix(PREFIX_LOC)
    await query.edit_message_text(
        f"{get_flag(lang)} {lang} \u2192 {loc_label} \u2192 Select level:",
        reply_markup=get_levels_keyboard(levels)
    )
    return State.LEVEL

async def select_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    show_un = context.user_data.get('show_un', True)
    if "lvl:" in query.data:
        context.user_data['level'] = query.data.split(":")[1]

    lang = context.user_data['language']
    loc = context.user_data['location']
    lvl = context.user_data['level']

    names = get_distinct_names(lang, lvl, loc, show_unavailable=show_un)
    context.user_data['names_map'] = names

    await query.edit_message_text(
        f"{get_flag(lang)} {lang} \u2192 {lvl} \u2192 Select course:",
        reply_markup=get_names_keyboard(names)
    )
    return State.NAME

async def show_results(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    show_un = context.user_data.get('show_un', True)
    data_val = query.data.split(":")[1]

    lang = context.user_data['language']
    loc = context.user_data['location']
    lvl = context.user_data['level']
    userid = update.effective_message.chat.id
    # TODO: Merge these two into the same function
    if data_val == CALLBACK_ALL:
        courses = get_courses_by_level(lang, lvl, loc, show_unavailable=show_un, userid=userid)
        text = format_all_courses(courses)
    else:
        name = context.user_data['names_map'][int(data_val)]
        courses = get_courses_by_filter(lang, lvl, name, loc, show_unavailable=show_un, userid=userid)
        text = format_courses(courses)

    await query.message.delete()
    await query.message.chat.send_message(
        text, parse_mode="HTML",
        link_preview_options=LinkPreviewOptions(is_disabled=True)
    )
    return ConversationHandler.END

async def back_to_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    show_un = context.user_data.get('show_un', True)

    reply_markup = get_languages_keyboard(show_un)
    text = "\U0001f30d Select a language:" + (" (Available only)" if not show_un else "")
    await query.edit_message_text(text, reply_markup=reply_markup)
    return State.LANGUAGE

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.effective_message.reply_text("\u274c Cancelled.")
    return ConversationHandler.END

# --- Handler Construction ---

def build_courses_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[
            CommandHandler("inll", start_courses),
            CommandHandler("inll_available", start_courses)
        ],
        states={
            State.LANGUAGE: [CallbackQueryHandler(select_location, pattern=r"^lang:")],
            State.LOCATION: [
                CallbackQueryHandler(select_level, pattern=r"^loc:"),
                CallbackQueryHandler(back_to_start, pattern=r"^back_to_lang$")
            ],
            State.LEVEL: [
                CallbackQueryHandler(select_name, pattern=r"^lvl:"),
                CallbackQueryHandler(select_location, pattern=r"^back_to_loc$")
            ],
            State.NAME: [
                CallbackQueryHandler(show_results, pattern=r"^name:"),
                CallbackQueryHandler(select_level, pattern=r"^back_to_lvl$")
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True
    )
