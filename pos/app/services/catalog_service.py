"""Categories, products and vendors (BR-02, BR-04, BR-20).

Legacy: CategoryManager, ProductManager, VendorManager. Their rules are kept,
but file handling and Swing table code are gone (CS-01).
"""
from decimal import Decimal

from app.domain.money import parse_price
from app.errors import BusinessRuleError, NotFoundError, ValidationError
from app.models import Category, Product
from app.repositories import CategoryRepository, ProductRepository


def _clean(text) -> str:
    return (text or "").strip()


def parse_whole_number(text, field: str) -> int:
    """Legacy used parseIntOrDefault(text, 0), so typing "abc" quietly saved 0.
    Now the user is told."""
    text = _clean(text)
    if text == "":
        raise ValidationError(f"{field} is required.")
    if not text.isdigit():
        raise ValidationError(f"{field} must be a whole number of 0 or more.")
    return int(text)


class CatalogService:
    def __init__(self, categories: CategoryRepository, products: ProductRepository):
        self.categories = categories
        self.products = products

    # ---------- categories ----------
    def list_categories(self) -> list[Category]:
        return self.categories.list_all()

    def add_category(self, category_id: str, name: str) -> Category:
        # BUG-03 fix: always store UPPER CASE so lookups find it
        category_id = _clean(category_id).upper()
        name = _clean(name)
        if not category_id:
            raise ValidationError("Category ID is blank, please input again")
        if self.categories.get(category_id) is not None:
            raise BusinessRuleError(f"Category {category_id} already existed. Please input again")
        if len(category_id) != 3:
            raise ValidationError("Category ID must be three letter code")
        if not name:
            raise ValidationError("Category name is blank, please input again")
        return self.categories.add(Category(id=category_id, name=name))

    def vendors_for(self, category_id: str):
        category = self.categories.get(_clean(category_id).upper())
        return list(category.vendors) if category else []

    # ---------- products ----------
    def list_products(self) -> list[Product]:
        return self.products.list_all()

    def get_product(self, code: str) -> Product:
        product = self.products.get_by_code(code)
        if product is None:
            raise NotFoundError("Product ID is not valid")
        return product

    def add_product(self, category_id: str, name: str, description: str, quantity,
                    price, barcode, reorder_threshold, order_quantity) -> Product:
        category = self.categories.get(_clean(category_id).upper())
        if category is None:
            raise NotFoundError("Category is not valid")
        name = _clean(name)
        if not name:
            raise ValidationError("Product name is required.")
        barcode = _clean(str(barcode) if barcode is not None else "")
        if not barcode:
            raise ValidationError("Bar code is required.")
        if self.products.get_by_barcode(barcode) is not None:
            raise BusinessRuleError(f"Bar code: {barcode} already existed in the system")

        product = Product(
            category_id=category.id,
            seq_no=self.products.next_seq_no(category.id),  # BR-04: CAT/(max+1)
            name=name,
            description=_clean(description),
            quantity=parse_whole_number(quantity, "Quantity"),
            unit_price=price if isinstance(price, Decimal) else parse_price(str(price)),
            barcode=barcode,
            reorder_threshold=parse_whole_number(reorder_threshold, "Threshold"),
            order_quantity=parse_whole_number(order_quantity, "Order quantity"),
        )
        return self.products.add(product)
