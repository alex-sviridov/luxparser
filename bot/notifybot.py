# -*- coding: utf-8 -*-

"""
Standalone notification script for INL course availability changes.
Usage: python bot/notifybot.py [db_path]

Checks for courses updated since the last run, finds subscribers,
and sends Telegram notifications.
"""

import os
import sys
import logging
from datetime import datetime, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv

# Load .env from project root (one level up from bot/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# Accept optional DB path from CLI, otherwise use env variable
if len(sys.argv) > 1:
    _db_arg = sys.argv[1]
    DB_PATH = str(Path(_db_arg).resolve())
else:
    DB_PATH = os.environ.get("DB_PATH", "courses.db")
    if not os.path.isabs(DB_PATH):
        DB_PATH = str(PROJECT_ROOT / DB_PATH)

# Override db.DB_PATH before any db calls
import db
db.DB_PATH = DB_PATH

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TOUCHFILE = PROJECT_ROOT / ".last_notify"
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

LANGUAGE_FLAGS = {
    "English": "\U0001f1ec\U0001f1e7",
    "French": "\U0001f1eb\U0001f1f7",
    "Luxembourgish": "\U0001f1f1\U0001f1fa",
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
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
    """Build the HTML notification message for a single course update."""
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

    updated_courses = db.get_recently_updated_courses(last_run)
    if not updated_courses:
        log.info("No course updates found.")
        write_last_run(run_start)
        return

    log.info("Found %d updated course(s)", len(updated_courses))

    total_sent = 0
    total_failed = 0

    for course in updated_courses:
        subscribers = db.get_subscribers_for_course(course["id"])
        if not subscribers:
            continue

        message = format_notification(course)
        log.info(
            "Notifying %d subscriber(s) about course %s (%s %s - %s)",
            len(subscribers), course["id"],
            course["language"], course["level"], course["name"],
        )

        for user_id in subscribers:
            if send_message(user_id, message):
                total_sent += 1
            else:
                total_failed += 1

    log.info("Done: %d sent, %d failed", total_sent, total_failed)
    write_last_run(run_start)


if __name__ == "__main__":
    main()
