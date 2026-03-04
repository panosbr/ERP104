import os
import secrets
import string
import sqlite3
from jinja2 import TemplateNotFound
from datetime import datetime, timedelta
import csv
import io
from urllib.parse import urlencode

import base64
import smtplib
from email.message import EmailMessage
from io import BytesIO

import pyotp
import qrcode

from flask import (
    Flask,
    flash,
    make_response,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

# v1.0.x refactor: progressively moving modules out of this file
from biros_erp import APP_NAME as DEFAULT_APP_NAME, APP_VERSION as DEFAULT_APP_VERSION, BUILD_ID as DEFAULT_BUILD_ID
from biros_erp.backlog import register_backlog_blueprint
from biros_erp.db import get_db, register_db, init_db
from biros_erp.security import (
    generate_temp_password,
    is_password_expired,
    password_days_left,
    validate_password,
)
from biros_erp.audit import log_event, build_audit_filters

app = Flask(__name__)

# Attach DB lifecycle hooks (before_request + teardown)
register_db(app)

# Sanity-check templates (helps diagnose 500 errors caused by missing bind-mounted files)
def _template_sanity_check() -> None:
    try:
        import os
        template_root = app.jinja_loader.searchpath[0] if getattr(app, "jinja_loader", None) else None
        if not template_root or not os.path.isdir(template_root):
            app.logger.warning("Templates directory not found (jinja_loader.searchpath=%s).", getattr(app.jinja_loader, "searchpath", None))
            return
        required = [
            "show_customer.html",
            "users_menu.html",
            "settings_profile.html",
            "settings_sessions.html",
            "settings_theme.html",
            "settings_2fa.html",
            "settings_notifications.html",
            "settings_preferences.html",
        ]
        missing = [f for f in required if not os.path.exists(os.path.join(template_root, f))]
        if missing:
            app.logger.error("Missing templates in %s: %s. This is usually caused by a container volume mapping over /app.", template_root, missing)
    except Exception as e:
        app.logger.warning("Template sanity check failed: %s", e)

_template_sanity_check()


def _load_or_create_secret_key() -> str:
    """Return a stable secret key.

    Priority:
    1) FLASK_SECRET_KEY env
    2) Persistent file in DATA_DIR (defaults to /data)

    This makes "Remember me" survive container restarts unless the operator
    intentionally rotates the key.
    """
    env_key = os.environ.get("FLASK_SECRET_KEY")
    if env_key:
        return env_key

    data_dir = os.environ.get("DATA_DIR", "/data")
    try:
        os.makedirs(data_dir, exist_ok=True)
        key_path = os.path.join(data_dir, "flask_secret_key")
        if os.path.exists(key_path):
            with open(key_path, "r", encoding="utf-8") as f:
                k = (f.read() or "").strip()
                if k:
                    return k
        # create new key
        k = secrets.token_hex(32)
        with open(key_path, "w", encoding="utf-8") as f:
            f.write(k)
        try:
            os.chmod(key_path, 0o600)
        except Exception:
            pass
        return k
    except Exception:
        # Fallback: at least start the app.
        return secrets.token_hex(32)


app.secret_key = _load_or_create_secret_key()

# Basic security defaults (can be overridden via env)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax")
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"

SESSION_TIMEOUT_MINUTES = int(os.environ.get("SESSION_TIMEOUT_MINUTES", "60"))
SUPER_SESSION_TIMEOUT_MINUTES = int(os.environ.get("SUPER_SESSION_TIMEOUT_MINUTES", "20"))
app.permanent_session_lifetime = timedelta(minutes=SESSION_TIMEOUT_MINUTES)

USER_TYPES = ["super user", "admin", "sales", "delivery"]
 


 


def _client_ip() -> str:
    # If behind a reverse proxy, you can forward X-Forwarded-For.
    xff = request.headers.get("X-Forwarded-For")
    if xff:
        return xff.split(",")[0].strip()
    return request.remote_addr or ""


def _login_debug(stage: str, extra: str = ""):
    if os.environ.get("LOGIN_DEBUG", "0") != "1":
        return
    try:
        data_dir = os.environ.get("DATA_DIR", "/data")
        os.makedirs(data_dir, exist_ok=True)
        path = os.path.join(data_dir, "login_debug.log")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{datetime.utcnow().isoformat(timespec='seconds')} | {stage} | ip={_client_ip()} | path={request.path} | host={request.host} | keys={sorted(list(session.keys()))} | {extra}\n")
    except Exception:
        pass


CRITICAL_ACTIONS = {"reset_db", "user_create", "user_update", "user_delete", "login_failed", "2fa_enabled", "2fa_disabled"}

def send_email(to_addr: str, subject: str, body: str) -> bool:
    host = (os.environ.get("SMTP_HOST") or "").strip()
    if not host:
        return False
    port = int(os.environ.get("SMTP_PORT", "587") or "587")
    user = (os.environ.get("SMTP_USER") or "").strip()
    pw = (os.environ.get("SMTP_PASS") or "").strip()
    use_tls = (os.environ.get("SMTP_TLS", "1") or "1").strip() != "0"
    from_addr = (os.environ.get("SMTP_FROM") or "").strip() or user or "no-reply@example.local"

    msg = EmailMessage()
    msg["From"] = from_addr
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        with smtplib.SMTP(host, port, timeout=10) as s:
            if use_tls:
                s.starttls()
            if user and pw:
                s.login(user, pw)
            s.send_message(msg)
        return True
    except Exception as e:
        try:
            print("SMTP send failed:", e)
        except Exception:
            pass
        return False

# NOTE: audit logging moved to biros_erp.audit.log_event


# ----------------------------
# Auth + Roles
# ----------------------------

# Public endpoints (no auth required). Note: browsers often request /favicon.ico
# automatically; if we protect it, it can break multi-step login flows.
PUBLIC_PATHS = {"/login", "/login/password", "/login/otp", "/favicon.ico"}  # logout is POST

def _safe_next(next_url: str) -> str:
    """Allow only safe relative paths and avoid redirecting back into login flow."""
    try:
        if not next_url:
            return url_for("system.home")
        # Only allow local paths
        if not str(next_url).startswith("/"):
            return url_for("system.home")
        # Avoid redirect loops into login pages
        if next_url.startswith("/login"):
            return url_for("system.home")
        return next_url
    except Exception:
        return url_for("system.home")


def current_user():
    """Returns dict with current user or None."""
    if "user_id" not in session:
        return None
    return {
        "id": session.get("user_id"),
        "user_type": session.get("user_type"),
        "username": session.get("username"),
        "full_name": session.get("full_name"),
    }


def is_super() -> bool:
    return (session.get("user_type") or "") == "super user"


# v1.0.0: System Backlog (full: status, version, priority)
app.register_blueprint(
    register_backlog_blueprint(get_db=get_db, is_super=is_super)
)


def is_admin() -> bool:
    return (session.get("user_type") or "") == "admin"


def is_sales_or_delivery() -> bool:
    return (session.get("user_type") or "") in {"sales", "delivery"}


def can_access(path: str) -> bool:
    """Centralized access policy."""
    # Super user: full access.
    if is_super():
        return True

    # Security area: only super users.
    if path.startswith("/security"):
        return False

    # Users management under Settings: only super users.
    # (Safety net in case a route is accidentally placed under /settings/users)
    if path.startswith("/settings/users"):
        return False

    # Personal settings: available to all authenticated users.
    if path.startswith("/settings"):
        return True

    # Admin: everything except Security (handled above).
    if is_admin():
        return True

    # Sales / Delivery: Customers + home + personal settings.
    if is_sales_or_delivery():
        if path == "/" or path.startswith("/customers") or path.startswith("/settings"):
            return True
        return False

    # Unknown role => deny.
    return False


@app.before_request
def _auth_guard():
    # Allow static files
    if request.path.startswith("/static/"):
        return None

    # Allow login page
    if request.path in PUBLIC_PATHS:
        return None

    # Allow logout endpoint
    if request.path == "/logout":
        return None

    # Require session for everything else
    if "user_id" not in session:
        _login_debug("guard_no_user", f"redirect=/login next={request.path}")
        return redirect(url_for("login", next=request.path))

    # Session must match an existing user (important when DB is reset but browser
    # still has an old cookie).
    try:
        db = get_db()
        exists = db.execute("SELECT 1 FROM users WHERE id = ?", (session.get("user_id"),)).fetchone()
        if not exists:
            # Do NOT clear the whole session here; keep cookie/session continuity
            return redirect(url_for("login", next=request.path))
    except Exception:
        # If DB is unavailable for any reason, fail closed.
        session.clear()
        return redirect(url_for("login", next=request.path))


    # Force password change (password expired policy)
    if session.get("force_password_change"):
        allowed = {"/settings/profile", "/logout"}
        if request.path not in allowed and not request.path.startswith("/static/"):
            return redirect(url_for("settings_profile", next=request.path))

    # Session timeout (idle)
    last_seen = session.get("last_seen")
    try:
        if last_seen:
            last_dt = datetime.fromisoformat(last_seen)
            timeout_minutes = SUPER_SESSION_TIMEOUT_MINUTES if is_super() else SESSION_TIMEOUT_MINUTES
            if datetime.utcnow() - last_dt > timedelta(minutes=timeout_minutes):
                username = session.get("username") or ""
                # Do NOT clear the whole session here; keep cookie/session continuity
                flash("Έληξε η συνεδρία (λόγω αδράνειας). Κάνε ξανά login.", "error")
                # Log after clearing session with attempted username
                try:
                    db = get_db()
                    db.execute(
                        """
                        INSERT INTO audit_log (ts, actor_username, action, target, success, ip, details)
                        VALUES (?,?,?,?,?,?,?)
                        """,
                        (
                            datetime.utcnow().isoformat(timespec="seconds"),
                            username,
                            "session_expired",
                            request.path,
                            1,
                            _client_ip(),
                            "Auto-logout λόγω timeout",
                        ),
                    )
                    db.commit()
                except Exception:
                    pass
                return redirect(url_for("auth.login"))
    except Exception:
        # If parsing fails, reset timer.
        pass

    # Refresh idle timer
    session["last_seen"] = datetime.utcnow().isoformat(timespec="seconds")


    # Υποχρεωτικό 2FA: αφού γίνει το πρώτο login, ο χρήστης πρέπει να το ενεργοποιήσει πριν συνεχίσει
    try:
        if "totp_enabled" not in session:
            db = get_db()
            row = db.execute("SELECT totp_enabled, totp_secret, password_changed_at FROM users WHERE id=?", (session.get("user_id"),)).fetchone()
            if row:
                session["totp_enabled"] = int(row["totp_enabled"] or 0) if (row["totp_secret"] or "") else 0

        needs_2fa = int(session.get("totp_enabled") or 0) != 1
        if needs_2fa:
            if request.path not in ["/settings/2fa", "/logout"]:
                return redirect(url_for("settings_2fa", next=request.path))
    except Exception:
        pass

    # Enforce role-based access
    if not can_access(request.path):
        flash("Δεν έχεις δικαίωμα πρόσβασης σε αυτή τη σελίδα.", "error")
        log_event("access_denied", target=request.path, details="Denied by role policy", success=False)
        if is_sales_or_delivery():
            return redirect(url_for("customers.customers_menu"))
        return redirect(url_for("system.home"))

    return None


@app.context_processor
def inject_user():
    days_left = None
    try:
        if session.get("user_id"):
            db = get_db()
            row = db.execute("SELECT password_changed_at FROM users WHERE id=?", (session.get("user_id"),)).fetchone()
            if row:
                days_left = password_days_left(row["password_changed_at"])
    except Exception:
        days_left = None

    return {
        "current_user": current_user(),
        "is_super": is_super(),
        "is_admin": is_admin(),
        "is_sales_or_delivery": is_sales_or_delivery(),
        "user_theme": (session.get("theme") or "system"),
        "app_name": os.getenv("APP_NAME") or DEFAULT_APP_NAME,
        "app_version": (os.getenv("APP_VERSION") or DEFAULT_APP_VERSION).lstrip("vV"),
        "build_id": os.getenv("BUILD_ID") or DEFAULT_BUILD_ID,
        "server_time_utc": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        "password_days_left": days_left,
        "password_warn_days": int(os.environ.get("PASSWORD_WARN_DAYS", "10")),
    }


# ----------------------------
# Login / Logout
# ----------------------------


# ----------------------------
# Route blueprints (v1.0.4)
# ----------------------------
from routes import register_blueprints

register_blueprints(app)

# Backlog module (kept as its own blueprint for now)
app.register_blueprint(register_backlog_blueprint(get_db=get_db, is_super=is_super))

if __name__ == "__main__":
    # Flask dev server. In Docker/Synology this is the container entrypoint.
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
