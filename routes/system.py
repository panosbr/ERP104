from __future__ import annotations

from datetime import datetime

from flask import Blueprint, current_app, render_template, send_from_directory

bp_system = Blueprint("system", __name__)


@bp_system.route("/favicon.ico")
def favicon_ico():
    """Serve favicon without interfering with the login flow."""
    return send_from_directory(
        current_app.static_folder,
        "favicon.ico",
        mimetype="image/vnd.microsoft.icon",
    )


@bp_system.route("/")
def home():
    return render_template("home.html", active="home")


@bp_system.route("/about")
def about():
    return render_template(
        "about.html",
        active="",
        server_time=datetime.utcnow().isoformat(timespec="seconds"),
    )
