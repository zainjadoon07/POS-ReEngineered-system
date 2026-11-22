"""Checkout money math in ONE place.

Legacy problem (CS-04, CS-05): this math was spread over Transaction,
TransactionManager and ConfirmPaymentDialog, and the redeem limit was written
three different ways (one of them mixed up points and dollars, BUG-07).

Rules kept from legacy:
  BR-11 subtotal = sum(qty x price); discount = percent / 100 x subtotal
  BR-12 points are worth POINT_VALUE dollars each; you cannot redeem more
        points than the total is worth (rounded down)
  BR-13 cash + point value must cover the total; change = the extra
  BR-14 members earn 1 point per DOLLARS_PER_POINT of the subtotal
        (before discount), rounded down
"""
from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal
from typing import Iterable, Optional

from app.domain.money import ZERO, to_money


@dataclass(frozen=True)
class Line:
    quantity: int
    unit_price: Decimal

    @property
    def total(self) -> Decimal:
        return to_money(self.unit_price * self.quantity)


@dataclass(frozen=True)
class PriceBreakdown:
    subtotal: Decimal
    discount_code: Optional[str]
    discount_percent: Decimal
    discount_amount: Decimal
    total: Decimal
    points_redeemed: int
    redeem_value: Decimal
    amount_paid: Decimal
    points_earned: int

    @property
    def balance(self) -> Decimal:
        """Positive = customer still owes money. Negative = change to give."""
        return self.total - self.amount_paid - self.redeem_value

    @property
    def change(self) -> Decimal:
        return max(-self.balance, ZERO)

    @property
    def is_fully_paid(self) -> bool:
        return self.balance <= 0


class PricingCalculator:
    def __init__(self, point_value: Decimal, dollars_per_point: Decimal):
        self.point_value = Decimal(point_value)
        self.dollars_per_point = Decimal(dollars_per_point)

    @staticmethod
    def subtotal(lines: Iterable[Line]) -> Decimal:
        return to_money(sum((line.total for line in lines), ZERO))

    @staticmethod
    def discount_amount(subtotal: Decimal, percent: Decimal) -> Decimal:
        return to_money(Decimal(subtotal) * Decimal(percent) / Decimal(100))

    def points_value(self, points: int) -> Decimal:
        return to_money(self.point_value * points)

    def points_covering(self, total: Decimal) -> int:
        """Most points the total can absorb, so points never turn into change."""
        if total <= 0:
            return 0
        return int((Decimal(total) / self.point_value).to_integral_value(rounding=ROUND_FLOOR))

    def max_redeemable(self, total: Decimal, member_points: int) -> int:
        """Upper limit shown in the Redeem box (legacy ConfirmPaymentDialog)."""
        return min(max(member_points, 0), self.points_covering(total))

    def points_earned(self, subtotal: Decimal) -> int:
        return int((Decimal(subtotal) / self.dollars_per_point).to_integral_value(rounding=ROUND_FLOOR))

    def calculate(
        self,
        lines: Iterable[Line],
        *,
        discount_code: Optional[str] = None,
        discount_percent: Decimal = ZERO,
        points_requested: int = 0,
        amount_paid: Decimal = ZERO,
        is_member: bool = False,
    ) -> PriceBreakdown:
        lines = list(lines)
        subtotal = self.subtotal(lines)
        percent = Decimal(discount_percent or 0)
        discount = self.discount_amount(subtotal, percent)
        total = subtotal - discount

        points = max(int(points_requested), 0) if is_member else 0
        # legacy TransactionManager.addTransaction: cap so points never become change
        points = min(points, self.points_covering(total))

        return PriceBreakdown(
            subtotal=subtotal,
            discount_code=discount_code if percent > 0 else None,
            discount_percent=percent,
            discount_amount=discount,
            total=total,
            points_redeemed=points,
            redeem_value=self.points_value(points),
            amount_paid=to_money(amount_paid),
            points_earned=self.points_earned(subtotal) if is_member else 0,
        )
