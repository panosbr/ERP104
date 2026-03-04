from __future__ import annotations

import importlib
from datetime import datetime
from typing import List, Tuple

from .version import APP_VERSION


MIGRATIONS: List[Tuple[int, str]] = [
    (1, "biros_erp.migrations.0001_schema_version"),
    (2, "biros_erp.migrations.0002_users_columns"),
    (3, "biros_erp.migrations.0003_backlog_seed"),
]


def _get_version(conn) -> int:
    try:
        row = conn.execute("SELECT version FROM schema_version WHERE id=1").fetchone()
        return int(row[0]) if row else 0
    except Exception:
        return 0


def _set_version(conn, version: int) -> None:
    conn.execute(
        "UPDATE schema_version SET version=?, applied_at=?, app_version=? WHERE id=1",
        (version, datetime.utcnow().isoformat(timespec="seconds"), APP_VERSION),
    )


def run_migrations(conn) -> None:
    """Apply migrations in order.

    Safe to call on every request.
    """
    # Ensure schema_version exists (migration 1 will also do it).
    # If schema_version is missing, current version is treated as 0.
    current = _get_version(conn)
    for version, mod_name in MIGRATIONS:
        if version <= current:
            continue
        mod = importlib.import_module(mod_name)
        mod.apply(conn)
        # schema_version may have been created by migration 1
        try:
            _set_version(conn, version)
        except Exception:
            # If we cannot set version, keep going but don't crash app.
            pass
    conn.commit()
