"""
TaskFlow Pro - Database Initialization
Creates all tables with proper schema, relationships, and indexes.
"""

import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "taskflow.db")


def get_connection():
    """Get a database connection with WAL mode for better concurrency."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_database():
    """Initialize all database tables."""
    conn = get_connection()
    cursor = conn.cursor()

    # ── departments ──────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS departments (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL UNIQUE,
            description TEXT,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
            is_active   INTEGER DEFAULT 1
        )
    """)

    # ── users ────────────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            username        TEXT NOT NULL UNIQUE,
            email           TEXT NOT NULL UNIQUE,
            password_hash   TEXT NOT NULL,
            full_name       TEXT NOT NULL,
            role            TEXT NOT NULL CHECK(role IN ('moderator','agent')),
            department_id   INTEGER REFERENCES departments(id),
            phone           TEXT,
            avatar_url      TEXT,
            is_active       INTEGER DEFAULT 1,
            is_deleted      INTEGER DEFAULT 0,
            last_login      DATETIME,
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            created_by      INTEGER REFERENCES users(id)
        )
    """)

    # ── tasks ────────────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            title           TEXT NOT NULL,
            description     TEXT,
            status          TEXT NOT NULL DEFAULT 'Pending'
                            CHECK(status IN ('Pending','In Progress','Completed','Rejected','On Hold')),
            priority        TEXT NOT NULL DEFAULT 'Medium'
                            CHECK(priority IN ('Low','Medium','High','Critical')),
            assigned_to     INTEGER REFERENCES users(id),
            assigned_by     INTEGER REFERENCES users(id),
            department_id   INTEGER REFERENCES departments(id),
            deadline        DATE,
            estimated_hours REAL,
            actual_hours    REAL,
            tags            TEXT,
            internal_notes  TEXT,
            is_deleted      INTEGER DEFAULT 0,
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            completed_at    DATETIME
        )
    """)

    # ── task_comments ────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS task_comments (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id     INTEGER NOT NULL REFERENCES tasks(id),
            user_id     INTEGER NOT NULL REFERENCES users(id),
            comment     TEXT NOT NULL,
            is_internal INTEGER DEFAULT 0,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ── task_files ───────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS task_files (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id     INTEGER NOT NULL REFERENCES tasks(id),
            user_id     INTEGER NOT NULL REFERENCES users(id),
            filename    TEXT NOT NULL,
            filepath    TEXT NOT NULL,
            filesize    INTEGER,
            mime_type   TEXT,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ── activity_logs ────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS activity_logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER REFERENCES users(id),
            action      TEXT NOT NULL,
            entity_type TEXT,
            entity_id   INTEGER,
            details     TEXT,
            ip_address  TEXT,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ── session_logs ─────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS session_logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(id),
            login_at    DATETIME DEFAULT CURRENT_TIMESTAMP,
            logout_at   DATETIME,
            session_key TEXT,
            ip_address  TEXT
        )
    """)

    # ── announcements ────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS announcements (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT NOT NULL,
            body        TEXT NOT NULL,
            type        TEXT DEFAULT 'info'
                        CHECK(type IN ('info','warning','success','urgent')),
            created_by  INTEGER REFERENCES users(id),
            target_role TEXT DEFAULT 'all',
            is_active   INTEGER DEFAULT 1,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
            expires_at  DATETIME
        )
    """)

    # ── notifications ─────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(id),
            title       TEXT NOT NULL,
            message     TEXT NOT NULL,
            type        TEXT DEFAULT 'info',
            is_read     INTEGER DEFAULT 0,
            task_id     INTEGER REFERENCES tasks(id),
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # ── reports_cache ────────────────────────────────────────────
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reports_cache (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            report_type TEXT NOT NULL,
            params      TEXT,
            data        TEXT,
            created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
            expires_at  DATETIME
        )
    """)

    # ── indexes ──────────────────────────────────────────────────
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_assigned_to  ON tasks(assigned_to)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_status       ON tasks(status)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_deadline     ON tasks(deadline)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_activity_user      ON activity_logs(user_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_notif_user         ON notifications(user_id, is_read)")

    conn.commit()
    conn.close()
    print(f"[DB] Database initialized at: {DB_PATH}")


def seed_initial_data():
    """Seed default departments and admin user."""
    import bcrypt

    conn = get_connection()
    cursor = conn.cursor()

    # Departments
    departments = [
        ("Engineering", "Software & Tech Team"),
        ("Marketing",   "Marketing & Growth"),
        ("Operations",  "Ops & Admin"),
        ("Support",     "Customer Support"),
        ("HR",          "Human Resources"),
    ]
    for name, desc in departments:
        cursor.execute(
            "INSERT OR IGNORE INTO departments(name, description) VALUES(?,?)",
            (name, desc)
        )

    # Default moderator
    cursor.execute("SELECT id FROM users WHERE username='admin'")
    if not cursor.fetchone():
        pw_hash = bcrypt.hashpw(b"Admin@123", bcrypt.gensalt()).decode()
        cursor.execute("""
            INSERT INTO users(username, email, password_hash, full_name, role, department_id)
            VALUES(?, ?, ?, ?, ?, ?)
        """, ("admin", "admin@taskflow.com", pw_hash, "System Administrator", "moderator", 3))

    # Default agent
    cursor.execute("SELECT id FROM users WHERE username='agent1'")
    if not cursor.fetchone():
        pw_hash = bcrypt.hashpw(b"Agent@123", bcrypt.gensalt()).decode()
        cursor.execute("""
            INSERT INTO users(username, email, password_hash, full_name, role, department_id)
            VALUES(?, ?, ?, ?, ?, ?)
        """, ("agent1", "agent1@taskflow.com", pw_hash, "Demo Agent", "agent", 1))

    conn.commit()
    conn.close()
    print("[DB] Seed data inserted.")


if __name__ == "__main__":
    init_database()
    seed_initial_data()
