"""Discount page (legacy DiscountPanel)."""
from flask import Blueprint, redirect, render_template, request, url_for

from app.web import run_action, services

bp = Blueprint("discounts", __name__)


@bp.route("/discounts", methods=["GET", "POST"])
def discounts():
    svc = services().discounts
    if request.method == "POST":
        f = request.form
        _, ok = run_action(lambda: svc.add_discount(
            f.get("code"), f.get("description"), f.get("start_date"), f.get("period"),
            f.get("percent"), f.get("applies_to") == "M"), "Discount added.")
        if ok:
            return redirect(url_for("discounts.discounts"))
    rows = [(d, svc.is_active(d)) for d in svc.list_discounts()]
    return render_template("discounts.html", rows=rows, form=request.form)
