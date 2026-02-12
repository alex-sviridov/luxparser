# -*- coding: utf-8 -*-

from bot.config import LANGUAGE_FLAGS, BOT_USERNAME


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
                if course['is_subscribed']:
                    pin_link = f' <a href="https://t.me/{BOT_USERNAME}?start=unpin_inll_{course_id}">\U0001f4ce Unsubscribe</a>'
                else:
                    pin_link = f' <a href="https://t.me/{BOT_USERNAME}?start=pin_inll_{course_id}">\U0001f4cc Subscribe</a>'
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


# --- Vivre Ensemble formatters ---

def ve_format_status(course: dict) -> str:
    if course.get('is_available'):
        return "\U0001f7e2"
    return "\U0001f534"


def _ve_format_location_group(location: str, courses: list[dict]) -> list[str]:
    level = courses[0]["level"]
    lines = [f"\n<b>{location}</b>"]
    for c in courses:
        emoji = ve_format_status(c)
        if c['places'] == 0:
            c['places'] = "No"
        lines.append(f"{emoji} {c['schedule']} - {c['places']} places")
    return lines


def ve_format_courses(courses: list[dict]) -> str:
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

    by_location = {}
    for c in courses:
        loc = c['location']
        if loc not in by_location:
            by_location[loc] = []
        by_location[loc].append(c)

    for location, loc_courses in by_location.items():
        lines.extend(_ve_format_location_group(location, loc_courses))

    return "\n".join(lines)


def ve_format_all_courses(courses: list[dict]) -> str:
    """Format all courses grouped by level first, then by location."""
    if not courses:
        return "\u274c No courses found."

    by_level = {}
    for c in courses:
        lvl = c['level']
        if lvl not in by_level:
            by_level[lvl] = []
        by_level[lvl].append(c)

    sections = [ve_format_courses(group) for group in by_level.values()]
    return "\n\n".join(sections)
