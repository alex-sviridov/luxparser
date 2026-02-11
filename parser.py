# -*- coding: utf-8 -*-

"""## Config and variables"""

import requests, urllib
from bs4 import BeautifulSoup
import sqlite3
import os
from datetime import datetime
from dotenv import load_dotenv

languages = {
    "French": "https://myinl.inll.lu/language/french-27",
    "Luxembourgish": "https://myinl.inll.lu/language/luxembourgish-85",
    "English": "https://myinl.inll.lu/language/english-1"
}
base_url = "https://myinl.inll.lu/"
DB_PATH = os.environ.get("TELEGRAM_BOT_TOKEN")

"""## Helper functions"""

def tourl(url):
    return urllib.parse.urljoin(base_url, url)

def parse_page_table(url):
    try:
        response = requests.get(tourl(url))
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')

        table = soup.find('table', class_='languageTable')

        if table:
            rows = table.find('tbody').find_all('tr')
            return rows
        else:
            print(f"No table with class 'languageTable' found on {url}")
            return []

    except requests.exceptions.RequestException as e:
        print(f"Error fetching {url}: {e}")
        return []
    except Exception as e:
        print(f"An unexpected error occurred for {url}: {e}")
        return []

def get_course_types():
    """Get all the course types from main language pages"""
    course_types = []
    for lang in languages:
        url = languages[lang]
        for row in parse_page_table(url):
            cols = row.find_all('td')
            if len(cols) >= 4:
                link_tag = cols[3].find('a')
                course = {
                    "language": lang,
                    "level": cols[0].text.strip(),
                    "type": cols[1].text.strip(),
                    "name": cols[2].text.strip(),
                    "url": link_tag.get('href') if link_tag else None
                }
                course_types.append(course)
            else:
                print("Row has fewer than 4 columns.")
    return course_types

def get_courses(course_types):
    """Get filtered courses from course type pages"""
    courses = []
    for course_type in course_types:
        print(f"Getting {course_type['url']}")
        for row in parse_page_table(course_type['url']):
            cols = row.find_all('td')
            if len(cols) >= 6:
                course = {
                    "language": course_type['language'],
                    "level": course_type['level'],
                    "name": course_type['name'],
                    "type": course_type['type'],
                    "location": cols[0].text.strip(),
                    "schedule": " ".join(cols[1].text.split()),
                    "price": cols[-3].text.strip(),
                    "state": cols[-1].text.strip(),
                    "url": tourl(course_type['url'])
                }
                courses.append(course)
    return courses

def write_courses_db(courses, db_path):
    """Write courses to SQLite database, updating only rows where state changed"""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Create table if it doesn't exist
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            language TEXT,
            level TEXT,
            name TEXT,
            type TEXT,
            location TEXT,
            schedule TEXT,
            price TEXT,
            state TEXT,
            url TEXT,
            updated_at TEXT
        )
    ''')

    now = datetime.now().isoformat()
    inserted = 0
    updated = 0

    for course in courses:
        # Look up existing row by composite key
        cursor.execute('''
            SELECT id, state FROM courses
            WHERE language = ? AND level = ? AND name = ? AND type = ?
              AND location = ? AND schedule = ?
        ''', (
            course['language'],
            course['level'],
            course['name'],
            course['type'],
            course['location'],
            course['schedule'],
        ))
        row = cursor.fetchone()

        if row is None:
            # New course — insert
            cursor.execute('''
                INSERT INTO courses (language, level, name, type, location, schedule, price, state, url, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                course['language'],
                course['level'],
                course['name'],
                course['type'],
                course['location'],
                course['schedule'],
                course['price'],
                course['state'],
                course['url'],
                now,
            ))
            inserted += 1
        elif row[1] != course['state']:
            # State changed — update state and updated_at
            print(f"Course state changed: [{row[0]}] {course['language']} - {course['level']} - {course['name']} - {course['type']} - {course['location']} - {course['schedule']}: {row[1]} > {course['state']}")
            cursor.execute('''
                UPDATE courses SET state = ?, updated_at = ?
                WHERE id = ?
            ''', (course['state'], now, row[0]))
            updated += 1

    conn.commit()
    conn.close()

    print(f"Done: {inserted} inserted, {updated} updated (state changed), "
          f"{len(courses) - inserted - updated} unchanged")

def main():
    load_dotenv()
    
    # Get course types from language pages
    course_types = get_course_types()
    print(f"Found {len(course_types)} course types")

    # Get detailed courses from each course type page
    courses = get_courses(course_types)
    print(f"Found {len(courses)} courses")

    # Write to database
    write_courses_db(courses, os.environ.get("DB_PATH"))

if __name__ == "__main__":
    main()