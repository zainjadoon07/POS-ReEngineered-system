# Phase 6 – Forward Engineering (Reengineered System Documentation)

## 6.1 What we built

We rebuilt the souvenir shop POS as a **web app**. It keeps every feature and
every business rule of the old Java app (BR-01 to BR-20), but the inside is
organized in clean layers. Shop staff open it in a web browser.

| Item | Legacy | Reengineered |
|---|---|---|
| Language | Java 8 | Python 3.11+ |
| UI | Swing desktop window | Web pages (Flask + Jinja templates) |
| Business logic | Mixed into managers and dialogs | Service layer + pure domain classes |
| Storage | 11 `.dat` text files | Relational database (SQLite by default) via SQLAlchemy ORM |
| Tests | 45 JUnit 4 tests, no runner set up | 91 pytest tests, one command |
| Start-up | `run.bat` with a hard-coded Java path | `python run.py` on any OS |

## 6.2 Technology choices and why

| Choice | Why we picked it | Other options we thought about |
|---|---|---|
| **Python 3** | Short, easy-to-read code; the whole team knows it; great testing tools. `Decimal` gives exact money math out of the box. | Java + Spring Boot (closer to the legacy code, but much more setup and boilerplate for a small app); C# + ASP.NET (Windows-focused). |
| **Flask** (web framework) | Small and simple. It does not force a big structure on us, so *we* can show the layered design clearly. Easy to test with its test client. | Django (comes with its own ORM, admin and structure – more "magic", harder to show our own layers); FastAPI (best for APIs, but we need HTML pages). |
| **Jinja2 templates** | Comes with Flask; plain HTML with small placeholders. Works on any device with a browser. | A JavaScript front-end (React) – more modern, but a whole second project to build and test. |
| **SQLAlchemy 2.0** (ORM) | Maps Python classes to tables, supports the Repository pattern well, works with SQLite, PostgreSQL and MySQL with the same code. | Raw SQL (more code, easy to make mistakes); Django ORM (tied to Django). |
| **SQLite** | No server to install – the database is one file. Supports foreign keys, `CHECK` rules and transactions, which is everything the shop needs. | PostgreSQL / MySQL – better for many tills at once. Because of the ORM, switching is one setting: `POS_DATABASE_URL=postgresql://...`. |
| **pytest** | Simple `assert` tests, fixtures for a fresh database per test, parametrized tests for many cases. | `unittest` (more boilerplate). |
| **werkzeug.security** | Salted, slow password hashes (scrypt). Already installed with Flask. | bcrypt (extra package). |

## 6.3 Improved architecture

### Layer diagram

```mermaid
graph TB
    subgraph P["Presentation layer  (app/web)"]
        direction LR
        T["Jinja templates<br/>(Views)"]
        C["Flask blueprints<br/>(Controllers)"]
    end
    subgraph B["Business logic layer"]
        direction LR
        S["Services  (app/services)<br/>Auth · Catalog · Member · Discount<br/>Inventory · Checkout · Report"]
        D["Domain  (app/domain)<br/>PricingCalculator · DiscountPolicy<br/>Cart · Money"]
        E["EventBus  (app/events.py)<br/>+ ReceiptPrinter listener"]
    end
    subgraph DA["Data access layer"]
        direction LR
        R["Repositories  (app/repositories)"]
        M["ORM entities  (app/models.py)"]
        DB[("SQLite / PostgreSQL")]
    end
    CFG["Config  (app/config.py)"] -.-> S
    CFG -.-> D
    C --> S
    C --> T
    S --> D
    S --> R
    S --> E
    R --> M
    M --> DB
```

**Rules between layers** (checked automatically by `tests/test_architecture.py`):

| Layer | May use | May **not** use |
|---|---|---|
| `web` (controllers) | services, domain helpers | repositories, database, SQL |
| `services` | domain, repositories, events | Flask, web |
| `domain` | only Python itself | Flask, SQLAlchemy, models, services |
| `repositories` | models, SQLAlchemy | services, web, Flask |

### Package diagram

```text
pos/
├── run.py                     start the web server
├── schema.sql                 readable copy of the database schema
├── app/
│   ├── __init__.py            create_app() – the application factory
│   ├── config.py              all settings (DB URL, point value, special codes)
│   ├── db.py                  Database: engine + session (unit of work)
│   ├── models.py              ORM entities = tables
│   ├── errors.py              ValidationError, NotFoundError, BusinessRuleError
│   ├── events.py              EventBus (Observer)
│   ├── security.py            password hashing
│   ├── domain/                pure rules: pricing, discount_policy, cart, money
│   ├── repositories/          one Repository per table group
│   ├── services/              one service per feature + Services container
│   └── web/                   blueprints (controllers), templates, CSS
├── migration/
│   ├── migrate_legacy.py      .dat files  →  database
│   └── schema_sql.py          writes schema.sql from the models
└── tests/                     91 tests + golden file from the legacy code
```

### Class diagram (business layer)

