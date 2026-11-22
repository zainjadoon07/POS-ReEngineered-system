"""Characterization tests: the new system must give the SAME answers as the
legacy Java code.

tests/golden/legacy_golden.json was produced by running the real legacy
classes (legacy-harness/LegacyProbe.java) on legacy/data-sample. Here we
replay the same scenarios through the new services and compare.

Where the legacy behavior was a bug (BUG-xx), the test checks that the bug
is gone instead.
"""
from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.domain.cart import Cart
from app.errors import BusinessRuleError, PosError

CHECKOUT_SCENARIOS = [
    "G1_public_no_discount",
    "G2_new_member_first_purchase",
    "G3_member_redeems_points",
    "G4_redeem_capped_to_total",
    "G5_insufficient_payment",
    "G6_same_product_merges",
]


def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"))


@pytest.mark.parametrize("name", CHECKOUT_SCENARIOS)
def test_checkout_matches_legacy(name, golden, svc):
    """BR-09 to BR-17 against the recorded legacy results."""
    g = golden[name]
    cart = Cart()
    if g["member"]:
        svc.checkout.set_member(cart, g["member"])
    for item in g["items"]:
        code, qty = item.split("x")
        svc.checkout.add_item(cart, code, qty)

    redeem = g["points_redeemed"] if name != "G4_redeem_capped_to_total" else 5  # probe asked for 5
    paid = money(g["payment"])

    if g["error"]:
        with pytest.raises(PosError, match=g["error"]):
            svc.checkout.complete_sale(cart, redeem, paid)
        quote = svc.checkout.quote(cart, redeem, paid)
        b = quote.breakdown
    else:
        result = svc.checkout.complete_sale(cart, redeem, paid)
        b = result.breakdown
        assert result.sale.id == g["transaction_id"]

    assert len(cart.lines) == g["lines"]
    assert b.discount_code == g["discount_code"]
    assert b.discount_percent == Decimal(str(g["discount_percent"]))
    assert b.subtotal == money(g["subtotal"])
    assert b.discount_amount == money(g["discount_amount"])
    assert b.total == money(g["total"])
    assert b.points_redeemed == g["points_redeemed"]
    assert b.redeem_value == money(g["redeem_value"])
    assert -b.balance == money(g["change"])

    if not g["error"]:
        assert b.change == money(g["change"])
        assert b.points_earned == g["points_earned"]
        if g["member"]:
            assert svc.members.get_member(g["member"]).loyalty_points == g["points_after"]
    for code, qty in g["stock_after"].items():
        assert svc.catalog.get_product(code).quantity == qty


def test_money_is_exact_where_legacy_double_was_not(golden, svc):
    """BUG-05: legacy raw balance was -6.349999999999994; ours is exactly -6.35."""
    assert golden["G1_public_no_discount"]["raw_balance"] != -6.35
    cart = Cart()
    svc.checkout.add_item(cart, "CLO/1", 2)
    svc.checkout.add_item(cart, "MUG/1", 3)
    assert svc.checkout.quote(cart, 0, Decimal("80")).breakdown.balance == Decimal("-6.35")


def test_discount_choice_matches_legacy(golden, sample_db, make_services):
    g = golden["discount_choice"]
    svc = make_services(sample_db)
    members = svc.members
    public, new, old = None, members.get_member("R64565FG4"), members.get_member("F42563743156")

    def code(member):
        d = svc.discounts.best_for(member)
        return d.code if d else None

    assert code(public) == g["public_sample"]
    assert code(new) == g["new_member_sample"]
    assert code(old) == g["old_member_sample"]

    svc.discounts.add_discount("everyone15", "Everyone 15", "", "", "15", members_only=False)
    assert code(public) == g["public_with_all15"]
    assert code(new) == g["new_member_with_all15"]
    assert code(old) == g["old_member_with_all15"]

    # legacy silently refused a duplicate (returned false); we refuse loudly (BUG-04)
    assert g["duplicate_code_accepted"] is False
    with pytest.raises(BusinessRuleError, match="already existed"):
        svc.discounts.add_discount("EVERYONE15", "dup", "", "", "1", members_only=False)

    today = date.today()
    svc.discounts.add_discount("FUTURE90", "Future", (today + timedelta(days=5)).isoformat(),
                               "10", "90", members_only=False)
    svc.discounts.add_discount("ENDS_TODAY", "Ends today", (today - timedelta(days=3)).isoformat(),
                               "3", "40", members_only=False)
    assert code(public) == g["public_with_future_and_ends_today"]


def test_product_rules_match_legacy(golden, svc):
    g = golden["product_rules"]
    p = svc.catalog.add_product("MUG", "Big Mug", "Huge", "10", "12.0", "55555", "2", "10")
    assert p.code == g["new_mug_id"]
    with pytest.raises(PosError) as err:
        svc.catalog.add_product("MUG", "X", "Y", "1", "1", "55555", "1", "1")
    assert str(err.value) == g["duplicate_barcode_error"]
    with pytest.raises(PosError) as err:
        svc.catalog.add_category("TOYS", "Toys")
    assert str(err.value) == g["four_letter_category_error"]


def test_lowercase_category_is_found_now(golden, svc):
    """BUG-03: legacy could not find a category added as 'toy'."""
    assert golden["product_rules"]["lowercase_category_found"] is False
    svc.catalog.add_category("toy", "Toys")
    product = svc.catalog.add_product("toy", "Yo-yo", "", "5", "2", "777", "1", "5")
    assert product.code == "TOY/1"


def test_purchase_order_matches_legacy(golden, svc):
    g = golden["purchase_order"]
    cart = Cart()
    svc.checkout.add_item(cart, "MUG/2", 380)
    svc.checkout.complete_sale(cart, 0, Decimal("10000"))
    mug = svc.catalog.get_product("MUG/2")
    assert mug.quantity == g["mug2_after_sale"]
    assert mug.is_understocked == g["mug2_understock"]
    svc.inventory.order_more(["MUG/2"])
    assert mug.quantity == g["mug2_after_order"]


def test_login_matches_legacy(golden, svc):
    g = golden["login"]
    assert (svc.auth.login("Stacy", "Dean56s") is not None) == g["stacy_correct"]
    assert (svc.auth.login("Stacy", "dean56s") is not None) == g["stacy_wrong"]
    assert (svc.auth.login("Bob", "x") is not None) == g["unknown_user"]
    assert (svc.auth.login("stacy", "Dean56s") is not None) == g["name_case_sensitive"]


def test_member_sales_keep_their_member(golden, svc):
    """BUG-01: legacy turned every loaded member sale into PUBLIC and then
    saved that back to the file. Ours keeps the member, even after a new sale."""
    g = golden["bug_transactions_lose_member"]
    assert g["customer_after_load"] == ["1:PUBLIC", "2:PUBLIC", "3:PUBLIC"]  # the legacy bug

    cart = Cart()
    svc.checkout.add_item(cart, "SNA/1", 1)
    svc.checkout.complete_sale(cart, 0, Decimal("5"))
    labels = {item.sale.id: item.sale.customer_label
              for item in svc.reports.transactions_report(None, None)}
    assert labels == {1: "F42563743156", 2: "PUBLIC", 3: "R64565FG4", 4: "PUBLIC"}


def test_selling_into_low_stock_does_not_crash(golden, svc):
    """BUG-02: legacy threw NullPointerException here."""
    assert golden["bug_deduct_quantity_npe"]["result"] == "NullPointerException"
    product = svc.catalog.get_product("SNA/2")
    svc.inventory.deduct(product, 70)
    assert product.quantity == 7 and product.is_understocked
