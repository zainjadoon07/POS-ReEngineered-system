"""Move the legacy .dat files into the new relational database.

    python -m migration.migrate_legacy --source ../legacy/data-sample
    python -m migration.migrate_legacy --source ../legacy/data-sample --db sqlite:///instance/pos.db --reset

Steps (order matters because of foreign keys):
  1. categories   2. vendors + links   3. products   4. members
  5. discounts    6. store keepers     7. sales + sale items

Every row is checked. Bad rows are NOT silently skipped (legacy did that,
DS-08). They are written into the migration report with the reason.
See docs/05-data-restructuring.md for the full mapping.
"""
import argparse
import re
import sys
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import func, select

from app.db import Database
from app.models import (Category, Discount, Member, Product, Sale, SaleItem, StoreKeeper,
                        Vendor)
from app.security import hash_password

PUBLIC = "PUBLIC"
ALWAYS = "ALWAYS"


@dataclass
class TableReport:
    read: int = 0
    imported: int = 0
    issues: list = field(default_factory=list)  # (line no / file, message, kind)

    def reject(self, where, message):
        self.issues.append((where, message, "REJECTED"))

    def fix(self, where, message):
        self.issues.append((where, message, "FIXED"))

    def warn(self, where, message):
        """Kept as it was, but a person should check it."""
        self.issues.append((where, message, "WARNING"))


@dataclass
class MigrationReport:
    tables: "OrderedDict[str, TableReport]" = field(default_factory=OrderedDict)

    def table(self, name) -> TableReport:
        return self.tables.setdefault(name, TableReport())

    def as_text(self) -> str:
        lines = ["Legacy data migration report", "=" * 28, "",
                 f"{'Table':<16}{'Read':>6}{'Imported':>10}{'Rejected':>10}{'Fixed':>7}{'Warning':>9}"]
        for name, t in self.tables.items():
            count = lambda kind: sum(1 for i in t.issues if i[2] == kind)
            lines.append(f"{name:<16}{t.read:>6}{t.imported:>10}{count('REJECTED'):>10}"
                         f"{count('FIXED'):>7}{count('WARNING'):>9}")
        lines += ["", "Details:"]
        for name, t in self.tables.items():
            for where, message, kind in t.issues:
                lines.append(f"  [{kind}] {name} {where}: {message}")
        return "\n".join(lines)


def read_rows(path: Path):
    """Yield (line number, list of trimmed fields). Same split rule as legacy
    Util.splitCsv (split on every comma, keep empty fields)."""
    if not path.exists():
        return
    with path.open(encoding="utf-8") as f:
        for number, raw in enumerate(f, start=1):
            raw = raw.rstrip("\r\n")
            if raw.strip() == "":
                continue
            yield number, [part.strip() for part in raw.split(",")]


def _int(text):
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def _money(text):
    try:
        value = Decimal(text)
        return value.quantize(Decimal("0.01")) if value.is_finite() else None
    except (InvalidOperation, TypeError):
        return None


