from __future__ import annotations

from datetime import datetime
import csv
import io

from jinja2 import TemplateNotFound

from flask import Blueprint, flash, make_response, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from biros_erp.db import get_db, init_db
from biros_erp.security import generate_temp_password, validate_password
from biros_erp.audit import log_event, build_audit_filters
from biros_erp.web import template_missing_response

bp_security = Blueprint("security", __name__, url_prefix="/security")

@bp_security.route("")
def security_menu():
        # Only super users should reach here (menu visibility + can_access)
        return render_template("security.html", active="security")


@bp_security.route("/users")
def users_menu():
    try:
            return render_template("users_menu.html", active="users")
    except TemplateNotFound:
        return template_missing_response("users_menu.html")


@bp_security.route("/users/add", methods=["GET","POST"])
def users_add():
        if request.method == "POST":
            user_type = (request.form.get("user_type") or "").strip()
            username = (request.form.get("username") or "").strip()
            password1 = request.form.get("password1") or ""
            password2 = request.form.get("password2") or ""
            full_name = (request.form.get("full_name") or "").strip()

            if user_type not in USER_TYPES:
                flash("Μη έγκυρος τύπος χρήστη.", "error")
            elif not username:
                flash("Το username είναι υποχρεωτικό.", "error")
            elif not full_name:
                flash("Το ονοματεπώνυμο είναι υποχρεωτικό.", "error")
            elif not password1:
                flash("Ο κωδικός είναι υποχρεωτικός.", "error")
            elif password1 != password2:
                flash("Οι κωδικοί δεν ταιριάζουν.", "error")
            else:
                ok, msg = validate_password(password1)
                if not ok:
                    flash(msg, "error")
                    return render_template("users_add.html", active="users_add", user_types=USER_TYPES)

                db = get_db()
                try:
                    db.execute(
                        "INSERT INTO users (user_type, username, password_hash, full_name, created_at, password_changed_at) VALUES (?,?,?,?,?,?)",
                        (
                            user_type,
                            username,
                            generate_password_hash(password1),
                            full_name,
                            datetime.utcnow().isoformat(timespec="seconds"),
                            datetime.utcnow().isoformat(timespec="seconds"),
                        ),
                    )
                    db.commit()
                    flash("Ο χρήστης δημιουργήθηκε.", "success")
                    log_event("user_created", target=username, details=f"type={user_type}", success=True)
                    return redirect(url_for("security.users_menu"))
                except sqlite3.IntegrityError:
                    flash("Υπάρχει ήδη χρήστης με αυτό το username.", "error")

        return render_template("users_add.html", active="users_add", user_types=USER_TYPES)


@bp_security.route("/users/delete")
def users_delete_list():
        db = get_db()
        users = db.execute("SELECT id, user_type, username, full_name FROM users ORDER BY id ASC").fetchall()
        return render_template("users_delete_list.html", active="users_delete", users=users)


@bp_security.route("/users/delete/<int:user_id>", methods=["GET","POST"])
def users_delete_confirm(user_id: int):
        db = get_db()
        user = db.execute(
            "SELECT id, user_type, username, full_name FROM users WHERE id=?",
            (user_id,),
        ).fetchone()
        if user is None:
            flash("Ο χρήστης δεν βρέθηκε.", "error")
            return redirect(url_for("security.users_delete_list"))

        if request.method == "POST":
            if session.get("user_id") == user_id:
                flash("Δεν μπορείς να διαγράψεις τον χρήστη που είναι συνδεδεμένος.", "error")
                return redirect(url_for("security.users_delete_list"))

            db.execute("DELETE FROM users WHERE id=?", (user_id,))
            db.commit()
            flash("Ο χρήστης διαγράφηκε.", "success")
            log_event("user_deleted", target=user["username"], details=f"id={user_id}", success=True)
            return redirect(url_for("security.users_delete_list"))

        return render_template("users_delete_confirm.html", active="users_delete", user=user)


