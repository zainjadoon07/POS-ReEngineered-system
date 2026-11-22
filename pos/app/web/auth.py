"""Login / logout (legacy LoginPanel)."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from app.web import login_user, services

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        keeper = services().auth.login(username, request.form.get("password", ""))
        if keeper:
            login_user(keeper.username)
            target = request.args.get("next", "")
            return redirect(target if target.startswith("/") and not target.startswith("//")
                            else url_for("checkout.cart"))
        flash("Incorrect Username/Password.", "error")
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@bp.route("/favicon.ico")
def favicon():
    return "", 204


@bp.route("/")
def home():
    return redirect(url_for("checkout.cart"))
