# Testing – Proving the New System Works Like the Old One

## 8.1 Our testing idea in one picture

```mermaid
graph LR
    L["Legacy Java classes<br/>(unchanged)"] -->|LegacyProbe runs them<br/>on sample data| G["legacy_golden.json<br/>(recorded answers)"]
    G -->|same scenarios| N["New Python services"]
    N --> C{"Same totals, discounts,<br/>points, stock?"}
    C -->|yes| P[Test passes]
    C -->|no| F[Test fails]
```

This is called **characterization testing** (or golden-master testing). We do
not just *think* the new system works the same – we run the old code and the
new code on the same inputs and compare.

## 8.2 Test suite overview

Run all tests with:

```bash
cd pos
python -m pytest
```

| File | Tests | What it checks |
|---|---|---|
| `test_golden_equivalence.py` | 14 | New system gives the **same answers** as the legacy code for 6 checkout scenarios, discount choice, product IDs, purchase orders and login. Bug scenarios check the bug is **gone**. |
| `test_domain.py` | 30 | Pure rules: money parsing, pricing, points, discount dates and eligibility, cart. No database. |
| `test_services.py` | 28 | Every service rule with a real in-memory database, plus "all or nothing" saving. |
| `test_migration.py` | 3 | Sample migration counts; refuses to run twice; a broken data set is reported line by line. |
| `test_web.py` | 10 | Login, CSRF, every page loads, full member checkout, errors shown, purchase order. |
| `test_architecture.py` | 6 | Layer import rules, no `print`/bare `except`, `schema.sql` is up to date. |
| **Total** | **91** | All pass in about 5 seconds (see [`evidence/test-run.txt`](evidence/test-run.txt)). |

Every test gets a **fresh in-memory database**, a fixed "today" and a fixed
clock, so tests never depend on each other or on the real date.

## 8.3 Golden scenarios (legacy vs new)

These numbers come from running the **legacy Java code**. The new system must
match every one of them.

| Scenario | Customer | Items | Discount | Subtotal | Total | Points used | Cash | Change | Points after | Result |
|---|---|---|---|---|---|---|---|---|---|---|
| G1 | Public | CLO/1×2, MUG/1×3 | none | $73.65 | $73.65 | 0 | $80.00 | $6.35 | – | ✔ same |
| G2 | Ang Lee (new) | STA/1×4 | MEMBER_FIRST 20% | $23.00 | $18.40 | 0 | $20.00 | $1.60 | 2 | ✔ same |
| G3 | Yan Martel | CLO/2×10 | MEMBER_SUBSEQ 10% | $125.00 | $112.50 | 20 | $12.50 | $0.00 | 142 | ✔ same |
| G4 | Suraj Sharma | SNA/2×7 | MEMBER_SUBSEQ 10% | $7.00 | $6.30 | 5 → **1** (capped) | $1.30 | $0.00 | 249 | ✔ same |
| G5 | Public | STA/2×1 | none | $3.15 | $3.15 | 0 | $3.00 | – | – | ✔ same error "Insufficient Amount" |
| G6 | Public | SNA/1×2 + SNA/1×3 | none | $10.00 | $10.00 | 0 | $10.00 | $0.00 | – | ✔ merged into 1 line |

Other golden checks: best discount for public / new / old member (with and
without an "everyone 15%" discount, a future discount and one ending today),
next product ID `MUG/3`, duplicate barcode message, 4-letter category message,
purchase order 20 → 170, and four login cases.

## 8.4 Rule coverage

| Rule | Tests |
|---|---|
| BR-01 login | `test_login_matches_legacy`, `test_wrong_password_is_refused`, `test_passwords_are_not_stored_in_plain_text` |
| BR-02 category ID | `test_category_rules`, `test_category_is_saved_upper_case`, `test_product_rules_match_legacy` |
| BR-03 member ID | `test_member_rules` |
| BR-04 product ID / barcode | `test_product_id_is_next_number_in_category`, `test_product_rules_match_legacy`, `test_product_needs_real_category` |
| BR-05 understock | `test_understock_is_at_or_below_threshold` |
| BR-06 purchase order | `test_purchase_order_matches_legacy`, `test_order_more_needs_a_selection_and_skips_healthy_products`, `test_inventory_purchase_order` |
| BR-07 discount code | `test_discount_code_is_upper_case_and_blank_dates_mean_always`, `test_discount_input_checks` |
| BR-08 discount dates | `test_discount_active_dates` (6 cases), `test_expired_discount_is_ignored` |
| BR-09 best discount | `test_discount_choice_matches_legacy`, `test_first_purchase_discount_only_for_new_members`, `test_highest_percent_wins_and_first_wins_a_tie` |
| BR-10 cart | `test_cart_*`, `test_checkout_input_errors`, G6 |
| BR-11 subtotal / discount | `test_subtotal_discount_and_total`, G1–G6 |
| BR-12 redeem | `test_points_are_capped_so_they_never_become_change`, `test_max_redeemable_*`, `test_redeem_input_rules`, G3, G4 |
| BR-13 payment | `test_parse_payment_*`, `test_balance_and_change`, G5, `test_insufficient_payment_shows_error` |
| BR-14 earn points | `test_points_earned_use_subtotal_before_discount_and_round_down`, G2, G3 |
| BR-15 stock deducted | G1–G6 (`stock_after`) |
| BR-16 low-stock alert | `test_low_stock_products_are_reported_after_sale`, `test_inventory_purchase_order` |
| BR-17 next transaction ID | G1–G6 (`transaction_id == 4`) |
| BR-18 report dates | `test_report_dates_are_inclusive_and_checked`, `test_todays_sales_show_in_todays_report` |
| BR-19 public sale | `test_member_sales_keep_their_member` |
| BR-20 vendors | `test_sample_data_counts` |

## 8.5 Manual test in the browser

We also clicked through the app in a browser on the migrated sample data:
logged in, rang up 10 × CLO/2 for member F42563743156, redeemed 20 points,
paid $12.50, and confirmed. The receipt showed transaction 4, change $0.00 and
a point balance of 142 – the same as golden scenario G3. The transaction report
showed the member ID on the old sales 1 and 3 (BUG-01 fixed).

## 8.6 How to refresh the golden file

Only needed if the legacy code or sample data changes. You need a JDK.

```bash
bash legacy-harness/run_probe.sh
```
