"""The shopping cart for the sale that is being rung up.

Legacy: a Transaction object lived inside CheckoutPanel and also built a Swing
table (CS-02). Here the cart is a tiny plain object that can be saved in the
web session as a dict.

BR-10: quantity must be more than 0, and the total of one product in the cart
cannot be more than the stock. Adding the same product again adds to the same
line.
"""
from dataclasses import dataclass, field
from typing import Optional

from app.errors import BusinessRuleError, ValidationError


@dataclass
class Cart:
    lines: dict = field(default_factory=dict)  # product code -> quantity (keeps order)
    member_id: Optional[str] = None

    def add(self, product_code: str, quantity: int, stock_available: int) -> None:
        if quantity <= 0:
            raise ValidationError("Quantity cannot be empty")
        new_quantity = self.lines.get(product_code, 0) + quantity
        if new_quantity > stock_available:
            raise BusinessRuleError("Exceeded inventory quantity.")
        self.lines[product_code] = new_quantity

    def is_empty(self) -> bool:
        return not self.lines

    def to_dict(self) -> dict:
        return {"lines": [[code, qty] for code, qty in self.lines.items()],
                "member_id": self.member_id}

    @classmethod
    def from_dict(cls, data: Optional[dict]) -> "Cart":
        if not data:
            return cls()
        return cls(lines={code: int(qty) for code, qty in data.get("lines", [])},
                   member_id=data.get("member_id"))
