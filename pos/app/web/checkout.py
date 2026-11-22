"""Checkout pages (legacy CheckoutPanel, ConfirmPaymentDialog, ReceiptDialog).

The cart and the payment inputs are kept in the signed session cookie.
All checks and math are done by CheckoutService.
"""
from decimal import Decimal

from flask import (Blueprint, abort, flash, redirect, render_template, request, session,
                   url_for)

from app.domain.cart import Cart
from app.domain.money import parse_payment
from app.errors import PosError
from app.web import run_action, services

bp = Blueprint("checkout", __name__)


def _cart() -> Cart:
    return Cart.from_dict(session.get("cart"))


def _save(cart: Cart) -> None:
    session["cart"] = cart.to_dict()


def _payment():
    p = session.get("payment") or {}
    return int(p.get("points", 0)), Decimal(p.get("paid", "0.00"))


def _reset():
    session.pop("cart", None)
    session.pop("payment", None)


@bp.route("/checkout")
def cart():
    cart = _cart()
    quote, _ = run_action(lambda: services().checkout.quote(cart))
    return render_template("checkout.html", cart=cart, quote=quote)


@bp.route("/checkout/add", methods=["POST"])
def add_item():
    cart = _cart()
    _, ok = run_action(lambda: services().checkout.add_item(
        cart, request.form.get("product_code"), request.form.get("quantity", "1")))
    if ok:
        _save(cart)
        session.pop("payment", None)
    return redirect(url_for("checkout.cart"))


@bp.route("/checkout/member", methods=["POST"])
def set_member():
    cart = _cart()
    _, ok = run_action(lambda: services().checkout.set_member(cart, request.form.get("member_id")))
    if ok:
        _save(cart)
        session.pop("payment", None)
    return redirect(url_for("checkout.cart"))


@bp.route("/checkout/reset", methods=["POST"])
def reset():
    _reset()
    return redirect(url_for("checkout.cart"))


@bp.route("/checkout/payment", methods=["GET", "POST"])
def payment():
    cart = _cart()
    if cart.is_empty():
        flash("Add at least one item first.", "error")
        return redirect(url_for("checkout.cart"))
    points, paid = _payment()

    if request.method == "POST":
        try:
            points = services().checkout.check_redeem_input(cart, request.form.get("points"))
            paid = parse_payment(request.form.get("amount_paid"))
            session["payment"] = {"points": points, "paid": str(paid)}
        except PosError as error:
            flash(str(error), "error")
        return redirect(url_for("checkout.payment"))

    quote = services().checkout.quote(cart, points, paid)
    return render_template("payment.html", quote=quote, points=points, paid=paid,
                           point_value=services().calculator.point_value)


@bp.route("/checkout/confirm", methods=["POST"])
def confirm():
    cart = _cart()
    points, paid = _payment()
    result, ok = run_action(lambda: services().checkout.complete_sale(cart, points, paid))
    if not ok:
        return redirect(url_for("checkout.payment") if not cart.is_empty()
                        else url_for("checkout.cart"))
    _reset()
    session["low_stock"] = [[p.code, p.quantity] for p in result.low_stock]
    return redirect(url_for("checkout.receipt", sale_id=result.sale.id))


@bp.route("/sales/<int:sale_id>/receipt")
def receipt(sale_id):
    sale = services().reports.sale_receipt(sale_id)
    if sale is None:
        abort(404)
    return render_template("receipt.html", sale=sale, low_stock=session.pop("low_stock", []),
                           cfg=services().calculator)
