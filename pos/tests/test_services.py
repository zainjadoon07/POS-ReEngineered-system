"""Service layer tests: business rules with a real (in-memory) database."""
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.domain.cart import Cart
from app.errors import BusinessRuleError, NotFoundError, ValidationError
from app.events import EventBus
from app.models import Product


# ---------- categories (BR-02) ----------

@pytest.mark.parametrize("cid, message", [
    ("", "blank"), ("CLO", "already existed"), ("AB", "three letter"), ("ABCD", "three letter"),
])
def test_category_rules(svc, cid, message):
    with pytest.raises((ValidationError, BusinessRuleError), match=message):
        svc.catalog.add_category(cid, "Name")


def test_category_is_saved_upper_case(svc):
    assert svc.catalog.add_category(" bag ", "Bags").id == "BAG"


# ---------- products (BR-04, BR-05) ----------

def test_product_id_is_next_number_in_category(svc):
    assert svc.catalog.add_product("CLO", "Cap", "", "5", "3", "999", "1", "5").code == "CLO/3"
    assert svc.catalog.add_product("CLO", "Hat", "", "5", "3", "998", "1", "5").code == "CLO/4"


def test_product_needs_real_category(svc):
    with pytest.raises(NotFoundError, match="Category is not valid"):
        svc.catalog.add_product("ZZZ", "X", "", "1", "1", "1", "1", "1")


@pytest.mark.parametrize("field_index, bad, message", [
    (3, "abc", "Quantity must be a whole number"),
    (4, "-2", "Price cannot be negative"),
    (6, "", "Threshold is required"),
])
def test_product_number_fields_are_checked(svc, field_index, bad, message):
    """Legacy turned bad numbers into 0 without a word."""
    args = ["CLO", "Cap", "", "5", "3", "4242", "1", "5"]
    args[field_index] = bad
    with pytest.raises(ValidationError, match=message):
        svc.catalog.add_product(*args)


def test_understock_is_at_or_below_threshold():
    p = Product(quantity=10, reorder_threshold=10)
    assert p.is_understocked
    p.quantity = 11
    assert not p.is_understocked


# ---------- members (BR-03, BR-14) ----------

def test_member_rules(svc):
    with pytest.raises(ValidationError, match="blank"):
        svc.members.add_member(" ", "A")
    with pytest.raises(BusinessRuleError, match="already existed"):
        svc.members.add_member("X437F356", "Copy")
    m = svc.members.add_member("NEW1", "New Person")
    assert m.loyalty_points == 0 and m.has_purchased is False


def test_new_member_first_sale_gets_first_purchase_discount_then_subsequent(svc):
    svc.members.add_member("NEW1", "New Person")
    cart = Cart()
    svc.checkout.set_member(cart, "NEW1")
    svc.checkout.add_item(cart, "STA/1", 4)
    first = svc.checkout.complete_sale(cart, 0, Decimal("50"))
    assert first.breakdown.discount_code == "MEMBER_FIRST"
    member = svc.members.get_member("NEW1")
    assert member.has_purchased and member.loyalty_points == 2

    cart = Cart()
    svc.checkout.set_member(cart, "NEW1")
    svc.checkout.add_item(cart, "STA/1", 1)
    assert svc.checkout.quote(cart).discount.code == "MEMBER_SUBSEQ"


def test_cannot_redeem_more_points_than_member_has(svc):
    cart = Cart()
    svc.checkout.set_member(cart, "A0042253U")  # 50 points
    svc.checkout.add_item(cart, "CLO/1", 20)  # big total
    with pytest.raises(BusinessRuleError, match="Loyalty Point is not enough"):
        svc.checkout.complete_sale(cart, 60, Decimal("1000"))


# ---------- discounts (BR-07) ----------

def test_discount_input_checks(svc):
    with pytest.raises(ValidationError, match="period input is not valid"):
        svc.discounts.add_discount("P1", "d", "", "2.5", "10", False)
    with pytest.raises(ValidationError, match="YYYY-MM-DD"):
        svc.discounts.add_discount("P2", "d", "2026-13-01", "", "10", False)
    with pytest.raises(ValidationError, match="Percent"):
        svc.discounts.add_discount("P3", "d", "", "", "150", False)


def test_discount_code_is_upper_case_and_blank_dates_mean_always(svc):
    d = svc.discounts.add_discount(" xmas ", "Christmas", "", "", "12.5", True)
    assert d.code == "XMAS" and d.start_date is None and d.period_days is None
    assert svc.discounts.is_active(d)


# ---------- checkout (BR-10, BR-13, BR-15, BR-16, BR-17) ----------

def test_checkout_input_errors(svc):
    cart = Cart()
    with pytest.raises(NotFoundError, match="Product ID is not valid"):
        svc.checkout.add_item(cart, "NOPE/1", 1)
    with pytest.raises(ValidationError, match="Quantity cannot be empty"):
        svc.checkout.add_item(cart, "CLO/1", "0")
    with pytest.raises(BusinessRuleError, match="Exceeded inventory"):
        svc.checkout.add_item(cart, "SNA/2", "78")
    with pytest.raises(NotFoundError, match="Member ID is not valid"):
        svc.checkout.set_member(cart, "NOBODY")
    with pytest.raises(BusinessRuleError, match="cart is empty"):
        svc.checkout.complete_sale(cart)


