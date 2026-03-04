from __future__ import annotations

from datetime import datetime, timedelta

import base64
from io import BytesIO

import pyotp
import qrcode

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from biros_erp.db import get_db, init_db
from biros_erp.audit import log_event
from biros_erp.security import validate_password

bp_settings = Blueprint("settings", __name__, url_prefix="/settings")

@bp_settings.route("")
def settings_menu():
        return render_template("settings.html", active="settings")


@bp_settings.route("/theme", methods=["GET", "POST"])
def settings_theme():
        db = get_db()
        user_id = session.get("user_id")
        if not user_id:
            return redirect(url_for("auth.login"))

        if request.method == "POST":
            theme = (request.form.get("theme") or "system").strip().lower()
            if theme not in {"light", "dark", "system"}:
                flash("Μη έγκυρη επιλογή θέματος.", "error")
                return redirect(url_for("settings.settings_theme"))

            try:
                db.execute("UPDATE users SET theme=? WHERE id=?", (theme, user_id))
                db.commit()
                session["theme"] = theme
                flash("Το θέμα αποθηκεύτηκε.", "success")
                log_event("theme_changed", target=session.get("username") or "", details=f"theme={theme}", success=True)
            except Exception:
                flash("Δεν μπόρεσα να αποθηκεύσω το θέμα.", "error")

            return redirect(url_for("settings.settings_menu"))

        current = session.get("theme") or "system"
        return render_template("settings_theme.html", active="settings", current_theme=current)


@bp_settings.route("/profile", methods=["GET", "POST"])
def settings_profile():
        db = get_db()
        user_id = session.get("user_id")
        if not user_id:
            return redirect(url_for("auth.login"))

        user = db.execute(
            "SELECT id, user_type, username, full_name, email, phone, theme, password_hash FROM users WHERE id=?",
            (user_id,),
        ).fetchone()
        if not user:
            session.clear()
            return redirect(url_for("auth.login"))

        if request.method == "POST":
            new_username = (request.form.get("username") or "").strip()
            full_name = (request.form.get("full_name") or "").strip()
            email = (request.form.get("email") or "").strip()
            phone = (request.form.get("phone") or "").strip()

            current_pw = request.form.get("current_password") or ""
            pw1 = request.form.get("password1") or ""
            pw2 = request.form.get("password2") or ""

            # Basic validation
            if not new_username:
                flash("Το username είναι υποχρεωτικό.", "error")
                return render_template("settings_profile.html", active="settings", user=user)
            if len(new_username) < 3:
                flash("Το username πρέπει να έχει τουλάχιστον 3 χαρακτήρες.", "error")
                return render_template("settings_profile.html", active="settings", user=user)
            if not full_name:
                flash("Το ονοματεπώνυμο είναι υποχρεωτικό.", "error")
                return render_template("settings_profile.html", active="settings", user=user)

            # If changing username or password, require current password
            wants_username_change = new_username != (user["username"] or "")
            wants_password_change = bool(pw1 or pw2)

            if wants_username_change or wants_password_change:
                if not current_pw:
                    flash("Για αλλαγή username ή κωδικού, χρειάζεται ο τωρινός κωδικός.", "error")
                    return render_template("settings_profile.html", active="settings", user=user)

                row = db.execute("SELECT password_hash FROM users WHERE id=?", (user_id,)).fetchone()
                if not row or not check_password_hash(row["password_hash"], current_pw):
                    flash("Ο τωρινός κωδικός είναι λάθος.", "error")
                    log_event("profile_change_failed", target=user["username"], details="current_password_invalid", success=False)
                    return render_template("settings_profile.html", active="settings", user=user)

            if wants_password_change:
                if pw1 != pw2:
                    flash("Οι νέοι κωδικοί δεν ταιριάζουν.", "error")
                    return render_template("settings_profile.html", active="settings", user=user)
                ok, msg = validate_password(pw1)
                if not ok:
                    flash(msg, "error")
                    return render_template("settings_profile.html", active="settings", user=user)

                # Prevent re-using the same password
                try:
                    if check_password_hash(user["password_hash"], pw1):
                        flash("Ο νέος κωδικός δεν μπορεί να είναι ίδιος με τον παλιό.", "error")
                        return render_template("settings_profile.html", active="settings", user=user)
                except Exception:
                    pass


            # Persist updates
            try:
                # Username uniqueness check if changed
                if wants_username_change:
                    exists = db.execute("SELECT 1 FROM users WHERE username=? AND id<>?", (new_username, user_id)).fetchone()
                    if exists:
                        flash("Υπάρχει ήδη χρήστης με αυτό το username.", "error")
                        return render_template("settings_profile.html", active="settings", user=user)

                if wants_password_change:
                    db.execute(
                        "UPDATE users SET username=?, full_name=?, email=?, phone=?, password_hash=?, password_changed_at=?, must_change_password=0, temp_password_issued_at=NULL WHERE id=?",
                        (new_username, full_name, email or None, phone or None, generate_password_hash(pw1), datetime.utcnow().isoformat(timespec="seconds"), user_id),
                    )
                    log_event("password_changed", target=new_username, details="user_changed_password", success=True)
                else:
                    db.execute(
                        "UPDATE users SET username=?, full_name=?, email=?, phone=? WHERE id=?",
                        (new_username, full_name, email or None, phone or None, user_id),
                    )

                db.commit()

                if wants_password_change:
                    session.pop("force_password_change", None)

                # Update session
                session["username"] = new_username
                session["full_name"] = full_name
                session["email"] = email
                session["phone"] = phone

                flash("Το προφίλ ενημερώθηκε.", "success")
                log_event("profile_updated", target=new_username, details="profile_updated", success=True)

                return redirect(url_for("settings.settings_profile"))
            except Exception:
                flash("Δεν μπόρεσα να αποθηκεύσω τις αλλαγές.", "error")

        return render_template("settings_profile.html", active="settings", user=user)