@bp_security.route("/users/edit")
def users_edit_list():
        db = get_db()
        users = db.execute("SELECT id, user_type, username, full_name FROM users ORDER BY id ASC").fetchall()
        return render_template("users_edit_list.html", active="users_edit", users=users)


@bp_security.route("/users/edit/<int:user_id>", methods=["GET","POST"])
def users_edit_form(user_id: int):
        db = get_db()
        user = db.execute(
            "SELECT id, user_type, username, full_name, password_hash FROM users WHERE id=?",
            (user_id,),
        ).fetchone()
        if user is None:
            flash("Ο χρήστης δεν βρέθηκε.", "error")
            return redirect(url_for("security.users_edit_list"))

        if request.method == "POST":
            user_type = (request.form.get("user_type") or "").strip()
            username = (request.form.get("username") or "").strip()
            full_name = (request.form.get("full_name") or "").strip()
            password1 = request.form.get("password1") or ""
            password2 = request.form.get("password2") or ""

            # Basic validation
            if user_type not in USER_TYPES:
                flash("Μη έγκυρος τύπος χρήστη.", "error")
            elif not username:
                flash("Το username είναι υποχρεωτικό.", "error")
            elif not full_name:
                flash("Το ονοματεπώνυμο είναι υποχρεωτικό.", "error")
            elif (password1 or password2) and password1 != password2:
                flash("Οι κωδικοί δεν ταιριάζουν.", "error")
            else:
                # Password validations (if changing)
                if password1:
                    ok, msg = validate_password(password1)
                    if not ok:
                        flash(msg, "error")
                        return render_template(
                            "users_edit_form.html",
                            active="users_edit",
                            user=user,
                            user_types=USER_TYPES,
                        )
                    # Prevent re-using the same password
                    try:
                        if check_password_hash(user["password_hash"], password1):
                            flash("Ο νέος κωδικός δεν μπορεί να είναι ίδιος με τον παλιό.", "error")
                            return render_template(
                                "users_edit_form.html",
                                active="users_edit",
                                user=user,
                                user_types=USER_TYPES,
                            )
                    except Exception:
                        pass

                try:
                    db.execute(
                        "UPDATE users SET user_type=?, username=?, full_name=? WHERE id=?",
                        (user_type, username, full_name, user_id),
                    )
                    if password1:
                        db.execute(
                            "UPDATE users SET password_hash=?, password_changed_at=? WHERE id=?",
                            (
                                generate_password_hash(password1),
                                datetime.utcnow().isoformat(timespec="seconds"),
                                user_id,
                            ),
                        )

                    db.commit()
                    flash("Οι αλλαγές αποθηκεύτηκαν.", "success")
                    log_event(
                        "user_updated",
                        target=username,
                        details=f"id={user_id}, type={user_type}{', pw_changed' if bool(password1) else ''}",
                        success=True,
                    )
                    return redirect(url_for("security.users_edit_list"))
                except sqlite3.IntegrityError:
                    flash("Υπάρχει ήδη χρήστης με αυτό το username.", "error")

        return render_template(
            "users_edit_form.html",
            active="users_edit",
            user=user,
            user_types=USER_TYPES,
        )


