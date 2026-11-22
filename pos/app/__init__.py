"""Application factory.

create_app() wires the whole system together: config -> database -> event
bus + listeners -> web routes. This replaces StoreApplication.main() (CS-09).
Tests call create_app(TestConfig) to get a fresh app with an empty
in-memory database.
"""
import logging

from flask import Flask

from app.config import INSTANCE_DIR, Config
from app.db import Database
from app.events import EventBus
from app.services.receipt import ReceiptPrinter

log = logging.getLogger("pos")


def create_app(config=Config, database: Database = None) -> Flask:
    app = Flask(__name__, template_folder="web/templates", static_folder="web/static")
    app.config.from_object(config)
    app.config["POS_CONFIG"] = config

    if database is None:
        if config.DATABASE_URL.startswith("sqlite:///"):
            INSTANCE_DIR.mkdir(exist_ok=True)
        database = Database(config.DATABASE_URL)
    database.create_schema()

    # Observer pattern: listeners react to things the services announce
    events = EventBus()
    printer = ReceiptPrinter(config.POINT_VALUE, config.DOLLARS_PER_POINT)
    events.subscribe("sale_completed", printer)
    events.subscribe("stock_low", lambda product: log.warning(
        "Low stock: %s has %s left (threshold %s)",
        product.code, product.quantity, product.reorder_threshold))

    app.extensions["pos_db"] = database
    app.extensions["pos_events"] = events
    app.extensions["pos_receipt_printer"] = printer

    from app.web import register_web
    register_web(app)
    return app
