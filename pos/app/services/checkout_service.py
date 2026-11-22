"""Checkout: cart -> price -> payment -> saved sale (BR-10 to BR-17, BR-19).

Legacy: this flow was split across CheckoutPanel, ConfirmPaymentDialog,
Transaction and TransactionManager (CS-04, CS-05). Now the whole flow is one
service, and all money math is done by PricingCalculator.

Everything in complete_sale() runs inside one database session, so the sale,
the stock change and the points change are saved together or not at all
(fixes DS-13).
"""
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Callable, Optional

from app.domain.cart import Cart
from app.domain.money import ZERO
from app.domain.pricing import Line, PriceBreakdown, PricingCalculator
from app.errors import BusinessRuleError, NotFoundError, ValidationError
from app.events import EventBus
from app.models import Discount, Member, Product, Sale, SaleItem
from app.repositories import SaleRepository
from app.services.catalog_service import CatalogService
from app.services.discount_service import DiscountService
from app.services.inventory_service import InventoryService
from app.services.member_service import MemberService


@dataclass
class CartLine:
    product: Product
    quantity: int

    @property
    def line_total(self) -> Decimal:
        return self.product.unit_price * self.quantity


@dataclass
class Quote:
    lines: list[CartLine]
    member: Optional[Member]
    discount: Optional[Discount]
    breakdown: PriceBreakdown
    max_points: int


@dataclass
class SaleResult:
    sale: Sale
    breakdown: PriceBreakdown
    low_stock: list[Product] = field(default_factory=list)


class CheckoutService:
    def __init__(self, catalog: CatalogService, members: MemberService,
                 discounts: DiscountService, inventory: InventoryService,
                 sales: SaleRepository, calculator: PricingCalculator,
                 events: EventBus, clock: Callable[[], datetime] = datetime.now):
        self.catalog = catalog
        self.members = members
        self.discounts = discounts
        self.inventory = inventory
        self.sales = sales
        self.calculator = calculator
        self.events = events
        self.clock = clock

    # ---------- building the cart ----------
    def add_item(self, cart: Cart, product_code: str, quantity) -> Product:
        code = (product_code or "").strip().upper()
        if not code:
            raise ValidationError("Product ID is empty")
        quantity = self._parse_quantity(quantity)
        product = self.catalog.get_product(code)
        cart.add(product.code, quantity, product.quantity)
        return product

    def set_member(self, cart: Cart, member_id: str) -> Optional[Member]:
        """Blank = public customer (legacy: empty string => PUBLIC)."""
        member_id = (member_id or "").strip()
        if not member_id:
            cart.member_id = None
            return None
        member = self.members.get_member(member_id)
        cart.member_id = member.id
        return member

    # ---------- pricing ----------
    def quote(self, cart: Cart, points: int = 0, amount_paid: Decimal = ZERO) -> Quote:
        lines = self._lines(cart)
        member = self.members.get_member(cart.member_id) if cart.member_id else None
        discount = self.discounts.best_for(member)
        breakdown = self.calculator.calculate(
            [Line(l.quantity, l.product.unit_price) for l in lines],
            discount_code=discount.code if discount else None,
            discount_percent=discount.percent if discount else ZERO,
            points_requested=points,
            amount_paid=amount_paid,
            is_member=member is not None,
        )
        max_points = self.calculator.max_redeemable(
            breakdown.total, member.loyalty_points) if member else 0
        return Quote(lines, member, discount, breakdown, max_points)

    def check_redeem_input(self, cart: Cart, points_text: str) -> int:
        """Rules from the legacy Redeem dialog."""
        text = (points_text or "").strip()
        if text == "":
            return 0
        try:
            points = int(text)
        except ValueError:
            raise ValidationError("Not a valid integer")
        quote = self.quote(cart)
        if quote.member is None:
            raise BusinessRuleError("Only members can redeem points.")
        if points < 0 or points > quote.max_points:
            raise ValidationError(f"Out of range. You can redeem 0 to {quote.max_points} points.")
        return points

    # ---------- finishing the sale ----------
    def complete_sale(self, cart: Cart, points: int = 0, amount_paid: Decimal = ZERO) -> SaleResult:
        if cart.is_empty():
            raise BusinessRuleError("The cart is empty.")
        quote = self.quote(cart, points, amount_paid)
        b = quote.breakdown

        if not b.is_fully_paid:
            raise BusinessRuleError("Insufficient Amount")

        # stock may have changed since the item was added (e.g. another till)
        for line in quote.lines:
            if line.quantity > line.product.quantity:
                raise BusinessRuleError(f"Exceeded inventory quantity for {line.product.code}.")

        if quote.member is not None:
            self.members.apply_sale_points(quote.member, b.points_redeemed, b.points_earned)

        sale = Sale(
            member_id=quote.member.id if quote.member else None,
            sold_at=self.clock(),
            subtotal=b.subtotal,
            discount_code=b.discount_code,
            discount_percent=b.discount_percent if b.discount_code else None,
            discount_amount=b.discount_amount,
            points_redeemed=b.points_redeemed,
            redeem_value=b.redeem_value,
            amount_paid=b.amount_paid,
            change_given=b.change,
            points_earned=b.points_earned,
            is_migrated=False,
        )
        for line in quote.lines:
            sale.items.append(SaleItem(product=line.product, quantity=line.quantity,
                                       unit_price=line.product.unit_price))
            self.inventory.deduct(line.product, line.quantity)
        self.sales.add(sale)

        low_stock = [l.product for l in quote.lines if l.product.is_understocked]  # BR-16
        self.events.publish("sale_completed", sale=sale, breakdown=b)
        return SaleResult(sale=sale, breakdown=b, low_stock=low_stock)

    # ---------- helpers ----------
    def _lines(self, cart: Cart) -> list[CartLine]:
        lines = []
        for code, qty in cart.lines.items():
            try:
                lines.append(CartLine(self.catalog.get_product(code), qty))
            except NotFoundError:
                continue  # product vanished; skip it rather than crash
        return lines

    @staticmethod
    def _parse_quantity(quantity) -> int:
        if isinstance(quantity, int):
            value = quantity
        else:
            text = (quantity or "").strip()
            if not text.lstrip("-").isdigit():
                raise ValidationError("Quantity must be a whole number")
            value = int(text)
        if value <= 0:
            raise ValidationError("Quantity cannot be empty")
        if value > 9999:  # legacy field allowed at most 4 digits
            raise ValidationError("Quantity can be at most 9999")
        return value