@bp_security.route("/users/reset/<int:user_id>", methods=["GET","POST"])
def users_reset_password(user_id: int):
        """Super user action: reset another user's password + reset 2FA.
        Generates a temporary password (shown once) and forces user to change it on next login.
        Also ensures required DB columns exist (safe migration) before updating.
        """
        # Super-only
        if not session.get("is_super"):
            flash("Δεν έχεις δικαίωμα πρόσβασης.", "error")
            return redirect(url_for("system.home"))

        db = get_db()

        # Ensure required columns exist (safe, idempotent)
        try:
            cols = {row["name"] for row in db.execute("PRAGMA table_info(users)").fetchall()}
            alters = []
            if "password_changed_at" not in cols:
                alters.append(("ALTER TABLE users ADD COLUMN password_changed_at TEXT",))
            if "must_change_password" not in cols:
                alters.append(("ALTER TABLE users ADD COLUMN must_change_password INTEGER DEFAULT 0",))
            if "temp_password_issued_at" not in cols:
                alters.append(("ALTER TABLE users ADD COLUMN temp_password_issued_at TEXT",))
            if "totp_secret" not in cols:
                alters.append(("ALTER TABLE users ADD COLUMN totp_secret TEXT",))
            if "totp_enabled" not in cols:
                alters.append(("ALTER TABLE users ADD COLUMN totp_enabled INTEGER DEFAULT 0",))
            for (sql,) in alters:
                db.execute(sql)
            if alters:
                db.commit()
        except Exception as e:
            # If migration failed, show error but don't crash the app
            msg = f"Σφάλμα προετοιμασίας βάσης (users): {e}"
            flash(msg, "error")
            log_event("user_password_reset_prepare_failed", target=str(user_id), details=str(e), success=False)
            return redirect(url_for("security.users_edit_list"))

        user = db.execute(
            "SELECT id, user_type, username, full_name FROM users WHERE id=?",
            (user_id,),
        ).fetchone()
        if user is None:
            flash("Ο χρήστης δεν βρέθηκε.", "error")
            return redirect(url_for("security.users_edit_list"))

        if request.method == "POST":
            if session.get("user_id") == user_id:
                flash("Για λόγους ασφαλείας, κάνε reset από το προφίλ σου (Settings → Profile).", "error")
                return redirect(url_for("users_edit_form", user_id=user_id))

            temp_pw = generate_temp_password()
            now = datetime.utcnow().isoformat(timespec="seconds")
            try:
                db.execute(
                    """
                    UPDATE users
                    SET password_hash=?,
                        password_changed_at=?,
                        must_change_password=1,
                        temp_password_issued_at=?,
                        totp_secret=NULL,
                        totp_enabled=0
                    WHERE id=?
                    """,
                    (
                        generate_password_hash(temp_pw),
                        now,
                        now,
                        user_id,
                    ),
                )
                db.commit()
                flash("Έγινε reset. Δώσε στον χρήστη τον προσωρινό κωδικό (φαίνεται παρακάτω).", "success")
                log_event(
                    "user_password_reset",
                    target=user["username"],
                    details=f"id={user_id} (temp pw issued, 2fa reset)",
                    success=True,
                )
                return render_template(
                    "users_reset_result.html",
                    active="users_edit",
                    user=user,
                    temp_password=temp_pw,
                )
            except Exception as e:
                msg = f"Σφάλμα reset: {e}"
                flash(msg, "error")
                log_event("user_password_reset_failed", target=user["username"], details=str(e), success=False)
                return redirect(url_for("users_edit_form", user_id=user_id))

        return render_template("users_reset_confirm.html", active="users_edit", user=user)


