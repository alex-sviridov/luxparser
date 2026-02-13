# -*- coding: utf-8 -*-

from bot.config import LANGUAGE_FLAGS, BOT_USERNAME

MAX_MSG_LEN = 4096


def get_flag(language: str) -> str:
    """Get flag emoji for a language"""
    return LANGUAGE_FLAGS.get(language, "")


def format_status(course: dict) -> str:
    if course.get('is_available'):
        return "\U0001f7e2"
    return "\U0001f534"


def _format_location_group(location: str, courses: list[dict]) -> list[str]:
    lines = [f"\n<b>{location}</b>"]
    for c in courses:
        emoji = format_status(c)
        if c['places'] == 0:
            c['places'] = "No"
        lines.append(f"{emoji} {c['schedule']} - {c['places']} places")
    return lines


def format_courses(courses: list[dict], show_unavailable: bool = True) -> str:
    """Format courses for a single level, grouped by location."""
    if not courses:
        return "\u274c No courses found."

    level = courses[0]['level']
    language = courses[0]['language']
    flag = get_flag(courses[0]['language'])

    if courses[0].get('is_subscribed'):
        pin_link = f' <a href="https://t.me/{BOT_USERNAME}?start=unpin_{language}_{level}">\U0001f4ce Unsubscribe</a>'
    else:
        pin_link = f' <a href="https://t.me/{BOT_USERNAME}?start=pin_{language}_{level}">\U0001f4cc Subscribe</a>'

    lines = [f"{flag} <b>{level}</b> {pin_link}"]

    if not show_unavailable:
        courses = [c for c in courses if c['is_available']]

    by_location = {}
    for c in courses:
        loc = c['location']
        if loc not in by_location:
            by_location[loc] = []
        by_location[loc].append(c)

    if not by_location:
        emoji = format_status({})
        lines.append(f"{emoji} No courses available.")


    for location, loc_courses in by_location.items():
        lines.extend(_format_location_group(location, loc_courses))

    return "\n".join(lines)


def format_all_courses(courses: list[dict]) -> str:
    """Format all courses grouped by level first, then by location."""
    if not courses:
        return "\u274c No courses found."

    by_level = {}
    for c in courses:
        lvl = c['level']
        if lvl not in by_level:
            by_level[lvl] = []
        by_level[lvl].append(c)

    sections = [format_courses(group) for group in by_level.values()]
    return "\n\n".join(sections)

def format_pinned_courses(courses: list[dict]) -> str:
    """Format all courses grouped by level first, then by location."""
    if not courses:
        return "\u274c No courses found."

    by_level = {}
    for c in courses:
        lvl = c['level']
        if lvl not in by_level:
            by_level[lvl] = []
        by_level[lvl].append(c)

    sections = [format_courses(group, show_unavailable=False) for group in by_level.values()]
    return "\n\n".join(sections)

async def send_long_message(chat, text: str, **kwargs):
    """Split text into chunks at line boundaries and send as separate messages."""
    while text:
        if len(text) <= MAX_MSG_LEN:
            await chat.send_message(text, **kwargs)
            break
        cut = text.rfind("\n", 0, MAX_MSG_LEN)
        if cut <= 0:
            cut = MAX_MSG_LEN
        await chat.send_message(text[:cut], **kwargs)
        text = text[cut:].lstrip("\n")
