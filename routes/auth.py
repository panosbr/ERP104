from __future__ import annotations

from datetime import datetime, timedelta

from flask import Blueprint, flash, redirect, render_template, request, session, url_for, current_app
from werkzeug.security import check_password_hash

from biros_erp.db import get_db, init_db
from biros_erp.security import is_password_expired
from biros_erp.audit import log_event
from biros_erp.web import safe_next, client_ip

bp_auth = Blueprint("auth", __name__)


def _login_debug(step: str) -> None:
    try:
        current_app.logger.info("LOGIN_FLOW %s ip=%s user_id=%s", step, client_ip(), session.get("user_id"))
    except Exception:
        pass

@bp_auth.route("/login")
def login():
        _login_debug("step1_enter")
        """
        Step 1/3: username
        """
        # Starting a new login flow clears any pending 2FA state
        for k in ["pending_2fa_user_id", "pending_2fa_remember", "pending_2fa_next", "pending_2fa_username", "pending_force_password_change", "pending_force_password_reason"]:
            session.pop(k, None)

        username = ""
        if request.method == "POST":
            username = (request.form.get("username") or "").strip()
            next_url = safe_next(request.form.get("next") or url_for("system.home"))

            if not username:
                flash("Συμπλήρωσε username.", "error")
                return render_template("login_username.html", page_title="Login", next=next_url, username=username)

            # Store username temporarily for step 2
            session["pending_login_username"] = username
            session["pending_login_next"] = next_url
            return redirect(url_for("auth.login_password"))

        next_url = safe_next(request.args.get("next") or url_for("system.home"))
        username = session.get("pending_login_username", "")
        return render_template("login_username.html", page_title="Login", next=next_url, username=username)


@bp_auth.route("/login/password", methods=["GET","POST"])
def login_password():
        _login_debug("step2_enter")
        """
        Step 2/3: password
        """
        username = (session.get("pending_login_username") or "").strip()
        next_url = safe_next(session.get("pending_login_next") or (request.args.get("next") or url_for("system.home")))
        if not username:
            return redirect(url_for("login", next=next_url))

        if request.method == "POST":
            password = request.form.get("password") or ""
            remember = (request.form.get("remember") == "on")

            if not password:
                flash("Συμπλήρωσε κωδικό.", "error")
                return render_template("login_password.html", page_title="Login", next=next_url, username=username)

            db = get_db()
            user = db.execute(
                "SELECT id, user_type, username, password_hash, full_name, theme, email, phone, totp_enabled, totp_secret, remember_default, password_changed_at, must_change_password "
                "FROM users WHERE username=?",
                (username,),
            ).fetchone()

            if user is None or not check_password_hash(user["password_hash"], password):
                # Audit: login failed (do not reveal which part was wrong)
                try:
                    db.execute(
                        """
                        INSERT INTO audit_log (ts, actor_username, action, target, success, ip, details)
                        VALUES (?,?,?,?,?,?,?)
                        """,
                        (
                            datetime.utcnow().isoformat(timespec="seconds"),
                            username,
                            "login_failed",
                            "login",
                            0,
                            _client_ip(),
                            "Invalid credentials",
                        ),
                    )
                    db.commit()
                except Exception:
                    pass
                flash("Λάθος username ή κωδικός.", "error")
                return render_template("login_password.html", page_title="Login", next=next_url, username=username)

            # Remember-me: if checkbox not selected, fall back to user's default preference
            if not remember:
                try:
                    remember = bool(user["remember_default"])
                except Exception:
                    pass

            # Clear pending step-1 data now that we validated password
            session.pop("pending_login_username", None)
            session.pop("pending_login_next", None)


            expired = False
            try:
                expired = is_password_expired(user["password_changed_at"] if "password_changed_at" in user.keys() else None)
            except Exception:
                expired = False

            must_change = False
            try:
                must_change = bool(int(user["must_change_password"] or 0))
            except Exception:
                must_change = False

            session["pending_force_password_change"] = bool(expired or must_change)
            session["pending_force_password_reason"] = "expired" if expired else ("reset" if must_change else "")

            # If user has 2FA enabled -> go to step 3
            try:
                if int(user["totp_enabled"] or 0) == 1 and (user["totp_secret"] or ""):
                    session["pending_2fa_user_id"] = user["id"]
                    session["pending_2fa_username"] = user["username"]
                    session["pending_2fa_remember"] = bool(remember)
                    session["pending_2fa_next"] = next_url
                    return redirect(url_for("auth.login_otp"))
            except Exception:
                pass

            # No 2FA enabled -> finalize login here
            session.clear()
            session["user_id"] = user["id"]
            session["user_type"] = user["user_type"]
            session["username"] = user["username"]
            session["full_name"] = user["full_name"]
            session["theme"] = user["theme"] if "theme" in user.keys() else "system"
            session["email"] = user["email"] if "email" in user.keys() else ""
            session["phone"] = user["phone"] if "phone" in user.keys() else ""
            session["last_seen"] = datetime.utcnow().isoformat(timespec="seconds")

            # Session lifetime
            session.permanent = True
            if remember:
                days = int(os.environ.get("REMEMBER_DAYS", "30"))
                app.permanent_session_lifetime = timedelta(days=days)
            else:
                minutes = SUPER_SESSION_TIMEOUT_MINUTES if user["user_type"] == "super user" else SESSION_TIMEOUT_MINUTES
                app.permanent_session_lifetime = timedelta(minutes=minutes)

            # Enforce password change first (expired policy or admin reset)
            need_pw_change = bool(expired or must_change)
            if need_pw_change:
                session["force_password_change"] = True
                if must_change and not expired:
                    flash("Ο κωδικός σου έγινε reset. Πρέπει να ορίσεις νέο κωδικό τώρα.", "error")
                else:
                    flash("Ο κωδικός σου έχει λήξει (2 μήνες). Πρέπει να ορίσεις νέο κωδικό.", "error")
                _login_debug("step2_force_pw_change", f"redirect=/settings/profile next={next_url}")
                return redirect(url_for("settings_profile", next=next_url))

            # Mandatory 2FA setup: if the user does not have 2FA configured, redirect to setup
            try:
                if int(user["totp_enabled"] or 0) != 1 or not (user["totp_secret"] or ""):
                    session["force_2fa"] = True
                    session["totp_enabled"] = 0
                    _login_debug("step2_force2fa", f"redirect=/settings/2fa next={next_url}")
                    return redirect(url_for("settings_2fa", next=next_url))
                else:
                    session["force_2fa"] = False
                    session["totp_enabled"] = 1
            except Exception:
                pass

            _login_debug("step2_success", f"redirect={next_url or url_for('system.home')}")
            log_event("login", target="login", details="Login success", success=True)
            return redirect(next_url or url_for("system.home"))

        return render_template("login_password.html", page_title="Login", next=next_url, username=username)