@bp_security.route("/audit")
def audit_log_view():
        db = get_db()

        # Filter options
        users = [r["actor_username"] for r in db.execute(
            "SELECT DISTINCT actor_username FROM audit_log WHERE actor_username IS NOT NULL AND actor_username <> '' ORDER BY actor_username ASC"
        ).fetchall()]
        actions = [r["action"] for r in db.execute(
            "SELECT DISTINCT action FROM audit_log ORDER BY action ASC"
        ).fetchall()]

        # Paging
        try:
            per_page = int(request.args.get("per_page", "50"))
        except Exception:
            per_page = 50
        per_page = max(10, min(200, per_page))

        try:
            page = int(request.args.get("page", "1"))
        except Exception:
            page = 1
        page = max(1, page)
        offset = (page - 1) * per_page

        where_sql, params = build_audit_filters(request.args)

        total = db.execute(f"SELECT COUNT(*) AS c FROM audit_log{where_sql}", params).fetchone()["c"]
        pages = max(1, (total + per_page - 1) // per_page)
        if page > pages:
            page = pages
            offset = (page - 1) * per_page

        rows = db.execute(
            f"""
            SELECT id, ts, actor_username, actor_user_type, action, target, success, ip, details
            FROM audit_log
            {where_sql}
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            params + [per_page, offset],
        ).fetchall()

        # Build paging URLs preserving current filters
        base_args = request.args.to_dict(flat=True)
        base_args.pop("page", None)
        base_qs = urlencode(base_args)
        export_url = "/security/audit/export.csv" + ("?" + urlencode(request.args.to_dict(flat=True)) if request.args else "")
        prev_url = None
        next_url = None
        if page > 1:
            prev_args = dict(base_args)
            prev_args["page"] = str(page - 1)
            prev_url = "/security/audit?" + urlencode(prev_args)
        if page < pages:
            next_args = dict(base_args)
            next_args["page"] = str(page + 1)
            next_url = "/security/audit?" + urlencode(next_args)

        log_event("audit_view", target="/security/audit", details="Viewed audit log", success=True)
        return render_template(
            "audit_log.html",
            active="audit",
            rows=rows,
            users=users,
            actions=actions,
            total=total,
            page=page,
            pages=pages,
            per_page=per_page,
            start_index=offset,
            export_url=export_url,
            prev_url=prev_url,
            next_url=next_url,
            filters={
                "username": (request.args.get("username") or "").strip(),
                "action": (request.args.get("action") or "").strip(),
                "success": (request.args.get("success") or "").strip(),
                "date_from": (request.args.get("date_from") or "").strip(),
                "date_to": (request.args.get("date_to") or "").strip(),
                "q": (request.args.get("q") or "").strip(),
            },
        )


@bp_security.route("/audit/export.csv")
def audit_log_export_csv():
        """Export filtered audit log entries to CSV (max 5000 rows)."""
        db = get_db()
        where_sql, params = build_audit_filters(request.args)
        rows = db.execute(
            f"""
            SELECT ts, actor_username, actor_user_type, action, target, success, ip, details
            FROM audit_log
            {where_sql}
            ORDER BY id DESC
            LIMIT 5000
            """,
            params,
        ).fetchall()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["ts_utc", "actor_username", "actor_user_type", "action", "target", "success", "ip", "details"])
        for r in rows:
            writer.writerow([
                r["ts"],
                r["actor_username"] or "",
                r["actor_user_type"] or "",
                r["action"],
                r["target"] or "",
                int(r["success"]),
                r["ip"] or "",
                r["details"] or "",
            ])

        csv_data = output.getvalue()
        resp = make_response(csv_data)
        resp.headers["Content-Type"] = "text/csv; charset=utf-8"
        resp.headers["Content-Disposition"] = 'attachment; filename="audit_log.csv"'
        log_event("audit_export", target="/security/audit/export.csv", details=f"Exported {len(rows)} rows", success=True)
        return resp


    # ----------------------------
    # Menus
    # ----------------------------


@bp_security.route("/reset_db", methods=["GET","POST"])
def security_reset_db():
        # Extra safety: even though /security is already blocked by can_access(),
        # we double-check here.
        if not is_super():
            flash("Δεν έχεις δικαίωμα πρόσβασης.", "error")
            return redirect(url_for("system.home"))

        if request.method == "POST":
            confirm = (request.form.get("confirm") or "").strip().upper()
            if confirm == "RESET":
                db_path = os.environ.get("DB_PATH", "/data/app.db")
                if os.path.exists(db_path):
                    os.remove(db_path)
                init_db()
                # Do NOT clear the whole session here; keep cookie/session continuity
                log_event("reset_db", target="db", details="Database reset", success=True)
                flash("Η βάση έγινε reset. Κάνε ξανά login.", "success")
                return redirect(url_for("auth.login"))
            else:
                flash("Πληκτρολόγησε RESET για επιβεβαίωση.", "error")
        return render_template("security_reset_db.html", active="security")
