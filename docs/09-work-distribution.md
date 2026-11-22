# Work Distribution

Team of 2. Each member owns 6 refactorings (the rule is at least 3) and leads
at least one major phase. Both members must sign below. In the presentation,
each member explains and can change their own part.

| Member | Phase deliverables owned | Code owned | Refactorings | Tests owned | Signature |
|---|---|---|---|---|---|
| **Zain Ul Abdin Jadoon** (22i-2463) | Phase 3 Reverse Engineering & smell report (incl. `LegacyProbe`); Phase 5 Data Restructuring & migration; Testing chapter | `legacy-harness/`, `app/models.py`, `db.py`, `repositories/`, `events.py`, `app/__init__.py`, `services/__init__.py`, `domain/pricing.py`, `money.py`, `cart.py`, `services/checkout_service.py`, `receipt.py`, `web/checkout.py` + checkout/payment/receipt templates, `migration/` | R-01, R-02, R-04, R-09, R-10, R-11 | `test_golden_equivalence.py`, `test_migration.py`, `test_architecture.py`, pricing/money/cart parts of `test_domain.py`, checkout parts of `test_services.py` | ____________ |
| **Shafiq Ullah** (22i-2556) | Phase 1 Inventory Analysis; Phase 2 Document Restructuring; Phase 6 Forward Engineering write-up; Risk Register | `config.py`, `domain/discount_policy.py`, `services/discount_service.py`, `member_service.py`, `auth_service.py`, `catalog_service.py`, `inventory_service.py`, `report_service.py`, `security.py`, `web/` (all blueprints except checkout) + their templates and CSS | R-03, R-05, R-06, R-07, R-08, R-12 | discount parts of `test_domain.py`, member/discount/catalog/inventory/report/auth parts of `test_services.py`, `test_web.py` | ____________ |
| **Both** | Phase 4 refactoring log, slides, final report review | – | – | – | – |

## Phase ownership at a glance

| Phase | Lead | Support |
|---|---|---|
| 1 Inventory Analysis | Shafiq Ullah | Zain Ul Abdin Jadoon |
| 2 Document Restructuring | Shafiq Ullah | Zain Ul Abdin Jadoon |
| 3 Reverse Engineering | Zain Ul Abdin Jadoon | Shafiq Ullah |
| 4 Code Restructuring | Both (6 refactorings each) | – |
| 5 Data Restructuring | Zain Ul Abdin Jadoon | Shafiq Ullah |
| 6 Forward Engineering | Shafiq Ullah (web layer + write-up) | Zain Ul Abdin Jadoon (core + data layer) |
| Risk Register | Shafiq Ullah | Zain Ul Abdin Jadoon |
| Testing | Zain Ul Abdin Jadoon | Shafiq Ullah |
