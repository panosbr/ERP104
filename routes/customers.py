from __future__ import annotations

import csv
import io

from flask import Blueprint, flash, make_response, redirect, render_template, request, session, url_for

from biros_erp.db import get_db, init_db
from biros_erp.audit import log_event

bp_customers = Blueprint("customers", __name__, url_prefix="/customers")

@bp_customers.route("")
def customers_menu():
        return render_template("customers.html", active="customers")


@bp_customers.route("/add", methods=["GET", "POST"])
def add_customer():
        return render_template("add_customer.html", active="add_customer")


@bp_customers.route("/show")
def show_customer():
        return render_template("show_customer.html", active="show_customer")


@bp_customers.route("/show/search")
def search_customer():
        return render_template("search_customer.html", active="search_customer")


@bp_customers.route("/show/print")
def print_customers():
        return render_template("print_customers.html", active="print_customers")


    # ----------------------------
    # Settings -> Users (CRUD)
    # ----------------------------
