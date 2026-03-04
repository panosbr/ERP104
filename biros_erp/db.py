"""Database helpers (SQLite).

Goal (v1.0.x refactor): keep all DB bootstrap/migrations in one place.
Routes can import :func:`get_db` and stay clean.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime

from flask import g
from werkzeug.security import generate_password_hash

from .migrate import run_migrations


def _data_dir() -> str:
    return os.environ.get("DATA_DIR", "/data")


def _db_path() -> str:
    return os.path.join(_data_dir(), "app.db")


def ensure_data_dir() -> None:
    os.makedirs(_data_dir(), exist_ok=True)


def get_db() -> sqlite3.Connection:
    """Get a per-request SQLite connection."""
    if "db" not in g:
        ensure_data_dir()
        g.db = sqlite3.connect(_db_path())
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    """Create tables and run lightweight migrations.

    Must be safe to call on every request.
    """
    db = get_db()

    db.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_type TEXT NOT NULL,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    db.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            actor_user_id INTEGER,
            actor_username TEXT,
            actor_user_type TEXT,
            action TEXT NOT NULL,
            target TEXT,
            success INTEGER NOT NULL,
            ip TEXT,
            details TEXT
        )
        """
    )
    db.commit()

    # Versioned migrations (v1.0.4+)
    try:
        run_migrations(db)
    except Exception:
        # Migration runner must never block app startup.
        pass

    # Legacy lightweight migrations (kept temporarily for safety)
    try:
        cols = {r["name"] for r in db.execute("PRAGMA table_info(users)").fetchall()}

        if "theme" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN theme TEXT NOT NULL DEFAULT 'system'")
        if "email" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN email TEXT")
        if "phone" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN phone TEXT")
        if "totp_secret" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN totp_secret TEXT")
        if "totp_enabled" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN totp_enabled INTEGER NOT NULL DEFAULT 0")
        if "notify_critical_email" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN notify_critical_email INTEGER NOT NULL DEFAULT 0")
        if "page_size" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN page_size INTEGER NOT NULL DEFAULT 20")
        if "remember_default" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN remember_default INTEGER NOT NULL DEFAULT 0")

        if "password_changed_at" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN password_changed_at TEXT")
        # Backfill for existing users
        db.execute(
            "UPDATE users SET password_changed_at = created_at WHERE password_changed_at IS NULL OR password_changed_at = ''"
        )

        if "must_change_password" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0")
        if "temp_password_issued_at" not in cols:
            db.execute("ALTER TABLE users ADD COLUMN temp_password_issued_at TEXT")

        db.commit()
    except Exception:
        # Never break startup due to migrations.
        pass

    # Default super user if empty
    try:
        cur = db.execute("SELECT COUNT(*) AS c FROM users")
        if (cur.fetchone()["c"] or 0) == 0:
            initial_super_password = os.environ.get("INITIAL_SUPER_PASSWORD", "Super@123456")
            now = datetime.utcnow().isoformat(timespec="seconds")
            db.execute(
                "INSERT INTO users (user_type, username, password_hash, full_name, created_at, theme, password_changed_at) VALUES (?,?,?,?,?,?,?)",
                (
                    "super user",
                    "super",
                    generate_password_hash(initial_super_password),
                    "Super User",
                    now,
                    "system",
                    now,
                ),
            )
            db.commit()
    except Exception:
        pass


def register_db(app) -> None:
    """Attach Flask hooks for db lifecycle."""

    @app.teardown_appcontext
    def _close_db(exc):
        close_db(exc)

    @app.before_request
    def _ensure_db():
        init_db()
