"""Stock levels (BR-05, BR-06, BR-15, BR-16).

Legacy: ProductManager.deductQuantity / generatePurchaseOrder and the
understock table model. BUG-02 (crash when a table model was null) cannot
happen any more because there are no table models here at all.
"""
from app.errors import BusinessRuleError, ValidationError
from app.events import EventBus
from app.models import Product
from app.repositories import ProductRepository


class InventoryService:
    def __init__(self, products: ProductRepository, events: EventBus):
        self.products = products
        self.events = events

    def understocked(self) -> list[Product]:
        return self.products.list_understocked()

    def deduct(self, product: Product, quantity: int) -> None:
        if quantity > product.quantity:
            raise BusinessRuleError("Exceed inventory quantity.")
        was_low = product.is_understocked
        product.quantity -= quantity
        if product.is_understocked and not was_low:
            self.events.publish("stock_low", product=product)

    def order_more(self, product_codes: list[str]) -> list[Product]:
        """BR-06: each chosen product that is still low gets order_quantity more
        (we pretend the stock arrives at once, like the legacy system)."""
        if not product_codes:
            raise ValidationError("Please select at least one product understocked")
        restocked = []
        for code in product_codes:
            product = self.products.get_by_code(code)
            if product is not None and product.is_understocked:
                product.quantity += product.order_quantity
                restocked.append(product)
        return restocked
