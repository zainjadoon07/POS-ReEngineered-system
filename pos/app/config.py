"""Application settings.

Legacy problem (CS-09, CS-13): file paths and business constants were
hard-coded in StoreApplication and TransactionManager. Here they live in one
place and can be changed with environment variables, without touching code.
"""
import os
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = BASE_DIR / "instance"


class Config:
    SECRET_KEY = os.environ.get("POS_SECRET_KEY", "dev-only-change-me")
    DATABASE_URL = os.environ.get(
        "POS_DATABASE_URL", f"sqlite:///{(INSTANCE_DIR / 'pos.db').as_posix()}"
    )
    TESTING = False

    # Loyalty rules kept from the legacy system (BR-12, BR-14).
    # Legacy: TransactionManager.POINT_TO_DOLLAR = 5  -> 1 point is worth $5
    POINT_VALUE = Decimal(os.environ.get("POS_POINT_VALUE", "5"))
    # Legacy: TransactionManager.DOLLAR_TO_POINT = 10 -> earn 1 point per $10
    DOLLARS_PER_POINT = Decimal(os.environ.get("POS_DOLLARS_PER_POINT", "10"))

    # Special discount codes with extra rules (BR-09). Legacy had these as
    # magic strings inside DiscountManager (CS-06).
    FIRST_PURCHASE_CODE = "MEMBER_FIRST"
    SUBSEQUENT_PURCHASE_CODE = "MEMBER_SUBSEQ"


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test"
    DATABASE_URL = "sqlite://"  # brand-new in-memory database for each app
