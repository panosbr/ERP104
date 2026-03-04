from __future__ import annotations

from datetime import datetime


def apply(conn) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_version (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            version INTEGER NOT NULL,
            applied_at TEXT NOT NULL,
            app_version TEXT NOT NULL
        )
        """
    )
    # Ensure single row
    row = conn.execute("SELECT version FROM schema_version WHERE id=1").fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO schema_version (id, version, applied_at, app_version) VALUES (1, 0, ?, '')",
            (datetime.utcnow().isoformat(timespec="seconds"),),
        )
