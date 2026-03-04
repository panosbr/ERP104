from __future__ import annotations


def apply(conn) -> None:
    cols = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}

    # Add user preference / metadata columns (idempotent)
    if "theme" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN theme TEXT NOT NULL DEFAULT 'system'")
    if "email" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN email TEXT")
    if "phone" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN phone TEXT")
    if "totp_secret" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN totp_secret TEXT")
    if "totp_enabled" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN totp_enabled INTEGER NOT NULL DEFAULT 0")
    if "notify_critical_email" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN notify_critical_email INTEGER NOT NULL DEFAULT 1")
    if "page_size" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN page_size INTEGER NOT NULL DEFAULT 25")
    if "remember_default" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN remember_default INTEGER NOT NULL DEFAULT 0")
    if "password_changed_at" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN password_changed_at TEXT")
    if "must_change_password" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0")
    if "temp_password_issued_at" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN temp_password_issued_at TEXT")
