"""New Member page (legacy MemberPanel)."""
from flask import Blueprint, redirect, render_template, request, url_for

from app.web import run_action, services

bp = Blueprint("members", __name__)


@bp.route("/members", methods=["GET", "POST"])
def members():
    if request.method == "POST":
        f = request.form
        _, ok = run_action(lambda: services().members.add_member(f.get("id"), f.get("name")),
                           "Member added.")
        if ok:
            return redirect(url_for("members.members"))
    return render_template("members.html", members=services().members.list_members(),
                           form=request.form)
