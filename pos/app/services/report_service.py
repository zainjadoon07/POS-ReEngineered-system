"""Reports (BR-18). Legacy: ReportPanel + the four table models."""
from datetime import date, datetime
from typing import Optional

from app.errors import ValidationError
from app.repositories import (CategoryRepository, MemberRepository, ProductRepository,
                              SaleRepository)


def parse_day(text: str, field: str) -> Optional[date]:
    text = (text or "").strip()
    if not text:
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError(f"{field} must look like YYYY-MM-DD.")


class ReportService:
    def __init__(self, categories: CategoryRepository, products: ProductRepository,
                 members: MemberRepository, sales: SaleRepository):
        self.categories = categories
        self.products = products
        self.members = members
        self.sales = sales

    def categories_report(self):
        return self.categories.list_all()

    def products_report(self):
        return self.products.list_all()

    def members_report(self):
        return self.members.list_all()

    def sale_receipt(self, sale_id: int):
        """A saved sale with its items, so a receipt can be shown again later
        (impossible in legacy, which never saved the money details, DS-05)."""
        return self.sales.get_with_items(sale_id)

    def transactions_report(self, start: Optional[date], end: Optional[date]):
        if start and end and start > end:
            raise ValidationError("End Date is before Start Date, please correct")
        return self.sales.items_between(start, end)