```mermaid
classDiagram
    class Services {
        +auth: AuthService
        +catalog: CatalogService
        +members: MemberService
        +discounts: DiscountService
        +inventory: InventoryService
        +checkout: CheckoutService
        +reports: ReportService
    }
    class CheckoutService {
        +add_item(cart, code, qty)
        +set_member(cart, member_id)
        +quote(cart, points, paid) Quote
        +check_redeem_input(cart, text) int
        +complete_sale(cart, points, paid) SaleResult
    }
    class PricingCalculator {
        +point_value
        +dollars_per_point
        +calculate(lines, ...) PriceBreakdown
        +max_redeemable(total, points) int
    }
    class DiscountPolicy {
        +is_active(discount, today) bool
        +best_for(discounts, customer, today)
    }
    class EligibilityRule {
        <<interface>>
        +allows(customer) bool
    }
    class EventBus {
        +subscribe(name, listener)
        +publish(name, payload)
    }
    class Repository~T~ {
        +get(key)
        +add(entity)
        +list_all()
    }
    Services o-- CheckoutService
    CheckoutService --> PricingCalculator
    CheckoutService --> DiscountService
    CheckoutService --> InventoryService
    CheckoutService --> MemberService
    CheckoutService --> EventBus
    DiscountService --> DiscountPolicy
    DiscountPolicy --> EligibilityRule
    EligibilityRule <|.. EveryoneRule
    EligibilityRule <|.. MembersOnlyRule
    EligibilityRule <|.. FirstPurchaseRule
    EligibilityRule <|.. SubsequentPurchaseRule
    Repository <|-- ProductRepository
    Repository <|-- MemberRepository
    Repository <|-- SaleRepository
    InventoryService --> ProductRepository
    InventoryService --> EventBus
```

### Checkout flow in the new system

```mermaid
sequenceDiagram
    actor SK as Store keeper
    participant W as checkout blueprint
    participant CS as CheckoutService
    participant DS as DiscountService
    participant PC as PricingCalculator
    participant MS as MemberService
    participant IS as InventoryService
    participant DB as Database session
    participant EB as EventBus

    SK->>W: POST /checkout/add (code, qty)
    W->>CS: add_item(cart, code, qty)
    SK->>W: POST /checkout/payment (points, cash)
    W->>CS: check_redeem_input + parse_payment
    SK->>W: POST /checkout/confirm
    W->>CS: complete_sale(cart, points, cash)
    CS->>DS: best_for(member)
    CS->>PC: calculate(lines, discount, points, cash)
    CS->>CS: fully paid? stock still there?
    CS->>MS: apply_sale_points(member, redeemed, earned)
    CS->>IS: deduct(product, qty)  (publishes stock_low)
    CS->>DB: add Sale + SaleItems
    CS->>EB: publish sale_completed
    EB-->>EB: ReceiptPrinter prints text receipt
    W->>DB: commit (all or nothing)
    W-->>SK: redirect to /sales/{id}/receipt
```

## 6.4 Design patterns used

| Pattern | Where | What problem it solves |
|---|---|---|
| **MVC** | `app/web` (controllers), `templates` (views), services + entities (model) | Screens do not contain rules (fixes CS-04). |
| **Layered architecture** | presentation → business → data access | Each layer can change on its own (fixes CS-01). |
| **Repository** | `app/repositories` | One place for all data access (fixes CS-03). |
| **Unit of Work** | `Database.session_scope()` and one session per web request | A sale, its stock change and its point change are saved together (fixes DS-13). |
| **Service Layer** | `app/services` | Every rule has one home, called by any screen. |
| **Strategy** | `EligibilityRule` classes in `discount_policy.py` | New discount kinds without editing `if` chains (R-06). |
| **Observer** | `EventBus`, `ReceiptPrinter`, low-stock logger | Services do not depend on who listens (R-11). |
| **Factory** | `create_app()`, `Services(...)` | Build the whole system from config; easy test setup (R-10). |
| **Singleton (per app)** | one `Database` and one `EventBus` per app in `app.extensions` | Everyone shares the same connection pool and listeners. (Legacy `PublicCustomer` was a classic singleton; we replaced it with `member_id = NULL`.) |
| **Value Object** | `PriceBreakdown`, `Line`, `CustomerProfile` (frozen dataclasses) | Results cannot be changed by mistake after they are calculated. |

## 6.5 Mapping old components to new ones

