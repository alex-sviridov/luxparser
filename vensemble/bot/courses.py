# -*- coding: utf-8 -*-
from enum import IntEnum
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions
from telegram.ext import (
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
    ConversationHandler,
)
from bot.db import (
    get_distinct_languages, get_distinct_locations, get_distinct_modules,
    get_distinct_levels, get_courses_by_level, get_courses_by_module,
    get_all_courses,
)
from bot.formatters import get_flag, format_courses, format_all_courses, send_long_message

# --- Configuration & States ---
class State(IntEnum):
    LANGUAGE = 0
    LOCATION = 1
    MODULE = 2
    LEVEL = 3

CALLBACK_ALL = "all"
CALLBACK_DISTANCE = "DISTANCE"
DISPLAY_DISTANCE = "DISTANT"

# --- Keyboard Builders ---

def get_languages_keyboard(show_unavailable: bool, callback_prefix: str):
    languages = get_distinct_languages(show_unavailable=show_unavailable)
    if not languages:
        return None
    buttons = [InlineKeyboardButton(get_flag(lang) or lang, callback_data=f"{callback_prefix}:{lang}") for lang in languages]
    keyboard = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]
    return InlineKeyboardMarkup(keyboard)

def get_locations_keyboard(language: str, show_unavailable: bool):
    locations = get_distinct_locations(language, show_unavailable=show_unavailable)

    has_distance = False
    if CALLBACK_DISTANCE in locations:
        has_distance = True
        locations.remove(CALLBACK_DISTANCE)

    buttons = [InlineKeyboardButton(loc, callback_data=f"loc:{loc}") for loc in locations]
    keyboard = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]

    special_row = []
    if has_distance:
        special_row.append(InlineKeyboardButton(f"\U0001f5a5\ufe0f {DISPLAY_DISTANCE}", callback_data=f"loc:{CALLBACK_DISTANCE}"))
    special_row.append(InlineKeyboardButton("\U0001f4cd All locations", callback_data=f"loc:{CALLBACK_ALL}"))
    keyboard.append(special_row)

    keyboard.append([InlineKeyboardButton("\u25c0 Back", callback_data="back_to_lang")])
    return InlineKeyboardMarkup(keyboard)

def get_modules_keyboard(modules: list):
    keyboard = [[InlineKeyboardButton(mod, callback_data=f"mod:{mod}")] for mod in modules]
    keyboard.append([InlineKeyboardButton("\U0001f4cb All modules", callback_data=f"mod:{CALLBACK_ALL}")])
    keyboard.append([InlineKeyboardButton("\u25c0 Back", callback_data="back_to_loc")])
    return InlineKeyboardMarkup(keyboard)

def get_levels_keyboard(levels: list):
    buttons = [InlineKeyboardButton(lvl, callback_data=f"lvl:{lvl}") for lvl in levels]
    keyboard = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    keyboard.append([InlineKeyboardButton("\U0001f4cb Show all", callback_data=f"lvl:{CALLBACK_ALL}")])
    keyboard.append([InlineKeyboardButton("\u25c0 Back", callback_data="back_to_mod")])
    return InlineKeyboardMarkup(keyboard)

# --- Handlers ---

async def start_courses(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()

    command = update.message.text.split()[0].lower()
    show_unavailable = "available" not in command
    context.user_data['show_un'] = show_unavailable

    reply_markup = get_languages_keyboard(show_unavailable, "lang")
    if not reply_markup:
        await update.message.reply_text("\u274c No courses found.")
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

async def select_module(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    show_un = context.user_data.get('show_un', True)
    if "loc:" in query.data:
        val = query.data.split(":")[1]
        context.user_data['location'] = None if val == CALLBACK_ALL else val

    lang = context.user_data['language']
    loc = context.user_data['location']

    modules = get_distinct_modules(lang, loc, show_unavailable=show_un)
    if not modules:
        await query.answer("\u274c No modules found.", show_alert=True)
        return State.LOCATION

    loc_label = "All" if loc is None else (DISPLAY_DISTANCE if loc == CALLBACK_DISTANCE else loc)
    await query.edit_message_text(
        f"{get_flag(lang)} {lang} \u2192 {loc_label} \u2192 Select module:",
        reply_markup=get_modules_keyboard(modules)
    )
    return State.MODULE

async def select_level(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    show_un = context.user_data.get('show_un', True)
    if "mod:" in query.data:
        context.user_data['module'] = query.data.split(":")[1]

    mod = context.user_data['module']

    # "All levels" from module step -> show all courses directly
    if mod == CALLBACK_ALL:
        lang = context.user_data['language']
        loc = context.user_data['location']
        userid = update.effective_message.chat.id
        courses = get_all_courses(lang, loc, show_unavailable=show_un, userid=userid)
        text = format_all_courses(courses)

        await query.message.delete()
        await send_long_message(
            query.message.chat, text, parse_mode="HTML",
            link_preview_options=LinkPreviewOptions(is_disabled=True)
        )
        return ConversationHandler.END

    lang = context.user_data['language']
    loc = context.user_data['location']

    levels = get_distinct_levels(lang, mod, loc, show_unavailable=show_un)
    if not levels:
        await query.answer("\u274c No levels found.", show_alert=True)
        return State.MODULE

    loc_label = "All" if loc is None else (DISPLAY_DISTANCE if loc == CALLBACK_DISTANCE else loc)
    await query.edit_message_text(
        f"{get_flag(lang)} {lang} \u2192 {loc_label} \u2192 {mod} \u2192 Select level:",
        reply_markup=get_levels_keyboard(levels)
    )
    return State.LEVEL

async def show_results(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    show_un = context.user_data.get('show_un', True)
    data_val = query.data.split(":")[1]

    lang = context.user_data['language']
    loc = context.user_data['location']
    mod = context.user_data['module']
    userid = update.effective_message.chat.id

    if data_val == CALLBACK_ALL:
        courses = get_courses_by_module(lang, mod, loc, show_unavailable=show_un, userid=userid)
        text = format_all_courses(courses)
    else:
        courses = get_courses_by_level(lang, data_val, loc, show_unavailable=show_un, userid=userid)
        text = format_courses(courses)

    await query.message.delete()
    await send_long_message(
        query.message.chat, text, parse_mode="HTML",
        link_preview_options=LinkPreviewOptions(is_disabled=True)
    )
    return ConversationHandler.END

async def back_to_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    show_un = context.user_data.get('show_un', True)

    reply_markup = get_languages_keyboard(show_un,"lang")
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
            CommandHandler("courses", start_courses),
            CommandHandler("available", start_courses)
        ],
        states={
            State.LANGUAGE: [CallbackQueryHandler(select_location, pattern=r"^lang:")],
            State.LOCATION: [
                CallbackQueryHandler(select_module, pattern=r"^loc:"),
                CallbackQueryHandler(back_to_start, pattern=r"^back_to_lang$")
            ],
            State.MODULE: [
                CallbackQueryHandler(select_level, pattern=r"^mod:"),
                CallbackQueryHandler(select_location, pattern=r"^back_to_loc$")
            ],
            State.LEVEL: [
                CallbackQueryHandler(show_results, pattern=r"^lvl:"),
                CallbackQueryHandler(select_module, pattern=r"^back_to_mod$")
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True
    )
