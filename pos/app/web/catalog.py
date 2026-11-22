"""New Category / New Product pages (legacy CategoryPanel, ProductPanel)."""
from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.web import run_action, services

bp = Blueprint("catalog", __name__)


@bp.route("/categories", methods=["GET", "POST"])
def categories():
    if request.method == "POST":
        f = request.form
        _, ok = run_action(lambda: services().catalog.add_category(f.get("id"), f.get("name")),
                           "Category added.")
        if ok:
            return redirect(url_for("catalog.categories"))
    return render_template("categories.html", categories=services().catalog.list_categories(),
                           form=request.form)


@bp.route("/products", methods=["GET", "POST"])
def products():
    if request.method == "POST":
        f = request.form
        product, ok = run_action(lambda: services().catalog.add_product(
            f.get("category_id"), f.get("name"), f.get("description"), f.get("quantity"),
            f.get("price"), f.get("barcode"), f.get("threshold"), f.get("order_quantity")))
        if ok:
            flash(f"Product {product.code} added.", "success")
            return redirect(url_for("catalog.products"))
    return render_template("products.html", products=services().catalog.list_products(),
                           categories=services().catalog.list_categories(), form=request.form)
