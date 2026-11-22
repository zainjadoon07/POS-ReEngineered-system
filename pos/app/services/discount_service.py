"""Discounts (BR-07, BR-08, BR-09). Legacy: DiscountManager + DiscountPanel."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Optional

from app.domain.discount_policy import CustomerProfile, DiscountPolicy
from app.errors import BusinessRuleError, ValidationError
from app.models import Discount, Member
from app.repositories import DiscountRepository


class DiscountService:
    def __init__(self, discounts: DiscountRepository, policy: DiscountPolicy, today=date.today):
        self.discounts = discounts
        self.policy = policy
        self._today = today  # a function, so tests can pretend it is another day

    def list_discounts(self) -> list[Discount]:
        return self.discounts.list_all()

    def best_for(self, member: Optional[Member]) -> Optional[Discount]:
        if member is None:
            profile = CustomerProfile.public()
        else:
            profile = CustomerProfile(is_member=True, has_purchased=member.has_purchased)
        return self.policy.best_for(self.discounts.list_all(), profile, self._today())

    def is_active(self, discount: Discount) -> bool:
        return self.policy.is_active(discount, self._today())

    def add_discount(self, code: str, description: str, start_date: str, period: str,
                     percent: str, members_only: bool) -> Discount:
        code = (code or "").strip().upper()
        description = (description or "").strip()
        if not code:
            raise ValidationError("Discount code is required.")
        if self.discounts.get(code) is not None:
            # BUG-04 fix: legacy returned false and the screen showed nothing
            raise BusinessRuleError(f"Discount code {code} already existed. Please input again")
        if not description:
            raise ValidationError("Description is required.")

        return self.discounts.add(Discount(
            code=code,
            description=description,
            start_date=self._parse_start(start_date),
            period_days=self._parse_period(period),
            percent=self._parse_percent(percent),
            members_only=bool(members_only),
        ))

    @staticmethod
    def _parse_start(text: str) -> Optional[date]:
        text = (text or "").strip()
        if text == "" or text.upper() == "ALWAYS":
            return None
        try:
            return datetime.strptime(text, "%Y-%m-%d").date()
        except ValueError:
            # legacy turned a bad date into "ALWAYS" without telling anyone
            raise ValidationError("Start date must look like YYYY-MM-DD.")

    @staticmethod
    def _parse_period(text: str) -> Optional[int]:
        text = (text or "").strip()
        if text == "" or text.upper() == "ALWAYS":
            return None
        try:
            value = Decimal(text)
        except InvalidOperation:
            raise ValidationError("The period input is not valid")
        if value != value.to_integral_value() or value < 0:  # legacy DiscountPanel rule
            raise ValidationError("The period input is not valid")
        return int(value)

    @staticmethod
    def _parse_percent(text: str) -> Decimal:
        try:
            value = Decimal((text or "").strip())
        except InvalidOperation:
            raise ValidationError("Percent must be a number.")
        if not value.is_finite() or value <= 0 or value > 100:
            raise ValidationError("Percent must be more than 0 and at most 100.")
        return value