class LegacyMigrator:
    def __init__(self, session, source: Path):
        self.s = session
        self.source = Path(source)
        self.report = MigrationReport()

    def run(self) -> MigrationReport:
        self.categories()
        self.vendors()
        self.products()
        self.members()
        self.discounts()
        self.store_keepers()
        self.sales()
        return self.report

    # 1 ---------------------------------------------------------------
    def categories(self):
        t = self.report.table("category")
        for n, row in read_rows(self.source / "Category.dat"):
            t.read += 1
            if len(row) < 2:
                t.reject(f"line {n}", "missing columns"); continue
            cid, name = row[0], row[1]
            if len(cid) != 3:
                t.reject(f"line {n}", f"ID '{cid}' is not 3 letters"); continue
            if cid != cid.upper():
                t.fix(f"line {n}", f"ID '{cid}' changed to upper case"); cid = cid.upper()
            if self.s.get(Category, cid):
                t.reject(f"line {n}", f"duplicate ID '{cid}'"); continue
            self.s.add(Category(id=cid, name=name))
            self.s.flush()
            t.imported += 1

    # 2 ---------------------------------------------------------------
    def vendors(self):
        t = self.report.table("vendor")
        links = self.report.table("category_vendor")
        for path in sorted(self.source.glob("Vendors*.dat")):
            m = re.fullmatch(r"Vendors([A-Z]{3})\.dat", path.name)
            if not m:
                links.reject(path.name, "file name does not match Vendors<CAT>.dat"); continue
            category = self.s.get(Category, m.group(1))
            if category is None:
                links.reject(path.name, f"category {m.group(1)} does not exist"); continue
            for n, row in read_rows(path):
                t.read += 1
                links.read += 1
                name, description = row[0], (row[1] if len(row) > 1 else "")
                vendor = self.s.scalar(select(Vendor).where(Vendor.name == name))
                if vendor is None:
                    vendor = Vendor(name=name, description=description)
                    self.s.add(vendor)
                    t.imported += 1
                elif vendor.description != description:
                    t.fix(f"{path.name} line {n}",
                          f"'{name}' has a different description here; kept the first one")
                if category not in vendor.categories:
                    vendor.categories.append(category)
                    links.imported += 1
                self.s.flush()
        dup = t.read - t.imported
        if dup:
            t.fix("all files", f"{dup} repeated vendor rows merged into {t.imported} vendors (DS-03)")

    # 3 ---------------------------------------------------------------
    def products(self):
        t = self.report.table("product")
        for n, row in read_rows(self.source / "Products.dat"):
            t.read += 1
            if len(row) < 8:
                t.reject(f"line {n}", "missing columns"); continue
            code, name, description = row[0], row[1], row[2]
            parts = code.upper().split("/")
            if len(parts) != 2 or _int(parts[1]) is None:
                t.reject(f"line {n}", f"bad product ID '{code}'"); continue
            category_id, seq_no = parts[0], _int(parts[1])
            if self.s.get(Category, category_id) is None:
                t.reject(f"line {n}", f"category '{category_id}' does not exist"); continue
            qty, price, barcode = _int(row[3]), _money(row[4]), row[5]
            threshold, order_qty = _int(row[6]), _int(row[7])
            if None in (qty, price, threshold, order_qty) or not barcode:
                t.reject(f"line {n}", "a number column is not valid"); continue
            if min(qty, threshold, order_qty) < 0 or price < 0:
                t.reject(f"line {n}", "negative value"); continue
            if self.s.scalar(select(Product).where(Product.category_id == category_id,
                                                   Product.seq_no == seq_no)):
                t.reject(f"line {n}", f"duplicate product ID '{code}'"); continue
            if self.s.scalar(select(Product).where(Product.barcode == barcode)):
                t.reject(f"line {n}", f"duplicate barcode '{barcode}'"); continue
            self.s.add(Product(category_id=category_id, seq_no=seq_no, name=name,
                               description=description, quantity=qty, unit_price=price,
                               barcode=barcode, reorder_threshold=threshold,
                               order_quantity=order_qty))
            self.s.flush()
            t.imported += 1

    # 4 ---------------------------------------------------------------
    def members(self):
        t = self.report.table("member")
        for n, row in read_rows(self.source / "Members.dat"):
            t.read += 1
            if len(row) < 3:
                t.reject(f"line {n}", "missing columns"); continue
            name, mid, points = row[0], row[1], _int(row[2])  # DS-07: name comes first
            if not mid:
                t.reject(f"line {n}", "blank member ID"); continue
            if self.s.get(Member, mid):
                t.reject(f"line {n}", f"duplicate member ID '{mid}'"); continue
            if points is None:
                t.fix(f"line {n}", f"points '{row[2]}' not a number; treated as new member")
                points = -1
            # DS-01: -1 meant "never bought". Now: 0 points + has_purchased = False
            has_purchased = points >= 0
            self.s.add(Member(id=mid, name=name, loyalty_points=max(points, 0),
                              has_purchased=has_purchased))
            self.s.flush()
            t.imported += 1

    # 5 ---------------------------------------------------------------
    def discounts(self):
        t = self.report.table("discount")
        for n, row in read_rows(self.source / "Discounts.dat"):
            t.read += 1
            if len(row) < 6:
                t.reject(f"line {n}", "missing columns"); continue
            code = row[0].upper()
            if self.s.get(Discount, code):
                t.reject(f"line {n}", f"duplicate code '{code}'"); continue
            start = None
            if row[2].upper() != ALWAYS:
                try:
                    start = datetime.strptime(row[2], "%Y-%m-%d").date()
                except ValueError:
                    t.reject(f"line {n}", f"bad start date '{row[2]}'"); continue
            period = None if row[3].upper() == ALWAYS else _int(row[3])
            if row[3].upper() != ALWAYS and (period is None or period < 0):
                t.reject(f"line {n}", f"bad period '{row[3]}'"); continue
            percent = _money(row[4])
            if percent is None or not (0 < percent <= 100):
                t.reject(f"line {n}", f"bad percent '{row[4]}'"); continue
            audience = row[5].upper()
            if audience not in ("M", "A"):
                t.reject(f"line {n}", f"applies-to must be M or A, got '{row[5]}'"); continue
            self.s.add(Discount(code=code, description=row[1], start_date=start,
                                period_days=period, percent=percent,
                                members_only=audience == "M"))
            self.s.flush()
            t.imported += 1

    # 6 ---------------------------------------------------------------
    def store_keepers(self):
        t = self.report.table("store_keeper")
        for n, row in read_rows(self.source / "Storekeepers.dat"):
            t.read += 1
            if len(row) < 2 or not row[0] or not row[1]:
                t.reject(f"line {n}", "missing name or password"); continue
            if self.s.scalar(select(StoreKeeper).where(StoreKeeper.username == row[0])):
                t.reject(f"line {n}", f"duplicate user '{row[0]}'"); continue
            self.s.add(StoreKeeper(username=row[0], password_hash=hash_password(row[1])))
            self.s.flush()
            t.imported += 1
        if t.imported:
            t.fix("all rows", f"{t.imported} plain-text passwords replaced by salted hashes (DS-06)")

    # 7 ---------------------------------------------------------------
    def sales(self):
        t = self.report.table("sale")
        items = self.report.table("sale_item")
        groups = OrderedDict()  # DS-02: lines of one sale are grouped by ID
        for n, row in read_rows(self.source / "Transactions.dat"):
            items.read += 1
            if len(row) < 5:
                items.reject(f"line {n}", "missing columns"); continue
            sale_id, qty = _int(row[0]), _int(row[3])
            if sale_id is None or sale_id <= 0:
                items.reject(f"line {n}", f"bad transaction ID '{row[0]}'"); continue
            groups.setdefault(sale_id, []).append((n, row, qty))

        for sale_id, rows in groups.items():
            t.read += 1
            first_n, first, _ = rows[0]
            member_id, day = first[2], first[4]
            for n, row, _ in rows[1:]:
                if row[2] != member_id or row[4] != day:
                    t.fix(f"transaction {sale_id} line {n}",
                          "member/date differs from the first line; used the first line")
            try:
                sold_at = datetime.strptime(day, "%Y-%m-%d")
            except ValueError:
                t.reject(f"transaction {sale_id}", f"bad date '{day}'")
                items.issues.extend((f"line {n}", "parent sale rejected", "REJECTED") for n, _, _ in rows)
                continue

            member = None
            if member_id.upper() != PUBLIC:  # BUG-01 fix: legacy had this check upside down
                member = self.s.get(Member, member_id)
                if member is None:
                    t.fix(f"transaction {sale_id}", f"unknown member '{member_id}'; saved as PUBLIC")
                elif not member.has_purchased:
                    # DS-09: Members.dat says "never bought" but here is a sale.
                    # We do NOT change it: the -1 is what decides the legacy
                    # discount (MEMBER_FIRST), so changing it would change
                    # what the customer pays. A person must decide.
                    t.warn(f"transaction {sale_id}",
                           f"member {member_id} has -1 points (never bought) but owns this "
                           "sale; kept as new member, please review")

            sale = Sale(id=sale_id, member_id=member.id if member else None, sold_at=sold_at,
                        subtotal=Decimal("0.00"), is_migrated=True)
            subtotal = Decimal("0.00")
            for n, row, qty in rows:
                parts = row[1].upper().split("/")
                product = None
                if len(parts) == 2 and _int(parts[1]) is not None:
                    product = self.s.scalar(select(Product).where(
                        Product.category_id == parts[0], Product.seq_no == _int(parts[1])))
                if product is None:
                    items.reject(f"line {n}", f"unknown product '{row[1]}'"); continue
                if qty is None or qty <= 0:
                    items.reject(f"line {n}", f"bad quantity '{row[3]}'"); continue
                existing = next((i for i in sale.items if i.product_id == product.id), None)
                if existing:
                    existing.quantity += qty
                    items.fix(f"line {n}", "same product twice in one sale; quantities added")
                else:
                    # legacy never saved the price paid; best guess is today's price
                    sale.items.append(SaleItem(product_id=product.id, quantity=qty,
                                               unit_price=product.unit_price))
                subtotal += product.unit_price * qty
                items.imported += 1
            if not sale.items:
                t.reject(f"transaction {sale_id}", "no valid items"); continue
            sale.subtotal = subtotal
            self.s.add(sale)
            self.s.flush()
            t.imported += 1
        if t.imported:
            t.fix("all rows", "price paid, discount, cash and points were never saved by "
                              "legacy; sales marked is_migrated and unit price = current price")


def migrate(db: Database, source: Path, reset: bool = False) -> MigrationReport:
    if reset:
        db.drop_schema()
    db.create_schema()
    with db.session_scope() as session:
        if session.scalar(select(func.count()).select_from(Category)):
            raise SystemExit("Database already has data. Use --reset to start again.")
        report = LegacyMigrator(session, source).run()
    return report


def main(argv=None):
    from app.config import Config, INSTANCE_DIR

    parser = argparse.ArgumentParser(description="Migrate legacy .dat files into SQL")
    parser.add_argument("--source", required=True, help="folder with the legacy .dat files")
    parser.add_argument("--db", default=Config.DATABASE_URL, help="SQLAlchemy database URL")
    parser.add_argument("--reset", action="store_true", help="drop all tables first")
    parser.add_argument("--report", help="also save the report to this file")
    args = parser.parse_args(argv)

    INSTANCE_DIR.mkdir(exist_ok=True)
    report = migrate(Database(args.db), Path(args.source), reset=args.reset)
    text = report.as_text()
    print(text)
    if args.report:
        Path(args.report).write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
