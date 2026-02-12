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
    ve_get_distinct_languages, ve_get_distinct_locations, ve_get_distinct_modules,
    ve_get_distinct_levels, ve_get_courses_by_level, ve_get_courses_by_module,
    ve_get_all_courses,
)
from bot.formatters import get_flag, ve_format_courses, ve_format_all_courses

MAX_MSG_LEN = 4096

async def _send_long_message(chat, text: str, **kwargs):
    """Split text into chunks at line boundaries and send as separate messages."""
    while text:
        if len(text) <= MAX_MSG_LEN:
            await chat.send_message(text, **kwargs)
            break
        # Find last newline within the limit
        cut = text.rfind("\n", 0, MAX_MSG_LEN)
        if cut <= 0:
            cut = MAX_MSG_LEN
        await chat.send_message(text[:cut], **kwargs)
        text = text[cut:].lstrip("\n")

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

def get_languages_keyboard(show_unavailable: bool):
    languages = ve_get_distinct_languages(show_unavailable=show_unavailable)
    if not languages:
        return None
    buttons = [InlineKeyboardButton(get_flag(lang) or lang, callback_data=f"ve_lang:{lang}") for lang in languages]
    keyboard = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]
    return InlineKeyboardMarkup(keyboard)

def get_locations_keyboard(language: str, show_unavailable: bool):
    locations = ve_get_distinct_locations(language, show_unavailable=show_unavailable)

    has_distance = False
    if CALLBACK_DISTANCE in locations:
        has_distance = True
        locations.remove(CALLBACK_DISTANCE)

    buttons = [InlineKeyboardButton(loc, callback_data=f"ve_loc:{loc}") for loc in locations]
    keyboard = [buttons[i:i + 3] for i in range(0, len(buttons), 3)]

    special_row = []
    if has_distance:
        special_row.append(InlineKeyboardButton(f"\U0001f5a5\ufe0f {DISPLAY_DISTANCE}", callback_data=f"ve_loc:{CALLBACK_DISTANCE}"))
    special_row.append(InlineKeyboardButton("\U0001f4cd All locations", callback_data=f"ve_loc:{CALLBACK_ALL}"))
    keyboard.append(special_row)

    keyboard.append([InlineKeyboardButton("\u25c0 Back", callback_data="ve_back_to_lang")])
    return InlineKeyboardMarkup(keyboard)

def get_modules_keyboard(modules: list):
    keyboard = [[InlineKeyboardButton(mod, callback_data=f"ve_mod:{mod}")] for mod in modules]
    keyboard.append([InlineKeyboardButton("\U0001f4cb All modules", callback_data=f"ve_mod:{CALLBACK_ALL}")])
    keyboard.append([InlineKeyboardButton("\u25c0 Back", callback_data="ve_back_to_loc")])
    return InlineKeyboardMarkup(keyboard)

def get_levels_keyboard(levels: list):
    buttons = [InlineKeyboardButton(lvl, callback_data=f"ve_lvl:{lvl}") for lvl in levels]
    keyboard = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    keyboard.append([InlineKeyboardButton("\U0001f4cb Show all", callback_data=f"ve_lvl:{CALLBACK_ALL}")])
    keyboard.append([InlineKeyboardButton("\u25c0 Back", callback_data="ve_back_to_mod")])
    return InlineKeyboardMarkup(keyboard)

# --- Handlers ---

async def start_courses(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.clear()

    command = update.message.text.split()[0].lower()
    show_unavailable = "available" not in command
    context.user_data['show_un'] = show_unavailable

    reply_markup = get_languages_keyboard(show_unavailable)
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
    if "ve_lang:" in query.data:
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
    if "ve_loc:" in query.data:
        val = query.data.split(":")[1]
        context.user_data['location'] = None if val == CALLBACK_ALL else val

    lang = context.user_data['language']
    loc = context.user_data['location']

    modules = ve_get_distinct_modules(lang, loc, show_unavailable=show_un)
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
    if "ve_mod:" in query.data:
        context.user_data['module'] = query.data.split(":")[1]

    mod = context.user_data['module']

    # "All levels" from module step → show all courses directly
    if mod == CALLBACK_ALL:
        lang = context.user_data['language']
        loc = context.user_data['location']
        userid = update.effective_message.chat.id
        courses = ve_get_all_courses(lang, loc, show_unavailable=show_un, userid=userid)
        text = ve_format_all_courses(courses)

        await query.message.delete()
        await _send_long_message(
            query.message.chat, text, parse_mode="HTML",
            link_preview_options=LinkPreviewOptions(is_disabled=True)
        )
        return ConversationHandler.END

    lang = context.user_data['language']
    loc = context.user_data['location']

    levels = ve_get_distinct_levels(lang, mod, loc, show_unavailable=show_un)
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
        courses = ve_get_courses_by_module(lang, mod, loc, show_unavailable=show_un, userid=userid)
        text = ve_format_all_courses(courses)
    else:
        courses = ve_get_courses_by_level(lang, data_val, loc, show_unavailable=show_un, userid=userid)
        text = ve_format_courses(courses)

    await query.message.delete()
    await _send_long_message(
        query.message.chat, text, parse_mode="HTML",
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

def build_ve_courses_handler() -> ConversationHandler:
    return ConversationHandler(
        entry_points=[
            CommandHandler("ve", start_courses),
            CommandHandler("ve_available", start_courses)
        ],
        states={
            State.LANGUAGE: [CallbackQueryHandler(select_location, pattern=r"^ve_lang:")],
            State.LOCATION: [
                CallbackQueryHandler(select_module, pattern=r"^ve_loc:"),
                CallbackQueryHandler(back_to_start, pattern=r"^ve_back_to_lang$")
            ],
            State.MODULE: [
                CallbackQueryHandler(select_level, pattern=r"^ve_mod:"),
                CallbackQueryHandler(select_location, pattern=r"^ve_back_to_loc$")
            ],
            State.LEVEL: [
                CallbackQueryHandler(show_results, pattern=r"^ve_lvl:"),
                CallbackQueryHandler(select_module, pattern=r"^ve_back_to_mod$")
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True
    )
