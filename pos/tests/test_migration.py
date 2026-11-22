"""Data migration tests (Phase 5)."""
import pytest
from sqlalchemy import func, select

from app.db import Database
from app.models import Category, Discount, Member, Product, Sale, SaleItem, StoreKeeper, Vendor
from migration.migrate_legacy import migrate
from tests.conftest import SAMPLE_DATA


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


def test_sample_data_counts():
    db = Database("sqlite://")
    report = migrate(db, SAMPLE_DATA)
    with db.session_scope() as s:
        assert {m.__name__: count(s, m) for m in
                (Category, Vendor, Product, Member, Discount, StoreKeeper, Sale, SaleItem)} == {
            "Category": 5, "Vendor": 4, "Product": 10, "Member": 11, "Discount": 5,
            "StoreKeeper": 2, "Sale": 3, "SaleItem": 4}
        assert len(s.get(Category, "MUG").vendors) == 4
        ang = s.get(Member, "R64565FG4")
        assert (ang.loyalty_points, ang.has_purchased) == (0, False)  # legacy -1
        assert s.get(Member, "F42563743156").has_purchased is True
        always = s.get(Discount, "MEMBER_FIRST")
        assert always.start_date is None and always.period_days is None and always.members_only
        assert s.get(Sale, 1).member_id == "F42563743156"  # BUG-01 fixed
        assert s.get(Sale, 2).member_id is None             # PUBLIC -> NULL
    assert any("R64565FG4" in i[1] and i[2] == "WARNING" for i in report.table("sale").issues)


def test_migration_refuses_to_run_twice():
    db = Database("sqlite://")
    migrate(db, SAMPLE_DATA)
    with pytest.raises(SystemExit, match="already has data"):
        migrate(db, SAMPLE_DATA)
    migrate(db, SAMPLE_DATA, reset=True)  # allowed with --reset


def write(folder, name, lines):
    (folder / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_broken_rows_are_reported_not_silently_dropped(tmp_path):
    write(tmp_path, "Category.dat", ["CLO,Clothing", "clo,Again", "TOYS,Too long", "mug,Mugs"])
    write(tmp_path, "Products.dat", [
        "CLO/1,Shirt,Nice,10,9.99,111,2,5",
        "CLO/1,Copy,Same id,1,1,112,1,1",
        "XXX/1,Ghost,No category,1,1,113,1,1",
        "MUG/1,Mug,Dup barcode,1,1,111,1,1",
        "PEN/1/1,Pen,Bad id,1,1,114,1,1",
        "MUG/2,Mug,Bad price,1,abc,115,1,1",
    ])
    write(tmp_path, "Members.dat", ["Ann,M1,-1", "Bob,M2,30", "Copy,M1,5"])
    write(tmp_path, "Discounts.dat", [
        "ok,Fine,ALWAYS,ALWAYS,10,A",
        "BADDATE,x,2014-99-01,3,10,A",
        "BADPCT,x,ALWAYS,ALWAYS,0,A",
        "BADWHO,x,ALWAYS,ALWAYS,5,Z",
    ])
    write(tmp_path, "Storekeepers.dat", ["Sam,pw1", "Sam,pw2"])
    write(tmp_path, "VendorsCLO.dat", ["V1,One", "V2,Two"])
    write(tmp_path, "VendorsMUG.dat", ["V1,Different text"])
    write(tmp_path, "VendorsZZZ.dat", ["V3,Three"])
    write(tmp_path, "Transactions.dat", [
        "1,CLO/1,M1,2,2020-01-01",
        "1,CLO/1,M2,1,2020-01-02",   # same sale, different member/date, same product
        "2,NOPE/9,PUBLIC,1,2020-01-03",
        "3,CLO/1,GHOST,1,2020-01-04",
        "4,CLO/1,PUBLIC,1,notadate",
    ])

    db = Database("sqlite://")
    report = migrate(db, tmp_path)
    text = report.as_text()

    for expected in ["duplicate ID 'CLO'", "'TOYS' is not 3 letters", "ID 'mug' changed to upper case",
                     "duplicate product ID 'CLO/1'", "category 'XXX' does not exist",
                     "duplicate barcode '111'", "bad product ID 'PEN/1/1'", "a number column is not valid",
                     "duplicate member ID 'M1'", "bad start date", "bad percent", "must be M or A",
                     "duplicate user 'Sam'", "different description", "category ZZZ does not exist",
                     "member/date differs", "same product twice", "unknown product 'NOPE/9'",
                     "no valid items", "unknown member 'GHOST'", "bad date 'notadate'"]:
        assert expected in text, expected

    with db.session_scope() as s:
        assert count(s, Category) == 2 and count(s, Product) == 1 and count(s, Member) == 2
        assert count(s, Discount) == 1 and s.get(Discount, "OK") is not None
        assert s.get(Sale, 1).items[0].quantity == 3
        assert s.get(Sale, 3).member_id is None
        assert s.get(Sale, 2) is None and s.get(Sale, 4) is None
