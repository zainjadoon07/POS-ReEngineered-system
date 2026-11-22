"""Data Access layer (Repository pattern).

Legacy problem (CS-01, CS-03): each manager had its own copy of load() and
store() for its text file. Now all reading and writing goes through these
small repository classes. Services never write SQL themselves.
"""
from datetime import date, datetime, time, timedelta
from typing import Generic, Optional, Type, TypeVar

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Category, Discount, Member, Product, Sale, SaleItem, StoreKeeper, Vendor

T = TypeVar("T")


class Repository(Generic[T]):
    model: Type[T]

    def __init__(self, session: Session):
        self.session = session

    def get(self, key) -> Optional[T]:
        return self.session.get(self.model, key)

    def add(self, entity: T) -> T:
        self.session.add(entity)
        self.session.flush()  # get database-made IDs and check constraints now
        return entity

    def list_all(self) -> list[T]:
        return list(self.session.scalars(select(self.model)))


class CategoryRepository(Repository[Category]):
    model = Category

    def list_all(self) -> list[Category]:
        return list(self.session.scalars(select(Category).order_by(Category.id)))


class VendorRepository(Repository[Vendor]):
    model = Vendor

    def get_by_name(self, name: str) -> Optional[Vendor]:
        return self.session.scalar(select(Vendor).where(Vendor.name == name))


class ProductRepository(Repository[Product]):
    model = Product

    def list_all(self) -> list[Product]:
        return list(self.session.scalars(
            select(Product).order_by(Product.category_id, Product.seq_no)))

    def get_by_code(self, code: str) -> Optional[Product]:
        """Find a product by its shop code, like "CLO/1"."""
        parts = (code or "").strip().upper().split("/")
        if len(parts) != 2 or not parts[1].isdigit():
            return None
        return self.session.scalar(select(Product).where(
            Product.category_id == parts[0], Product.seq_no == int(parts[1])))

    def get_by_barcode(self, barcode: str) -> Optional[Product]:
        return self.session.scalar(select(Product).where(Product.barcode == barcode))

    def next_seq_no(self, category_id: str) -> int:
        current = self.session.scalar(
            select(func.max(Product.seq_no)).where(Product.category_id == category_id))
        return (current or 0) + 1

    def list_understocked(self) -> list[Product]:
        return list(self.session.scalars(
            select(Product)
            .where(Product.quantity <= Product.reorder_threshold)
            .order_by(Product.category_id, Product.seq_no)))


class MemberRepository(Repository[Member]):
    model = Member

    def list_all(self) -> list[Member]:
        return list(self.session.scalars(select(Member).order_by(Member.id)))


class DiscountRepository(Repository[Discount]):
    model = Discount

    def list_all(self) -> list[Discount]:
        # sorted by code: the legacy file was saved sorted by code, and the
        # order decides which discount wins a tie (see DiscountPolicy.best_for)
        return list(self.session.scalars(select(Discount).order_by(Discount.code)))


class StoreKeeperRepository(Repository[StoreKeeper]):
    model = StoreKeeper

    def get_by_username(self, username: str) -> Optional[StoreKeeper]:
        return self.session.scalar(select(StoreKeeper).where(StoreKeeper.username == username))


class SaleRepository(Repository[Sale]):
    model = Sale

    def get_with_items(self, sale_id: int) -> Optional[Sale]:
        return self.session.scalar(
            select(Sale).options(joinedload(Sale.items).joinedload(SaleItem.product))
            .where(Sale.id == sale_id))

    def items_between(self, start: Optional[date], end: Optional[date]) -> list[SaleItem]:
        """All sold items whose sale day is from start to end, both included.
        (Fixes BUG-10: we compare whole days, so today's sales are included.)"""
        query = (select(SaleItem).join(Sale)
                 .options(joinedload(SaleItem.sale), joinedload(SaleItem.product))
                 .order_by(Sale.id, SaleItem.product_id))
        if start:
            query = query.where(Sale.sold_at >= datetime.combine(start, time.min))
        if end:
            query = query.where(Sale.sold_at < datetime.combine(end + timedelta(days=1), time.min))
        return list(self.session.scalars(query).unique())
