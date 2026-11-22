"""Which discount does a customer get? (BR-08, BR-09)

Legacy: Discount.isDiscountAvailable + DiscountManager.getMaxDiscount, which
used `instanceof Member`, the -1 points trick and hard-coded code strings.

Here each "who can use this?" check is a small rule object (Strategy
pattern). The special codes map to their own rule, so a new kind of discount
means adding a rule, not editing a long if/else.

The functions work on any object that has the attributes code, start_date,
period_days, percent and members_only (our Discount entity has them).
"""
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Optional, Protocol


class DiscountLike(Protocol):
    code: str
    start_date: Optional[date]
    period_days: Optional[int]
    percent: object
    members_only: bool


@dataclass(frozen=True)
class CustomerProfile:
    is_member: bool
    has_purchased: bool = False

    @classmethod
    def public(cls) -> "CustomerProfile":
        return cls(is_member=False)


# ---------- eligibility rules (Strategy) ----------

class EligibilityRule(Protocol):
    def allows(self, customer: CustomerProfile) -> bool: ...


class EveryoneRule:
    def allows(self, customer: CustomerProfile) -> bool:
        return True


class MembersOnlyRule:
    def allows(self, customer: CustomerProfile) -> bool:
        return customer.is_member


class FirstPurchaseRule:
    def allows(self, customer: CustomerProfile) -> bool:
        return customer.is_member and not customer.has_purchased


class SubsequentPurchaseRule:
    def allows(self, customer: CustomerProfile) -> bool:
        return customer.is_member and customer.has_purchased


class DiscountPolicy:
    def __init__(self, first_purchase_code: str, subsequent_purchase_code: str):
        self._special_rules = {
            first_purchase_code.upper(): FirstPurchaseRule(),
            subsequent_purchase_code.upper(): SubsequentPurchaseRule(),
        }

    @staticmethod
    def is_active(discount: DiscountLike, today: date) -> bool:
        """BR-08. No start date = always on. Otherwise it must have started,
        and if it has a period, today must be on or before start + period."""
        if discount.start_date is None:
            return True
        if discount.start_date > today:
            return False
        if discount.period_days is None:
            return True
        return today <= discount.start_date + timedelta(days=discount.period_days)

    def rule_for(self, discount: DiscountLike) -> EligibilityRule:
        if not discount.members_only:
            return EveryoneRule()
        return self._special_rules.get(discount.code.upper(), MembersOnlyRule())

    def eligible(self, discounts: Iterable[DiscountLike], customer: CustomerProfile, today: date):
        return [
            d for d in discounts
            if self.is_active(d, today) and self.rule_for(d).allows(customer)
        ]

    def best_for(self, discounts: Iterable[DiscountLike], customer: CustomerProfile,
                 today: date) -> Optional[DiscountLike]:
        """BR-09: the single eligible discount with the highest percent.
        On a tie the first one in the list wins (same as Java Stream.max)."""
        best = None
        for d in self.eligible(discounts, customer, today):
            if best is None or d.percent > best.percent:
                best = d
        return best
