"""Money helpers.

Legacy problem (BUG-05, CS-12): money was a Java double, so 73.65 became
73.64999999... Here money is always a Decimal rounded to whole cents.
"""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.errors import ValidationError

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def to_money(value) -> Decimal:
    """Turn a number into a Decimal with exactly 2 decimal places."""
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def format_dollar(value) -> str:
    """Same look as legacy Util.formatDollar: $12.50"""
    return f"${to_money(value):.2f}"


def parse_payment(text: str) -> Decimal:
    """Rules copied from ConfirmPaymentDialog's Payment button (BR-13)."""
    text = (text or "").strip().replace("$", "")
    if text == "":
        return ZERO
    try:
        amount = Decimal(text)
    except InvalidOperation:
        raise ValidationError("Not a valid number.")
    if not amount.is_finite():
        raise ValidationError("Not a valid number.")
    if amount < 0:
        raise ValidationError("Value cannot be negative.")
    if "." in text and len(text.split(".", 1)[1]) > 2:
        raise ValidationError("Value cannot be in more than 2 decimal places.")
    return to_money(amount)


def parse_price(text: str, field: str = "Price") -> Decimal:
    text = (text or "").strip().replace("$", "")
    try:
        amount = Decimal(text)
    except InvalidOperation:
        raise ValidationError(f"{field} must be a number.")
    if not amount.is_finite() or amount < 0:
        raise ValidationError(f"{field} cannot be negative.")
    return to_money(amount)
