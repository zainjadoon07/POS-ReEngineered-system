"""Inventory page: low stock + order more (legacy InventoryPanel)."""
from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.web import run_action, services

bp = Blueprint("inventory", __name__)


@bp.route("/inventory")
def inventory():
    return render_template("inventory.html", products=services().inventory.understocked())


@bp.route("/inventory/order", methods=["POST"])
def order():
    codes = request.form.getlist("product")
    restocked, ok = run_action(lambda: services().inventory.order_more(codes))
    if ok:
        flash("Purchase order done for: " + ", ".join(p.code for p in restocked), "success")
    return redirect(url_for("inventory.inventory"))