def test_redeem_input_rules(svc):
    cart = Cart()
    svc.checkout.set_member(cart, "F42563743156")
    svc.checkout.add_item(cart, "CLO/2", 10)  # total 112.50 -> max 22 points
    assert svc.checkout.check_redeem_input(cart, "22") == 22
    with pytest.raises(ValidationError, match="Out of range"):
        svc.checkout.check_redeem_input(cart, "23")
    with pytest.raises(ValidationError, match="Not a valid integer"):
        svc.checkout.check_redeem_input(cart, "two")


def test_sale_saves_full_receipt_details(svc):
    cart = Cart()
    svc.checkout.set_member(cart, "F42563743156")
    svc.checkout.add_item(cart, "CLO/2", 10)
    sale = svc.checkout.complete_sale(cart, 20, Decimal("20")).sale
    assert (sale.id, sale.discount_code, sale.points_redeemed, sale.points_earned) == (4, "MEMBER_SUBSEQ", 20, 12)
    assert sale.amount_paid == Decimal("20.00") and sale.change_given == Decimal("7.50")
    assert sale.items[0].unit_price == Decimal("12.50") and not sale.is_migrated


def test_low_stock_products_are_reported_after_sale(svc):
    events = []
    svc.events.subscribe("stock_low", lambda product: events.append(product.code))
    cart = Cart()
    svc.checkout.add_item(cart, "SNA/2", 70)
    svc.checkout.add_item(cart, "CLO/1", 1)
    result = svc.checkout.complete_sale(cart, 0, Decimal("200"))
    assert [p.code for p in result.low_stock] == ["SNA/2"]
    assert events == ["SNA/2"]


def test_sale_completed_event_reaches_receipt_printer(svc):
    from app.services.receipt import ReceiptPrinter
    printer = ReceiptPrinter(Decimal(5), Decimal(10))
    svc.events.subscribe("sale_completed", printer)
    cart = Cart()
    svc.checkout.add_item(cart, "STA/2", 1)
    svc.checkout.complete_sale(cart, 0, Decimal("5"))
    assert "Transaction ID: 4" in printer.printed[0] and "Change:" in printer.printed[0]


def test_failed_sale_changes_nothing(sample_db, make_services):
    """DS-13: stock and points are saved together or not at all."""
    svc = make_services(sample_db)
    cart = Cart()
    svc.checkout.set_member(cart, "A0042253U")
    svc.checkout.add_item(cart, "CLO/1", 20)  # total 386.10, so 60 points are not capped
    with pytest.raises(BusinessRuleError, match="not enough"):
        svc.checkout.complete_sale(cart, 60, Decimal("1000"))  # member only has 50
    svc.session.rollback()
    fresh = make_services(sample_db)
    assert fresh.catalog.get_product("CLO/1").quantity == 315
    assert fresh.members.get_member("A0042253U").loyalty_points == 50


def test_database_rejects_negative_stock(svc):
    """A CHECK constraint is a last safety net under the service rules."""
    svc.catalog.get_product("CLO/1").quantity = -1
    with pytest.raises(IntegrityError):
        svc.session.flush()


# ---------- inventory (BR-06) ----------

def test_order_more_needs_a_selection_and_skips_healthy_products(svc):
    with pytest.raises(ValidationError, match="select at least one"):
        svc.inventory.order_more([])
    restocked = svc.inventory.order_more(["CLO/1"])  # 315 > 10, not low
    assert restocked == []


# ---------- reports (BR-18) ----------

def test_report_dates_are_inclusive_and_checked(svc):
    from datetime import date
    rows = svc.reports.transactions_report(date(2013, 9, 28), date(2013, 9, 29))
    assert sorted({r.sale.id for r in rows}) == [1, 2]
    with pytest.raises(ValidationError, match="End Date is before Start Date"):
        svc.reports.transactions_report(date(2013, 9, 29), date(2013, 9, 28))


def test_todays_sales_show_in_todays_report(svc):
    """BUG-10: legacy could hide sales made later today."""
    from tests.conftest import FIXED_NOW
    cart = Cart()
    svc.checkout.add_item(cart, "STA/2", 1)
    svc.checkout.complete_sale(cart, 0, Decimal("5"))
    today = FIXED_NOW.date()
    assert [r.sale.id for r in svc.reports.transactions_report(today, today)] == [4]


# ---------- auth (BR-01) ----------

def test_passwords_are_not_stored_in_plain_text(svc):
    keeper = svc.auth.keepers.get_by_username("Stacy")
    assert "Dean56s" not in keeper.password_hash
    assert svc.auth.login("Stacy", "Dean56s") is keeper


def test_event_bus_calls_every_listener():
    bus, seen = EventBus(), []
    bus.subscribe("x", lambda **kw: seen.append(("a", kw)))
    bus.subscribe("x", lambda **kw: seen.append(("b", kw)))
    bus.publish("x", n=1)
    assert seen == [("a", {"n": 1}), ("b", {"n": 1})]
