import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

from config import DB_PATH


@contextmanager
def get_connection(db_path=None):
    path = db_path or DB_PATH
    connection = sqlite3.connect(str(path), timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(db_path=None):
    with get_connection(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                suggested_category TEXT,
                similarity_score REAL,
                severity INTEGER NOT NULL CHECK(severity BETWEEN 1 AND 5),
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                location_label TEXT NOT NULL,
                image_path TEXT,
                status TEXT NOT NULL DEFAULT 'Unverified',
                duplicate_candidate_id INTEGER,
                duplicate_similarity REAL,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(duplicate_candidate_id) REFERENCES reports(id)
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_reports_status ON reports(status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_reports_category ON reports(category)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_reports_created ON reports(created_at)")


def utc_now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def insert_report(data: dict[str, Any], db_path=None) -> int:
    now = utc_now()
    fields = (
        "description", "category", "suggested_category", "similarity_score",
        "severity", "latitude", "longitude", "location_label", "image_path",
        "status", "duplicate_candidate_id", "duplicate_similarity", "is_demo",
    )
    values = [data.get(field) for field in fields]
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            f"INSERT INTO reports ({', '.join(fields)}, created_at, updated_at) "
            f"VALUES ({', '.join(['?'] * (len(fields) + 2))})",
            values + [now, now],
        )
        return int(cursor.lastrowid)


def get_reports(db_path=None, include_resolved=True):
    query = "SELECT * FROM reports"
    params = []
    if not include_resolved:
        query += " WHERE status != ?"
        params.append("Resolved")
    query += " ORDER BY created_at DESC, id DESC"
    with get_connection(db_path) as conn:
        return [dict(row) for row in conn.execute(query, params).fetchall()]


def get_report(report_id: int, db_path=None):
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM reports WHERE id = ?", (int(report_id),)).fetchone()
        return dict(row) if row else None


def update_report_status(report_id: int, status: str, db_path=None):
    if status not in ("Unverified", "Reviewed", "Resolved"):
        raise ValueError("Invalid report status")
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "UPDATE reports SET status = ?, updated_at = ? WHERE id = ?",
            (status, utc_now(), int(report_id)),
        )
        return cursor.rowcount > 0


def count_reports(db_path=None):
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM reports").fetchone()
        return int(row["n"])


def demo_data_exists(db_path=None):
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM reports WHERE is_demo = 1").fetchone()
        return int(row["n"]) > 0
