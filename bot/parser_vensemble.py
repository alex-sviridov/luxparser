# -*- coding: utf-8 -*-

"""Vivre Ensemble course parser — fetches JSON from education.lu API."""

import logging
import sqlite3
from datetime import datetime

import requests

from bot.config import DB_PATH, setup_logging

API_URL = "https://ssl.education.lu/gicea-wsrest/nat/getCoursList"
PORTAL_URL = "https://ssl.education.lu/ve-portal/#/home"
LANGUAGE_MAP = {
    "EN": "English",
    "FR": "French",
    "DE": "German",
}
MODULE_MAP = {
    "VEM1-DFC": "1. Fundamental Rights of Citizen",
    "VEM2-IEC": "2. The state and municipal institutions",
    "VEM3-HIE": "3. The history of the Grand Duchy",
}

log = logging.getLogger(__name__)


def fetch_courses():
    """Fetch course list from the Vivre Ensemble JSON API."""
    try:
        response = requests.get(API_URL, timeout=30)
        response.raise_for_status()
        data = response.json()
        log.info("Fetched %d courses from API", len(data))
        return data
    except requests.exceptions.RequestException as e:
        log.error("Error fetching courses from API: %s", e)
        return []
    except ValueError as e:
        log.error("Error parsing JSON response: %s", e)
        return []


def transform_course(raw):
    """Map a single API course object to the DB row schema."""
    code = raw.get("code", "")
    places = raw.get("nbPlacesRestantes") or 0
    date_str = raw.get("dateCours", "")
    time_str = raw.get("horaireCours", "")
    duration_str = raw.get("dureeLib", "")
    module = MODULE_MAP.get(code[:8], code[:8])

    return {
        "id": raw["id"],
        "code": code,
        "language": LANGUAGE_MAP.get(raw.get("codeLangue", ""), raw.get("codeLangue", "Unknown")),
        "level": code[:9],
        "module": module,
        "name": raw.get("intitule", ""),
        "location": raw.get("villeFormation", ""),
        "schedule": f"{date_str} {time_str} ({duration_str})",
        "places": places,
        "is_available": 1 if places > 0 else 0,
        "url": PORTAL_URL,
    }


def sync_courses_db(courses, db_path):
    """Three-way sync: insert new, update changed, soft-delete removed."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS courses_vensemble (
            id INTEGER PRIMARY KEY,
            code TEXT,
            language TEXT,
            module TEXT,
            level TEXT,
            name TEXT,
            location TEXT,
            schedule TEXT,
            places INTEGER,
            is_available INTEGER,
            url TEXT,
            updated_at TEXT,
            deleted_at TEXT
        )
    ''')

    now = datetime.now().isoformat()

    # Build dict of incoming courses keyed by id
    incoming = {c["id"]: c for c in courses}

    # Fetch all existing rows (including soft-deleted)
    cursor.execute("SELECT * FROM courses_vensemble")
    existing_rows = {row["id"]: dict(row) for row in cursor.fetchall()}

    inserted = 0
    updated = 0
    undeleted = 0
    soft_deleted = 0

    for course_id, course in incoming.items():
        if course_id not in existing_rows:
            # New course
            cursor.execute('''
                INSERT INTO courses_vensemble
                    (id, code, language, level, module, name, location, schedule,
                     places, is_available, url, updated_at, deleted_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
            ''', (
                course["id"], course["code"], course["language"],
                course["level"], course["module"], course["name"], course["location"],
                course["schedule"], course["places"], course["is_available"],
                course["url"], now,
            ))
            inserted += 1
        else:
            existing = existing_rows[course_id]

            if existing["deleted_at"] is not None:
                # Previously soft-deleted, now back — un-delete and update all fields
                cursor.execute('''
                    UPDATE courses_vensemble
                    SET code=?, language=?, level=?, name=?, location=?,
                        schedule=?, places=?, is_available=?, url=?,
                        updated_at=?, deleted_at=NULL
                    WHERE id=?
                ''', (
                    course["code"], course["language"], course["level"],
                    course["name"], course["location"], course["schedule"],
                    course["places"], course["is_available"], course["url"],
                    now, course_id,
                ))
                undeleted += 1
                log.info("Course %d un-deleted: %s", course_id, course["name"])

            elif existing["places"] != course["places"] or existing["is_available"] != course["is_available"]:
                # Places or availability changed
                log.info("Course %d updated: places %d -> %d",
                         course_id, existing["places"], course["places"])
                cursor.execute('''
                    UPDATE courses_vensemble
                    SET places=?, is_available=?, updated_at=?
                    WHERE id=?
                ''', (course["places"], course["is_available"], now, course_id))
                updated += 1

    # Soft-delete courses no longer in API
    removed_ids = set(existing_rows.keys()) - set(incoming.keys())
    for removed_id in removed_ids:
        if existing_rows[removed_id]["deleted_at"] is None:
            cursor.execute('''
                UPDATE courses_vensemble
                SET deleted_at=?, updated_at=?
                WHERE id=?
            ''', (now, now, removed_id))
            soft_deleted += 1
            log.info("Course %d soft-deleted: %s", removed_id, existing_rows[removed_id]["name"])

    conn.commit()
    conn.close()

    log.info("Sync done: %d inserted, %d updated, %d un-deleted, %d soft-deleted, %d unchanged",
             inserted, updated, undeleted, soft_deleted,
             len(incoming) - inserted - updated - undeleted)


def main():
    setup_logging()

    raw_courses = fetch_courses()
    if not raw_courses:
        log.warning("No courses fetched, skipping sync")
        return

    courses = []
    for raw in raw_courses:
        try:
            courses.append(transform_course(raw))
        except (KeyError, TypeError) as e:
            log.warning("Skipping malformed course entry: %s (error: %s)", raw.get("id", "?"), e)

    log.info("Transformed %d courses (out of %d fetched)", len(courses), len(raw_courses))

    sync_courses_db(courses, DB_PATH)


if __name__ == "__main__":
    main()
