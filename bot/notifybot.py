# -*- coding: utf-8 -*-

"""
Notification script for INL course availability changes.

Can run standalone: python -m bot.notifybot
Or scheduled via bot/runbot.py's JobQueue.
"""

import sys
import logging
from datetime import datetime, timedelta

import requests

from bot.config import BOT_TOKEN, TOUCHFILE, LANGUAGE_FLAGS, setup_logging
from bot import db

TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
log = logging.getLogger(__name__)


def read_last_run() -> str:
    """Read last run timestamp from touchfile; default to 5 minutes ago."""
    if TOUCHFILE.exists():
        text = TOUCHFILE.read_text().strip()
        if text:
            return text
    default = (datetime.now() - timedelta(minutes=5)).isoformat()
    log.info("No touchfile found, defaulting to %s", default)
    return default


def write_last_run(iso_ts: str) -> None:
    """Write the current run timestamp to the touchfile."""
    TOUCHFILE.write_text(iso_ts)


def format_notification(course: dict) -> str:
    """Build the HTML notification message for a single INLL course update."""
    flag = LANGUAGE_FLAGS.get(course["language"], "")
    price = int(float(course["price"]))

    state = (course.get("state") or "").strip().lower()
    if state == "sold out":
        status = "\U0001f534 Sold out"
    elif "register" in state:
        status = f'\U0001f7e2 <a href="{course["url"]}">Available - Register now!</a>'
    else:
        status = f"\u26aa {course.get('state', 'Unknown')}"

    lines = [
        f'{flag} <b>Course Update: {course["language"]} {course["level"]}</b>',
        "",
        f'<b>{course["name"]}</b>',
        f'Type: {course["type"]}',
        f'Location: {course["location"]}',
        f'Schedule: {course["schedule"]}',
        f"Price: {price}\u20ac",
        f"Status: {status}",
    ]
    return "\n".join(lines)


def ve_format_notification(level_key: str, courses: list[dict]) -> str:
    """Build the HTML notification for a group of VE courses sharing the same level."""
    flag = LANGUAGE_FLAGS.get(courses[0]["language"], "")
    lines = [f'{flag} <b>VE Update: {courses[0]["level"]}</b>']

    by_location = {}
    for c in courses:
        loc = c["location"]
        if loc not in by_location:
            by_location[loc] = []
        by_location[loc].append(c)

    for location, loc_courses in by_location.items():
        lines.append(f"\n<b>{location}</b>")
        for c in loc_courses:
            emoji = "\U0001f7e2" if c.get("is_available") else "\U0001f534"
            places = c["places"] if c["places"] else "No"
            lines.append(f"{emoji} {c['schedule']} - {places} places")

    return "\n".join(lines)


def send_message(chat_id: int, text: str) -> bool:
    """Send an HTML message via the Telegram Bot API. Returns True on success."""
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        resp = requests.post(TELEGRAM_API, json=payload, timeout=10)
        if resp.status_code == 200 and resp.json().get("ok"):
            return True
        log.warning("Telegram API error for chat %s: %s %s", chat_id, resp.status_code, resp.text)
        return False
    except requests.RequestException as e:
        log.error("Network error sending to chat %s: %s", chat_id, e)
        return False


def main() -> None:
    if not BOT_TOKEN:
        log.error("TELEGRAM_BOT_TOKEN not set. Exiting.")
        sys.exit(1)

    run_start = datetime.now().isoformat()
    last_run = read_last_run()
    log.info("Checking for courses updated since %s", last_run)

    total_sent = 0
    total_failed = 0

    # --- INLL notifications ---
    updated_courses = db.get_recently_updated_courses(last_run)
    if updated_courses:
        log.info("Found %d updated INLL course(s)", len(updated_courses))
        for course in updated_courses:
            subscribers = db.get_subscribers_for_course(course["id"])
            if not subscribers:
                continue
            message = format_notification(course)
            log.info(
                "Notifying %d subscriber(s) about INLL course %s (%s %s - %s)",
                len(subscribers), course["id"],
                course["language"], course["level"], course["name"],
            )
            for user_id in subscribers:
                if send_message(user_id, message):
                    total_sent += 1
                else:
                    total_failed += 1

    # --- Vivre Ensemble notifications ---
    ve_updated = db.ve_get_recently_updated_courses(last_run)
    if ve_updated:
        log.info("Found %d updated VE course(s)", len(ve_updated))

        # Group by language_level since subscriptions are per-level
        by_level = {}
        for course in ve_updated:
            key = f'{course["language"]}_{course["level"]}'
            if key not in by_level:
                by_level[key] = []
            by_level[key].append(course)

        for level_key, courses in by_level.items():
            subscribers = db.get_subscribers_for_course(level_key)
            if not subscribers:
                continue
            message = ve_format_notification(level_key, courses)
            log.info(
                "Notifying %d subscriber(s) about VE level %s",
                len(subscribers), level_key,
            )
            for user_id in subscribers:
                if send_message(user_id, message):
                    total_sent += 1
                else:
                    total_failed += 1

    if total_sent or total_failed:
        log.info("Done: %d sent, %d failed", total_sent, total_failed)
    else:
        log.info("No course updates found.")
    write_last_run(run_start)


if __name__ == "__main__":
    setup_logging()
    main()
