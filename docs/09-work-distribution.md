# Work Distribution

> **To do before hand-in:** replace "Member A/B/C" with real names and student
> IDs, check that the split matches who really did what, and have every member
> sign. Each member must be able to explain and change their own part in the
> presentation.

| Member | Phase deliverables owned | Code owned | Refactorings documented | Tests owned | Signature |
|---|---|---|---|---|---|
| **Member A** (name, ID) | Phase 3 Reverse Engineering & smell report; Testing chapter | `app/domain/pricing.py`, `money.py`, `cart.py`, `services/checkout_service.py`, `services/receipt.py`, `web/checkout.py` + checkout templates, `legacy-harness/LegacyProbe.java` | R-01, R-02, R-03, R-04 | `test_golden_equivalence.py`, pricing/money/cart parts of `test_domain.py` | ____________ |
| **Member B** (name, ID) | Phase 1 Inventory Analysis; Phase 2 Document Restructuring; Risk Register | `app/domain/discount_policy.py`, `services/discount_service.py`, `member_service.py`, `auth_service.py`, `config.py`, `web/discounts.py`, `web/members.py`, `web/auth.py` | R-05, R-06, R-07, R-08 | discount parts of `test_domain.py`, member/discount/auth parts of `test_services.py`, `test_web.py` | ____________ |
| **Member C** (name, ID) | Phase 5 Data Restructuring; Phase 6 Forward Engineering (architecture) | `app/models.py`, `db.py`, `repositories/`, `events.py`, `app/__init__.py`, `services/__init__.py`, `services/catalog_service.py`, `inventory_service.py`, `report_service.py`, `migration/` | R-09, R-10, R-11, R-12 | `test_migration.py`, `test_architecture.py`, catalog/inventory/report parts of `test_services.py` | ____________ |
| **All** | Presentation slides, final report review | – | – | – | – |

## Phase ownership at a glance

| Phase | Lead | Support |
|---|---|---|
| 1 Inventory Analysis | Member B | Member C |
| 2 Document Restructuring | Member B | Member A |
| 3 Reverse Engineering | Member A | Member B |
| 4 Code Restructuring | All (4 refactorings each) | – |
| 5 Data Restructuring | Member C | Member B |
| 6 Forward Engineering | Member C | Member A |
| Risk & Testing | Member B (risk), Member A (testing) | Member C |
