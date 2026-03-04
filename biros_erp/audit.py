"""Audit logging helpers.

Canonical refactor: move audit logging code out of app.py.

This module is intentionally "best-effort": audit failures must never break
the main application flow.
"""

from __future__ import annotations

from datetime import datetime
from datetime import timedelta
from typing import Any

from flask import request, session

from .db import get_db


def client_ip() -> str:
    """Best-effort client IP (supports X-Forwarded-For if present)."""
    try:
        xff = request.headers.get("X-Forwarded-For")
        if xff:
            return xff.split(",")[0].strip()
        return request.remote_addr or ""
    except Exception:
        return ""


def log_event(action: str, target: str = "", details: str = "", success: bool = True) -> None:
    """Writes an audit entry (best-effort)."""
    try:
        db = get_db()
        db.execute(
            """
            INSERT INTO audit_log (ts, actor_user_id, actor_username, actor_user_type, action, target, success, ip, details)
            VALUES (?,?,?,?,?,?,?,?,?)
            """,
            (
                datetime.utcnow().isoformat(timespec="seconds"),
                session.get("user_id"),
                session.get("username"),
                session.get("user_type"),
                action,
                target,
                1 if success else 0,
                client_ip(),
                details,
            ),
        )
        db.commit()
    except Exception:
        return


def _parse_ymd(date_str: str | None):
    """Parse YYYY-MM-DD to datetime (UTC) or None."""
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d")
    except Exception:
        return None


def build_audit_filters(args) -> tuple[str, list[Any]]:
    """Build WHERE clause and params for audit log filters.

    Kept compatible with the existing UI parameters:
    - username, action, success, q, date_from, date_to
    """
    where: list[str] = []
    params: list[Any] = []

    username = (args.get("username") or "").strip()
    action = (args.get("action") or "").strip()
    success = (args.get("success") or "").strip()  # '', '1', '0'
    q = (args.get("q") or "").strip()
    date_from = _parse_ymd(args.get("date_from"))
    date_to = _parse_ymd(args.get("date_to"))

    if username:
        where.append("actor_username = ?")
        params.append(username)
    if action:
        where.append("action = ?")
        params.append(action)
    if success in {"0", "1"}:
        where.append("success = ?")
        params.append(int(success))
    if q:
        where.append("(target LIKE ? OR details LIKE ?)")
        like = f"%{q}%"
        params.extend([like, like])
    if date_from:
        where.append("ts >= ?")
        params.append(date_from.strftime("%Y-%m-%dT00:00:00"))
    if date_to:
        end = date_to + timedelta(days=1)
        where.append("ts < ?")
        params.append(end.strftime("%Y-%m-%dT00:00:00"))

    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    return where_sql, params
