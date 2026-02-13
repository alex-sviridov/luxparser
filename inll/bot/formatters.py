# -*- coding: utf-8 -*-

from bot.config import LANGUAGE_FLAGS, BOT_USERNAME

MAX_MSG_LEN = 4096


def get_flag(language: str) -> str:
    """Get flag emoji for a language"""
    return LANGUAGE_FLAGS.get(language, "")


def format_status(course: dict) -> tuple[str, str]:
    """Return (emoji, status text) for a course"""
    state = (course.get('state') or '').strip().lower()
    url = course.get('url', '')

    if state == 'sold out':
        return "\U0001f534", "Sold out"
    elif state in ('sign in / register', ''):
        return "\U0001f7e2", f'<a href="{url}">Available</a>'
    else:
        return "\u26aa", course.get('state', 'Unknown')


def _format_course_group(courses: list[dict], show_name: bool = True) -> str:
    """Format a group of courses with the same name, grouped by location"""
    language = courses[0]['language']
    level = courses[0]['level']
    name = courses[0]['name']
    flag = get_flag(language)

    if show_name:
        lines = [f"{flag} <b>{language} - {level} - {name}</b>"]
    else:
        lines = [f"{flag} <b>{language} - {level}</b>"]

    # Group courses by location
    by_location = {}
    for course in courses:
        loc = course['location']
        if loc not in by_location:
            by_location[loc] = []
        by_location[loc].append(course)

    for location, location_courses in by_location.items():
        lines.append(f"\n<b>{location}</b>")
        for c in location_courses:
            price = int(float(c['price']))
            emoji, status = format_status(c)

            # Construct the base line
            line = f"{emoji} {c['schedule']} - {price}\u20ac - {status}"

            # Add pin icon if Sold Out
            if (c.get('state') or '').strip().lower() == 'sold out':
                course_id = c.get('id', 'unknown')
                if c['is_subscribed']:
                    pin_link = f' <a href="https://t.me/{BOT_USERNAME}?start=unpin_{course_id}">\U0001f4ce Unsubscribe</a>'
                else:
                    pin_link = f' <a href="https://t.me/{BOT_USERNAME}?start=pin_{course_id}">\U0001f4cc Subscribe</a>'
                line += pin_link

            lines.append(line)

    return "\n".join(lines)


def format_courses(courses: list[dict]) -> str:
    """Format courses list grouped by name and location"""
    if not courses:
        return "\u274c No courses found."

    return _format_course_group(courses)


def format_all_courses(courses: list[dict]) -> str:
    """Format all courses grouped by name, then by location"""
    if not courses:
        return "\u274c No courses found."

    # Group by name
    by_name = {}
    for course in courses:
        n = course['name']
        if n not in by_name:
            by_name[n] = []
        by_name[n].append(course)

    sections = [_format_course_group(group) for group in by_name.values()]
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
