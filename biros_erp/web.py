from __future__ import annotations

import os
import re
import smtplib
from email.message import EmailMessage
from typing import Any, Dict, Optional

from flask import flash, redirect, request, session, url_for


def client_ip() -> str:
    # Respect reverse proxies if configured.
    hdr = request.headers.get("X-Forwarded-For", "")
    if hdr:
        return (hdr.split(",")[0] or "").strip() or (request.remote_addr or "")
    return request.remote_addr or ""


def safe_next(default_endpoint: str = "system.home") -> str:
    """Return a safe redirect target.

    Uses request args 'next' when present, but only allows relative URLs.
    """
    nxt = request.args.get("next") or ""
    if nxt and isinstance(nxt, str) and nxt.startswith("/") and not nxt.startswith("//"):
        return nxt
    return url_for(default_endpoint)


def send_email(*, to_addr: str, subject: str, body: str) -> bool:
    """Best-effort email sender (SMTP). Returns True on success."""
    host = os.environ.get("SMTP_HOST", "")
    if not host:
        return False
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER", "")
    password = os.environ.get("SMTP_PASSWORD", "")
    from_addr = os.environ.get("SMTP_FROM", user or "no-reply@example.com")

    msg = EmailMessage()
    msg["From"] = from_addr
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            smtp.ehlo()
            if os.environ.get("SMTP_STARTTLS", "1") == "1":
                smtp.starttls()
                smtp.ehlo()
            if user and password:
                smtp.login(user, password)
            smtp.send_message(msg)
        return True
    except Exception:
        return False


def current_user(db) -> Optional[Dict[str, Any]]:
    uid = session.get("user_id")
    if not uid:
        return None
    try:
        row = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        return dict(row) if row else None
    except Exception:
        return None


def is_super(user: Optional[Dict[str, Any]]) -> bool:
    return bool(user and user.get("user_type") == "super")


def is_admin(user: Optional[Dict[str, Any]]) -> bool:
    return bool(user and user.get("user_type") == "admin")


def is_sales_or_delivery(user: Optional[Dict[str, Any]]) -> bool:
    return bool(user and user.get("user_type") in ("sales", "delivery"))


def can_access(*, user: Optional[Dict[str, Any]], path: str) -> bool:
    """Role-based access for URL paths."""
    if not user:
        return False
    if is_super(user):
        return True

    # Admin: everything except user management.
    if is_admin(user):
        if path.startswith("/security/users"):
            return False
        return True

    # Sales / delivery: allow home + customers + settings.
    if is_sales_or_delivery(user):
        if path == "/" or path.startswith("/customers") or path.startswith("/settings"):
            return True
        return False

    return False


def ensure_logged_in(db):
    """Redirect to login if missing session."""
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    # Make sure user exists
    u = current_user(db)
    if not u:
        session.clear()
        return redirect(url_for("auth.login"))
    return None


def enforce_2fa(*, user: Optional[Dict[str, Any]], allowed_paths: Optional[list[str]] = None):
    """If 2FA is enabled, require OTP step for this session."""
    if allowed_paths is None:
        allowed_paths = ["/login", "/login/password", "/login/otp", "/logout", "/static"]

    p = request.path or ""
    if any(p == ap or p.startswith(ap + "/") for ap in allowed_paths):
        return None

    if not user:
        return None

    if user.get("totp_enabled"):
        if not session.get("otp_ok"):
            return redirect(url_for("auth.login_otp"))
    return None


def template_missing_response(template_name: str):
    flash(f"Λείπει το template: {template_name}. Έλεγξε ότι το image χτίστηκε σωστά και δεν έχεις mount πάνω από /app.", "danger")
    return redirect(url_for("system.home"))

""" 
Note: template_missing_response is used as a last-resort fallback to avoid 500s.
"""
