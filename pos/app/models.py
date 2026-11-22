"""Database tables (ORM entities).

These classes replace the 11 legacy .dat files. Each comment says which
legacy data smell (DS-xx) the design fixes. See docs/05-data-restructuring.md.

The entities only hold data and tiny helpers. Business rules live in
app/domain and app/services, so they can be tested without a database.
"""
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, Integer,
    Numeric, String, Table, UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

MONEY = Numeric(10, 2)  # exact cents (fixes BUG-05: double money)


class Base(DeclarativeBase):
    pass


# DS-03: vendors were copied into 5 files and the category was hidden in the
# file name. Now each vendor is stored once and linked to many categories.
category_vendor = Table(
    "category_vendor",
    Base.metadata,
    Column("category_id", String(3), ForeignKey("category.id"), primary_key=True),
    Column("vendor_id", Integer, ForeignKey("vendor.id"), primary_key=True),
)


class Category(Base):
    __tablename__ = "category"
    __table_args__ = (CheckConstraint("length(id) = 3", name="ck_category_id_len"),)

    id: Mapped[str] = mapped_column(String(3), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)

    products: Mapped[list["Product"]] = relationship(back_populates="category")
    vendors: Mapped[list["Vendor"]] = relationship(
        secondary=category_vendor, back_populates="categories", order_by="Vendor.name"
    )


class Vendor(Base):
    __tablename__ = "vendor"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    categories: Mapped[list[Category]] = relationship(
        secondary=category_vendor, back_populates="vendors"
    )


class Product(Base):
    """DS-04: legacy ID "CLO/1" packed the category inside a string.
    Now category_id is a real foreign key and seq_no is a number. The old
    style code is still shown to users through the `code` property."""

    __tablename__ = "product"
    __table_args__ = (
        UniqueConstraint("category_id", "seq_no", name="uq_product_category_seq"),
        CheckConstraint("quantity >= 0", name="ck_product_quantity"),
        CheckConstraint("unit_price >= 0", name="ck_product_price"),
        CheckConstraint("reorder_threshold >= 0", name="ck_product_threshold"),
        CheckConstraint("order_quantity >= 0", name="ck_product_order_qty"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category_id: Mapped[str] = mapped_column(ForeignKey("category.id"), nullable=False)
    seq_no: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    # DS-11: barcode was a 32-bit int. Text holds any length (e.g. EAN-13).
    barcode: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    reorder_threshold: Mapped[int] = mapped_column(Integer, nullable=False)
    order_quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    category: Mapped[Category] = relationship(back_populates="products")

    @property
    def code(self) -> str:
        return f"{self.category_id}/{self.seq_no}"

    @property
    def is_understocked(self) -> bool:  # BR-05
        return self.quantity <= self.reorder_threshold


class Member(Base):
    """DS-01 / DS-09: legacy used loyalty points = -1 to mean "never bought".
    Now points are never negative and a clear yes/no column says whether the
    member has bought before."""

    __tablename__ = "member"
    __table_args__ = (CheckConstraint("loyalty_points >= 0", name="ck_member_points"),)

    id: Mapped[str] = mapped_column(String(30), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    loyalty_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    has_purchased: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class Discount(Base):
    """DS-01: "ALWAYS" was written inside the date and number columns.
    Now a missing start date or period is simply NULL."""

    __tablename__ = "discount"
    __table_args__ = (
        CheckConstraint("percent > 0 AND percent <= 100", name="ck_discount_percent"),
        CheckConstraint("period_days IS NULL OR period_days >= 0", name="ck_discount_period"),
    )

    code: Mapped[str] = mapped_column(String(30), primary_key=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    period_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    members_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class StoreKeeper(Base):
    """DS-06: passwords are stored as salted hashes, never as plain text."""

    __tablename__ = "store_keeper"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)


class Sale(Base):
    """One checkout. Replaces the "transaction" in Transactions.dat
    ("transaction" is a reserved word in SQL, so we call it sale).

    DS-02: customer and date are stored once per sale, not once per item.
    DS-05: the money details of the sale are now saved (they were lost before).
    They are a frozen copy on purpose: if the point value or a price changes
    later, old receipts must still show what really happened.
    Migrated legacy sales do not have these details, so those columns allow
    NULL and is_migrated = True.
    """

    __tablename__ = "sale"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[Optional[str]] = mapped_column(ForeignKey("member.id"), nullable=True)
    sold_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    discount_code: Mapped[Optional[str]] = mapped_column(ForeignKey("discount.code"), nullable=True)
    discount_percent: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    discount_amount: Mapped[Optional[Decimal]] = mapped_column(MONEY, nullable=True)
    points_redeemed: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    redeem_value: Mapped[Optional[Decimal]] = mapped_column(MONEY, nullable=True)
    amount_paid: Mapped[Optional[Decimal]] = mapped_column(MONEY, nullable=True)
    change_given: Mapped[Optional[Decimal]] = mapped_column(MONEY, nullable=True)
    points_earned: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_migrated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    member: Mapped[Optional[Member]] = relationship()
    items: Mapped[list["SaleItem"]] = relationship(
        back_populates="sale", cascade="all, delete-orphan", order_by="SaleItem.product_id"
    )

    @property
    def customer_label(self) -> str:  # BR-19
        return self.member_id or "PUBLIC"

    @property
    def total(self) -> Decimal:
        return self.subtotal - (self.discount_amount or Decimal("0"))


class SaleItem(Base):
    __tablename__ = "sale_item"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_sale_item_qty"),)

    sale_id: Mapped[int] = mapped_column(ForeignKey("sale.id"), primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("product.id"), primary_key=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    # price at the time of sale (legacy showed today's price for old sales)
    unit_price: Mapped[Decimal] = mapped_column(MONEY, nullable=False)

    sale: Mapped[Sale] = relationship(back_populates="items")
    product: Mapped[Product] = relationship()

    @property
    def line_total(self) -> Decimal:
        return self.unit_price * self.quantity
