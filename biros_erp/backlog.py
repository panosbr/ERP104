from __future__ import annotations

from datetime import datetime
from typing import Callable, Optional

from flask import Blueprint, flash, redirect, render_template, request, session, url_for


def ensure_backlog_table(conn) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS backlog_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Planned',
            priority TEXT NOT NULL DEFAULT 'Medium',
            target_version TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            created_by TEXT NOT NULL DEFAULT '',
            updated_by TEXT NOT NULL DEFAULT ''
        )
        """
    )


def register_backlog_blueprint(
    *,
    get_db: Callable[[], object],
    is_super: Callable[[], bool],
) -> Blueprint:
    """Register the Backlog module.

    We pass in app.py helpers (get_db + is_super) to avoid circular imports.
    """

    bp = Blueprint("backlog", __name__)

    def _ensure():
        db = get_db()
        ensure_backlog_table(db)
        db.commit()

    @bp.route("/system/backlog")
    def backlog_list():
        if not is_super():
            flash("Δεν έχετε δικαίωμα πρόσβασης.", "danger")
            return redirect(url_for("home"))
        _ensure()
        db = get_db()
        status = request.args.get("status", "")
        priority = request.args.get("priority", "")
        q = request.args.get("q", "").strip()

        where = []
        params = []
        if status:
            where.append("status = ?")
            params.append(status)
        if priority:
            where.append("priority = ?")
            params.append(priority)
        if q:
            where.append("(title LIKE ? OR description LIKE ?)")
            params.extend([f"%{q}%", f"%{q}%"])
        where_sql = ("WHERE " + " AND ".join(where)) if where else ""

        rows = db.execute(
            f"SELECT * FROM backlog_items {where_sql} ORDER BY id DESC", params
        ).fetchall()
        return render_template(
            "backlog_list.html",
            active="system",
            rows=rows,
            status=status,
            priority=priority,
            q=q,
        )

    @bp.route("/system/backlog/new", methods=["GET", "POST"])
    def backlog_new():
        if not is_super():
            flash("Δεν έχετε δικαίωμα πρόσβασης.", "danger")
            return redirect(url_for("home"))
        _ensure()
        if request.method == "POST":
            title = (request.form.get("title") or "").strip()
            description = (request.form.get("description") or "").strip()
            status = (request.form.get("status") or "Planned").strip()
            priority = (request.form.get("priority") or "Medium").strip()
            target_version = (request.form.get("target_version") or "").strip()
            if not title:
                flash("Ο τίτλος είναι υποχρεωτικός.", "warning")
                return render_template(
                    "backlog_form.html",
                    active="system",
                    mode="new",
                    item=None,
                )
            now = datetime.utcnow().isoformat(timespec="seconds")
            actor = session.get("username", "")
            db = get_db()
            db.execute(
                """
                INSERT INTO backlog_items
                (title, description, status, priority, target_version, created_at, updated_at, created_by, updated_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (title, description, status, priority, target_version, now, now, actor, actor),
            )
            db.commit()
            flash("Η ιδέα προστέθηκε στο Backlog.", "success")
            return redirect(url_for("backlog.backlog_list"))

        return render_template(
            "backlog_form.html", active="system", mode="new", item=None
        )

    @bp.route("/system/backlog/<int:item_id>/edit", methods=["GET", "POST"])
    def backlog_edit(item_id: int):
        if not is_super():
            flash("Δεν έχετε δικαίωμα πρόσβασης.", "danger")
            return redirect(url_for("home"))
        _ensure()
        db = get_db()
        item = db.execute(
            "SELECT * FROM backlog_items WHERE id = ?", (item_id,)
        ).fetchone()
        if not item:
            flash("Δεν βρέθηκε το item.", "warning")
            return redirect(url_for("backlog.backlog_list"))

        if request.method == "POST":
            title = (request.form.get("title") or "").strip()
            description = (request.form.get("description") or "").strip()
            status = (request.form.get("status") or "Planned").strip()
            priority = (request.form.get("priority") or "Medium").strip()
            target_version = (request.form.get("target_version") or "").strip()
            if not title:
                flash("Ο τίτλος είναι υποχρεωτικός.", "warning")
                return render_template(
                    "backlog_form.html",
                    active="system",
                    mode="edit",
                    item=item,
                )
            now = datetime.utcnow().isoformat(timespec="seconds")
            actor = session.get("username", "")
            db.execute(
                """
                UPDATE backlog_items
                SET title=?, description=?, status=?, priority=?, target_version=?, updated_at=?, updated_by=?
                WHERE id=?
                """,
                (title, description, status, priority, target_version, now, actor, item_id),
            )
            db.commit()
            flash("Το Backlog item ενημερώθηκε.", "success")
            return redirect(url_for("backlog.backlog_list"))

        return render_template(
            "backlog_form.html", active="system", mode="edit", item=item
        )

    @bp.route("/system/backlog/<int:item_id>/delete", methods=["POST"])
    def backlog_delete(item_id: int):
        if not is_super():
            flash("Δεν έχετε δικαίωμα πρόσβασης.", "danger")
            return redirect(url_for("home"))
        _ensure()
        db = get_db()
        db.execute("DELETE FROM backlog_items WHERE id=?", (item_id,))
        db.commit()
        flash("Το Backlog item διαγράφηκε.", "success")
        return redirect(url_for("backlog.backlog_list"))

    return bp
