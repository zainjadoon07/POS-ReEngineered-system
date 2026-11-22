"""Unit tests for pure business logic (no database, no web)."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

import pytest

from app.domain.cart import Cart
from app.domain.discount_policy import CustomerProfile, DiscountPolicy
from app.domain.money import format_dollar, parse_payment, to_money
from app.domain.pricing import Line, PricingCalculator
from app.errors import BusinessRuleError, ValidationError

calc = PricingCalculator(point_value=Decimal("5"), dollars_per_point=Decimal("10"))


# ---------- money (BR-13, BUG-05) ----------

def test_to_money_rounds_half_up_to_cents():
    assert to_money("2.345") == Decimal("2.35")
    assert to_money(0.1 + 0.2) == Decimal("0.30")


def test_format_dollar_matches_legacy_look():
    assert format_dollar(Decimal("12.5")) == "$12.50"


@pytest.mark.parametrize("text, expected", [("12.5", "12.50"), ("$3", "3.00"), ("", "0.00"), ("0.05", "0.05")])
def test_parse_payment_accepts_good_values(text, expected):
    assert parse_payment(text) == Decimal(expected)


@pytest.mark.parametrize("text, message", [
    ("abc", "Not a valid number"),
    ("-1", "cannot be negative"),
    ("1.234", "2 decimal places"),
    ("nan", "Not a valid number"),
])
def test_parse_payment_rejects_bad_values(text, message):
    with pytest.raises(ValidationError, match=message):
        parse_payment(text)


# ---------- pricing (BR-11 .. BR-14) ----------

def test_subtotal_discount_and_total():
    b = calc.calculate([Line(2, Decimal("21.45")), Line(3, Decimal("10.25"))],
                       discount_code="X", discount_percent=Decimal("20"))
    assert b.subtotal == Decimal("73.65")
    assert b.discount_amount == Decimal("14.73")
    assert b.total == Decimal("58.92")


def test_public_customer_cannot_redeem_or_earn():
    b = calc.calculate([Line(1, Decimal("100"))], points_requested=10, is_member=False)
    assert b.points_redeemed == 0 and b.points_earned == 0


def test_points_are_capped_so_they_never_become_change():
    # total 6.30 -> at most 1 point ($5) can be used (legacy TransactionManager)
    b = calc.calculate([Line(7, Decimal("1"))], discount_code="S", discount_percent=Decimal("10"),
                       points_requested=5, is_member=True)
    assert b.points_redeemed == 1 and b.redeem_value == Decimal("5.00")


def test_points_earned_use_subtotal_before_discount_and_round_down():
    b = calc.calculate([Line(1, Decimal("125"))], discount_code="S", discount_percent=Decimal("10"),
                       is_member=True)
    assert b.points_earned == 12  # 125 / 10, not 112.50 / 10


def test_max_redeemable_is_smaller_of_member_points_and_total():
    assert calc.max_redeemable(Decimal("112.50"), 150) == 22
    assert calc.max_redeemable(Decimal("112.50"), 3) == 3
    assert calc.max_redeemable(Decimal("4.99"), 100) == 0


def test_balance_and_change():
    b = calc.calculate([Line(1, Decimal("3.15"))], amount_paid=Decimal("3.00"))
    assert b.balance == Decimal("0.15") and not b.is_fully_paid and b.change == 0
    b = calc.calculate([Line(1, Decimal("3.15"))], amount_paid=Decimal("5"))
    assert b.change == Decimal("1.85") and b.is_fully_paid


def test_point_value_is_configurable():
    other = PricingCalculator(point_value=Decimal("0.05"), dollars_per_point=Decimal("1"))
    b = other.calculate([Line(1, Decimal("10"))], points_requested=100, is_member=True)
    assert b.redeem_value == Decimal("5.00") and b.points_earned == 10


# ---------- discount policy (BR-08, BR-09) ----------

@dataclass
class D:
    code: str
    percent: Decimal
    members_only: bool = False
    start_date: Optional[date] = None
    period_days: Optional[int] = None


policy = DiscountPolicy("MEMBER_FIRST", "MEMBER_SUBSEQ")
TODAY = date(2026, 11, 22)
FIRST = D("MEMBER_FIRST", Decimal(20), True)
SUBSEQ = D("MEMBER_SUBSEQ", Decimal(10), True)
NEW = CustomerProfile(is_member=True, has_purchased=False)
OLD = CustomerProfile(is_member=True, has_purchased=True)
PUBLIC = CustomerProfile.public()


@pytest.mark.parametrize("start, period, active", [
    (None, None, True),                    # ALWAYS
    (date(2026, 11, 23), None, False),     # starts tomorrow
    (date(2026, 11, 22), 0, True),         # starts and ends today
    (date(2026, 11, 19), 3, True),         # last day is today
    (date(2026, 11, 18), 3, False),        # ended yesterday
    (date(2014, 1, 1), None, True),        # started long ago, no end
])
def test_discount_active_dates(start, period, active):
    assert policy.is_active(D("X", Decimal(5), start_date=start, period_days=period), TODAY) is active


def test_first_purchase_discount_only_for_new_members():
    assert policy.best_for([FIRST, SUBSEQ], NEW, TODAY) is FIRST
    assert policy.best_for([FIRST, SUBSEQ], OLD, TODAY) is SUBSEQ
    assert policy.best_for([FIRST, SUBSEQ], PUBLIC, TODAY) is None


def test_other_member_only_discount_applies_to_any_member():
    staff = D("STAFF", Decimal(30), True)
    assert policy.best_for([staff], NEW, TODAY) is staff
    assert policy.best_for([staff], PUBLIC, TODAY) is None


def test_highest_percent_wins_and_first_wins_a_tie():
    a, b = D("A", Decimal(15)), D("B", Decimal(15))
    assert policy.best_for([a, b, SUBSEQ], OLD, TODAY) is a


def test_expired_discount_is_ignored():
    old = D("OLD", Decimal(90), start_date=date(2014, 2, 2), period_days=3)
    assert policy.best_for([old], PUBLIC, TODAY) is None


# ---------- cart (BR-10) ----------

def test_cart_merges_same_product_and_checks_stock():
    cart = Cart()
    cart.add("SNA/1", 2, stock_available=5)
    cart.add("SNA/1", 3, stock_available=5)
    assert cart.lines == {"SNA/1": 5}
    with pytest.raises(BusinessRuleError, match="Exceeded inventory"):
        cart.add("SNA/1", 1, stock_available=5)


def test_cart_rejects_zero_quantity():
    with pytest.raises(ValidationError, match="Quantity cannot be empty"):
        Cart().add("SNA/1", 0, stock_available=5)


def test_cart_round_trips_through_session_dict():
    cart = Cart(member_id="M1")
    cart.add("A/1", 2, 10)
    cart.add("B/1", 1, 10)
    again = Cart.from_dict(cart.to_dict())
    assert again.lines == {"A/1": 2, "B/1": 1} and again.member_id == "M1"