@bp_auth.route("/login/otp", methods=["GET","POST"])
def login_otp():
        _login_debug("step3_enter")
        # second step for super users with 2FA
        pending_id = session.get("pending_2fa_user_id")
        if not pending_id:
            _login_debug("step3_no_pending")
            return redirect(url_for("auth.login"))

        db = get_db()
        user = db.execute(
            "SELECT id, user_type, username, full_name, theme, email, phone, totp_enabled, totp_secret, password_changed_at, must_change_password FROM users WHERE id=?",
            (pending_id,),
        ).fetchone()

        if (not user) or int(user["totp_enabled"] or 0) != 1 or not (user["totp_secret"] or ""):
            session.pop("pending_2fa_user_id", None)
            return redirect(url_for("auth.login"))

        if request.method == "POST":
            otp = (request.form.get("otp") or "").strip().replace(" ", "")
            totp = pyotp.TOTP(user["totp_secret"])
            if totp.verify(otp, valid_window=1):
                remember = bool(session.pop("pending_2fa_remember", False))
                next_url = safe_next(session.pop("pending_2fa_next", url_for("system.home")))
                need_pw_change = bool(session.pop("pending_force_password_change", False))
                pw_reason = (session.pop("pending_force_password_reason", "") or "")
                session.pop("pending_2fa_user_id", None)
                session.pop("pending_2fa_username", None)

                # Do NOT clear the whole session here; keep cookie/session continuity
                for k in ["user_id","user_type","username","full_name","theme","email","phone","totp_enabled","force_2fa","last_seen"]:
                    session.pop(k, None)

                session["user_id"] = user["id"]
                session["user_type"] = user["user_type"]
                session["username"] = user["username"]
                session["full_name"] = user["full_name"]
                session["theme"] = user["theme"] if "theme" in user.keys() else "system"
                session["email"] = user["email"] if "email" in user.keys() else ""
                session["phone"] = user["phone"] if "phone" in user.keys() else ""
                session["last_seen"] = datetime.utcnow().isoformat(timespec="seconds")
                # Mark 2FA as satisfied (prevents redirect to setup)
                session["totp_enabled"] = 1
                session["force_2fa"] = False

                if remember:
                    days = int(os.environ.get("REMEMBER_DAYS", "30"))
                    app.permanent_session_lifetime = timedelta(days=days)
                    session.permanent = True
                else:
                    app.permanent_session_lifetime = timedelta(minutes=SUPER_SESSION_TIMEOUT_MINUTES if user["user_type"] == "super user" else SESSION_TIMEOUT_MINUTES)
                    session.permanent = True

                if need_pw_change:
                    session["force_password_change"] = True
                    if pw_reason == "reset":
                        flash("Ο κωδικός σου έγινε reset. Πρέπει να ορίσεις νέο κωδικό τώρα.", "error")
                    else:
                        flash("Ο κωδικός σου έχει λήξει (2 μήνες). Πρέπει να ορίσεις νέο κωδικό.", "error")
                    _login_debug("step3_force_pw_change", f"redirect=/settings/profile next={next_url}")
                    return redirect(url_for("settings_profile", next=next_url))

                _login_debug("step3_success", f"redirect={next_url} remember={remember}")
                log_event("login", target="login", details="Login success (2FA)", success=True)
                return redirect(next_url)

            _login_debug("step3_fail", "otp_invalid")
            log_event("login_failed", target="login", details="OTP invalid", success=False)
            flash("Λάθος κωδικός OTP.", "error")

        return render_template("login_otp.html", page_title="2FA", username=session.get("pending_2fa_username",""))


@bp_auth.route("/logout")
def logout():
        log_event("logout", target="logout", details="User logout", success=True)
        session.clear()
        return redirect(url_for("auth.login"))


    # ----------------------------
    # Audit Log (View)
    # ----------------------------