| Legacy component | New component(s) |
|---|---|
| `StoreApplication.main` | `app/__init__.py: create_app()`, `app/services/__init__.py: Services`, `run.py` |
| `MainFrame`, `FeaturePanel` | `templates/base.html` (top menu) |
| `LoginPanel` + `StoreKeeperManager` | `web/auth.py` + `AuthService` + `StoreKeeperRepository` |
| `CategoryPanel` + `CategoryManager` | `web/catalog.py: categories()` + `CatalogService` + `CategoryRepository` |
| `ProductPanel` + `ProductManager` (add, IDs) | `web/catalog.py: products()` + `CatalogService.add_product` + `ProductRepository.next_seq_no` |
| `InventoryPanel` + `ProductManager` (understock, purchase order) | `web/inventory.py` + `InventoryService` |
| `MemberPanel` + `MemberManager` | `web/members.py` + `MemberService` + `MemberRepository` |
| `DiscountPanel` + `DiscountManager` + `Discount.isDiscountAvailable` | `web/discounts.py` + `DiscountService` + `DiscountPolicy` |
| `CheckoutPanel` | `web/checkout.py: cart/add_item/set_member` + `Cart` |
| `ConfirmPaymentDialog` | `web/checkout.py: payment()` + `payment.html` + `CheckoutService.quote` + `PricingCalculator` |
| `Transaction`, `TransactionItem` | `Sale`, `SaleItem` entities; `PriceBreakdown` value object |
| `TransactionManager.addTransaction` | `CheckoutService.complete_sale` |
| `ReceiptDialog` + `ReceiptPrinter` + `Printer` | `receipt.html` + `services/receipt.py: receipt_text, ReceiptPrinter` |
| `ReportPanel` + 4 table models | `web/reports.py` + `ReportService` + `SaleRepository.items_between` |
| `VendorManager`, `Vendor` | `Vendor` entity + `category_vendor` link, shown in the Category report |
| `Customer`, `PublicCustomer`, `Member` | `Member` entity; public = `member_id NULL`; `CustomerProfile` |
| `Util` (dates, parse, format) | `domain/money.py`, service input parsers |
| `.dat` files + `load()/store()` | SQL tables + `migration/migrate_legacy.py` |
| `test/*` JUnit tests | `pos/tests/*` pytest tests + golden file |
| `compile.bat`, `setenv.bat`, `run.bat`, `submission.*` | `requirements.txt`, `run.py`, `README.md` |
| `printer/AdhesiveLabelPrinter` | removed (dead code) |

## 6.6 Legacy vs reengineered architecture – comparison

| Quality | Legacy | Reengineered | Evidence |
|---|---|---|---|
| Separation of concerns | 2 tiers; managers mix rules + files + Swing | 3 layers + domain; one job per class | `test_architecture.py` passes |
| Business rules location | Spread over managers **and** GUI dialogs | Only in `services/` and `domain/` | Refactorings R-01, R-03 |
| Data storage | Flat text files, whole-file rewrite | Normalized SQL, transactions, FK/CHECK rules | Phase 5, `schema.sql` |
| Data integrity | None; bad lines skipped silently | Constraints + migration report | `test_database_rejects_negative_stock`, `test_broken_rows_are_reported_not_silently_dropped` |
| Money accuracy | `double` | `Decimal` / `NUMERIC(10,2)` | `test_money_is_exact_where_legacy_double_was_not` |
| Error handling | `printStackTrace`, silent `false` | Typed exceptions shown to the user, rollback | R-08 |
| Configuration | Hard-coded paths and constants | `config.py` + environment variables | R-05, R-10 |
| Testability | Managers need real files; checkout untested | Fresh in-memory DB per test; fixed clock | 91 tests in ~5 s |
| Security | Plain-text passwords; no session | Salted hashes; login on every page; CSRF tokens | `test_every_page_needs_login`, `test_form_without_csrf_token_is_refused` |
| Access | One Windows PC | Any device with a browser | – |
| History | Receipts lost after the dialog closed | Every receipt can be reopened from the report | `/sales/<id>/receipt` |
| Known bugs | BUG-01 … BUG-11 | All fixed or flagged (BUG-11 is a data warning) | Section 4.3 |

## 6.7 How to run it

```bash
python -m venv .venv
.venv/Scripts/activate            # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r pos/requirements.txt
cd pos
python -m migration.migrate_legacy --source ../legacy/data-sample --reset
python run.py                      # open http://127.0.0.1:5000
python -m pytest                   # run all tests
```

Log in with a store keeper from the legacy sample data (`Storekeepers.dat`).

Settings (environment variables):

| Variable | Default | Meaning |
|---|---|---|
| `POS_DATABASE_URL` | `sqlite:///pos/instance/pos.db` | Any SQLAlchemy URL |
| `POS_SECRET_KEY` | `dev-only-change-me` | **Must** be changed for real use (signs the session cookie) |
| `POS_POINT_VALUE` | `5` | Dollars one loyalty point is worth (legacy rule) |
| `POS_DOLLARS_PER_POINT` | `10` | Dollars spent to earn one point (legacy rule) |

## 6.8 Things we kept on purpose (no new features)

- Same features, same screens (one page per old panel).
- Same messages where possible ("Insufficient Amount", "Product ID is not
  valid", "Category ID must be three letter code" …).
- Same odd rules (1 point = $5, points earned before discount) – now
  configurable instead of changed.
- Same product codes (`CLO/1`) and transaction numbers (next sale is still 4).
- Purchase orders still "arrive at once" like before.

Small additions are only where they protect data or fix a bug: receipts can be
reopened (the data is now saved), input checks that used to be silent now show
a message, and vendors are visible in the category report (they were loaded but
never shown).
