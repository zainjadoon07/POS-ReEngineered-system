"""Business Logic layer (service layer).

`Services` builds every service for one unit of work (one database session).
This replaces StoreApplication.main(), which built every manager by hand
with hard-coded file paths (CS-09). Because the session and config are passed
in, tests can give it an in-memory database.
"""
from app.domain.discount_policy import DiscountPolicy
from app.domain.pricing import PricingCalculator
from app.events import EventBus
from app.repositories import (CategoryRepository, DiscountRepository, MemberRepository,
                              ProductRepository, SaleRepository, StoreKeeperRepository)
from app.services.auth_service import AuthService
from app.services.catalog_service import CatalogService
from app.services.checkout_service import CheckoutService
from app.services.discount_service import DiscountService
from app.services.inventory_service import InventoryService
from app.services.member_service import MemberService
from app.services.report_service import ReportService


class Services:
    def __init__(self, session, config, events: EventBus = None, today=None, clock=None):
        self.session = session
        self.events = events or EventBus()
        categories = CategoryRepository(session)
        products = ProductRepository(session)
        members = MemberRepository(session)
        discounts = DiscountRepository(session)
        sales = SaleRepository(session)

        self.calculator = PricingCalculator(config.POINT_VALUE, config.DOLLARS_PER_POINT)
        policy = DiscountPolicy(config.FIRST_PURCHASE_CODE, config.SUBSEQUENT_PURCHASE_CODE)

        self.auth = AuthService(StoreKeeperRepository(session))
        self.catalog = CatalogService(categories, products)
        self.members = MemberService(members)
        self.discounts = (DiscountService(discounts, policy, today) if today
                          else DiscountService(discounts, policy))
        self.inventory = InventoryService(products, self.events)
        checkout_args = dict(catalog=self.catalog, members=self.members,
                             discounts=self.discounts, inventory=self.inventory,
                             sales=sales, calculator=self.calculator, events=self.events)
        if clock:
            checkout_args["clock"] = clock
        self.checkout = CheckoutService(**checkout_args)
        self.reports = ReportService(categories, products, members, sales)