@bp_settings.route("/2fa", methods=["GET", "POST"])
def settings_2fa():
        if "user_id" not in session:
            _login_debug("guard_no_user", f"redirect=/login next={request.path}")
            return redirect(url_for("login", next=request.path))

        db = get_db()
        uid = session.get("user_id")
        user = db.execute("SELECT username, totp_secret, totp_enabled FROM users WHERE id=?", (uid,)).fetchone()
        secret = user["totp_secret"] if user else None
        enabled = int(user["totp_enabled"] or 0) if user else 0

        if request.method == "POST":
            action = request.form.get("action")
            if action == "start":
                secret = pyotp.random_base32()
                db.execute("UPDATE users SET totp_secret=?, totp_enabled=0 WHERE id=?", (secret, uid))
                db.commit()
                enabled = 0
                log_event("2fa_enabled", target="2fa", details="Secret generated", success=True)
                flash("Έτοιμο. Σκανάρισε το QR και βάλε OTP για ενεργοποίηση.", "success")
            elif action == "enable":
                otp = (request.form.get("otp") or "").strip().replace(" ", "")
                if not secret:
                    flash("Δεν υπάρχει secret. Πάτα 'Δημιουργία' πρώτα.", "error")
                else:
                    totp = pyotp.TOTP(secret)
                    if totp.verify(otp, valid_window=1):
                        db.execute("UPDATE users SET totp_enabled=1 WHERE id=?", (uid,))
                        db.commit()
                        enabled = 1
                        session["totp_enabled"] = 1
                        session["force_2fa"] = False
                        log_event("2fa_enabled", target="2fa", details="2FA enabled", success=True)
                        flash("Το 2FA ενεργοποιήθηκε.", "success")
                        next_url = _safe_next(request.args.get("next") or url_for("system.home"))
                        return redirect(next_url)
                    else:
                        flash("Λάθος OTP.", "error")
            elif action == "disable":
                flash("Το 2FA είναι υποχρεωτικό και δεν μπορεί να απενεργοποιηθεί.", "error")

        provisioning_uri = None
        qr_b64 = None
        if secret:
            issuer = "MPYROS ERP"
            provisioning_uri = pyotp.TOTP(secret).provisioning_uri(name=session.get("username","super"), issuer_name=issuer)
            try:
                img = qrcode.make(provisioning_uri)
                buf = BytesIO()
                img.save(buf, format="PNG")
                qr_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            except Exception:
                qr_b64 = None

        return render_template("settings_2fa.html", enabled=enabled, secret=secret, provisioning_uri=provisioning_uri, qr_b64=qr_b64, next=request.args.get("next",""))


@bp_settings.route("/notifications", methods=["GET", "POST"])
def settings_notifications():
        if "user_id" not in session:
            _login_debug("guard_no_user", f"redirect=/login next={request.path}")
            return redirect(url_for("login", next=request.path))
        db = get_db()
        uid = session.get("user_id")
        row = db.execute("SELECT notify_critical_email, email FROM users WHERE id=?", (uid,)).fetchone()
        enabled = int(row["notify_critical_email"] or 0) if row else 0
        email = row["email"] if row else ""

        if request.method == "POST":
            enabled = 1 if request.form.get("notify") == "on" else 0
            db.execute("UPDATE users SET notify_critical_email=? WHERE id=?", (enabled, uid))
            db.commit()
            flash("Αποθηκεύτηκε.", "success")

        smtp_ready = bool((os.environ.get("SMTP_HOST") or "").strip())
        return render_template("settings_notifications.html", enabled=enabled, email=email, smtp_ready=smtp_ready)


@bp_settings.route("/preferences", methods=["GET", "POST"])
def settings_preferences():
        if "user_id" not in session:
            _login_debug("guard_no_user", f"redirect=/login next={request.path}")
            return redirect(url_for("login", next=request.path))
        db = get_db()
        uid = session.get("user_id")
        row = db.execute("SELECT page_size, remember_default FROM users WHERE id=?", (uid,)).fetchone()
        page_size = int(row["page_size"] or 20) if row else 20
        remember_default = int(row["remember_default"] or 0) if row else 0

        if request.method == "POST":
            ps = int(request.form.get("page_size") or 20)
            if ps not in (10, 20, 50, 100):
                ps = 20
            remember_default = 1 if request.form.get("remember_default") == "on" else 0
            db.execute("UPDATE users SET page_size=?, remember_default=? WHERE id=?", (ps, remember_default, uid))
            db.commit()
            page_size = ps
            flash("Αποθηκεύτηκε.", "success")

        return render_template("settings_preferences.html", page_size=page_size, remember_default=remember_default)


@bp_settings.route("/sessions", methods=["GET", "POST"])
def settings_sessions():
        if "user_id" not in session:
            _login_debug("guard_no_user", f"redirect=/login next={request.path}")
            return redirect(url_for("login", next=request.path))
        normal = SESSION_TIMEOUT_MINUTES
        super_t = SUPER_SESSION_TIMEOUT_MINUTES
        remember_days = int(os.environ.get("REMEMBER_DAYS", "30"))
        return render_template("settings_sessions.html", normal=normal, super_t=super_t, remember_days=remember_days)

    # --- v21: Reset Database (super users only) ---

# Backward compatibility: this URL existed in v1.0.3
@bp_settings.route("/users/delete/<int:user_id>", methods=["GET", "POST"])
def settings_users_delete_alias(user_id: int):
    return redirect(url_for("security.users_delete_confirm", user_id=user_id))

