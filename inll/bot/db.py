# -*- coding: utf-8 -*-

import sqlite3

from bot.config import DB_PATH, setup_logging

# Change this to match your actual database column for availability
STATUS_FILTER = "state LIKE '%register%'"

def _execute_query(query: str, params: tuple = (), as_dict: bool = False):
    """Internal helper for SELECT statements."""
    conn = sqlite3.connect(DB_PATH)
    if as_dict:
        conn.row_factory = sqlite3.Row
    try:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [dict(row) if as_dict else row[0] for row in rows]
    finally:
        conn.close()

def _execute_write(query: str, params: tuple = ()):
    """Internal helper for INSERT/DELETE statements."""
    conn = sqlite3.connect(DB_PATH)
    try:
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()
    finally:
        conn.close()

def init_db():
    """Create all tables if they don't exist."""
    conn = sqlite3.connect(DB_PATH)
    try:
        cursor = conn.cursor()
        cursor.execute("""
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
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS subscriptions (
                user_id INTEGER,
                course_id TEXT,
                PRIMARY KEY (user_id, course_id)
            )
        """)
        conn.commit()
    finally:
        conn.close()

# Initialize on module load
init_db()

def _build_where(base_query: str, conditions: list, show_unavailable: bool):
    """Appends availability filter and ORDER BY clause dynamically."""
    if not show_unavailable:
        conditions.append(STATUS_FILTER)

    where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""

    # Improved order_col extraction
    if "DISTINCT" in base_query:
        order_col = base_query.split("DISTINCT")[-1].split("FROM")[0].strip()
    else:
        order_col = "name"

    return f"{base_query} {where_clause} ORDER BY {order_col}"

# --- Subscription API ---

def add_subscription(userid: int, courseid: str):
    """Adds a subscription (Ignore if already exists)."""
    _execute_write(
        "INSERT OR IGNORE INTO subscriptions (user_id, course_id) VALUES (?, ?)",
        (userid, courseid)
    )

def remove_subscription(userid: int, courseid: str):
    """Removes a subscription."""
    _execute_write(
        "DELETE FROM subscriptions WHERE user_id = ? AND course_id = ?",
        (userid, courseid)
    )

# --- Public API ---

def get_courses_by_filter(language: str, level: str, name: str, location: str = None, show_unavailable: bool = True, userid: int = None) -> list[dict]:
    conds = ["language = ?", "level = ?", "name = ?"]
    params = [language, level, name]
    if location:
        conds.append("location = ?")
        params.append(location)

    # Subquery to check for subscription status
    select_stmt = "SELECT courses.*"
    if userid:
        select_stmt += ", EXISTS(SELECT 1 FROM subscriptions WHERE user_id = ? AND course_id = courses.id) as is_subscribed"
        params.insert(0, int(userid))
    else:
        select_stmt += ", 0 as is_subscribed"

    query = _build_where(f"{select_stmt} FROM courses", conds, show_unavailable)
    return _execute_query(query, tuple(params), as_dict=True)

def get_courses_by_level(language: str, level: str, location: str = None, show_unavailable: bool = True, userid: int = None) -> list[dict]:
    conds = ["language = ?", "level = ?"]
    params = [language, level]
    if location:
        conds.append("location = ?")
        params.append(location)

    select_stmt = "SELECT courses.*"
    if userid:
        select_stmt += ", EXISTS(SELECT 1 FROM subscriptions WHERE user_id = ? AND course_id = courses.id) as is_subscribed"
        params.insert(0, int(userid))
    else:
        select_stmt += ", 0 as is_subscribed"

    query = _build_where(f"{select_stmt} FROM courses", conds, show_unavailable)
    return _execute_query(query, tuple(params), as_dict=True)

def get_pinned_courses(userid: int, show_unavailable: bool = True) -> list[dict]:
    select_stmt = (
        "SELECT courses.*, 1 as is_subscribed FROM courses"
        " INNER JOIN subscriptions ON subscriptions.course_id = courses.id"
        " AND subscriptions.user_id = ?"
    )
    conds = []
    if not show_unavailable:
        conds.append(STATUS_FILTER)
    where_clause = " WHERE " + " AND ".join(conds) if conds else ""
    query = f"{select_stmt}{where_clause} ORDER BY name"
    return _execute_query(query, (userid,), as_dict=True)

def get_distinct_languages(show_unavailable: bool = True) -> list[str]:
    query = _build_where("SELECT DISTINCT language FROM courses", [], show_unavailable)
    return _execute_query(query)

def get_distinct_locations(language: str, show_unavailable: bool = True) -> list[str]:
    query = _build_where("SELECT DISTINCT location FROM courses", ["language = ?"], show_unavailable)
    return _execute_query(query, (language,))

def get_distinct_levels(language: str, location: str = None, show_unavailable: bool = True) -> list[str]:
    conds = ["language = ?"]
    params = [language]
    if location:
        conds.append("location = ?")
        params.append(location)

    query = _build_where("SELECT DISTINCT level FROM courses", conds, show_unavailable)
    return _execute_query(query, tuple(params))

def get_distinct_names(language: str, level: str, location: str = None, show_unavailable: bool = True) -> list[str]:
    conds = ["language = ?", "level = ?"]
    params = [language, level]
    if location:
        conds.append("location = ?")
        params.append(location)

    query = _build_where("SELECT DISTINCT name FROM courses", conds, show_unavailable)
    return _execute_query(query, tuple(params))

# --- Notification API ---

def get_recently_updated_courses(since_iso: str) -> list[dict]:
    """Return available courses updated after the given ISO timestamp."""
    return _execute_query(
        f"SELECT * FROM courses WHERE datetime(updated_at) > datetime(?) AND {STATUS_FILTER} ORDER BY language, level, name",
        (since_iso,),
        as_dict=True
    )

def get_subscribers_for_course(course_id: int) -> list[int]:
    """Return list of user_ids subscribed to the given course."""
    return _execute_query(
        "SELECT user_id FROM subscriptions WHERE course_id = ?",
        (str(course_id),)
    )


if __name__ == "__main__":
    setup_logging()
    init_db()
    print(f"Database initialized at {DB_PATH}")
