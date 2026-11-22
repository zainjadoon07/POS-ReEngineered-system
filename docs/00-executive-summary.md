# Executive Summary

## What we were given

We were given an old **Point of Sale (POS)** system for a university souvenir
shop. It was written in 2016 in Java 8 with a Swing desktop window, and it kept
all its data in 11 plain text files. It worked, but it was hard to change, hard
to test, and it had some serious hidden bugs.

## What we did

We followed all six steps of the **Software Reengineering Process Model**:

| Step | What we did | Main result |
|---|---|---|
| 1. Inventory Analysis | Listed and sorted every file, library, script, data file, document and test | All 91 legacy files grouped into 52 assets (active / reusable / obsolete), with a dependency map |
| 2. Document Restructuring | Rebuilt the missing documents from the code | Architecture, class and sequence diagrams + 20 numbered business rules |
| 3. Reverse Engineering | Found what is wrong, and **proved** it by running the old code | 17 code smells, 13 data smells, 11 bugs (5 proven by running the code) |
| 4. Code Restructuring | 12 named refactorings, 6 by each team member | Logic split away from screens and files |
| 5. Data Restructuring | Designed a normalized database and moved the old data into it | 9 tables in 3NF, a migration script with a full report |
| 6. Forward Engineering | Built the new system | A layered Flask + SQLAlchemy web app with 91 tests |

## The biggest problems we found

1. **Lost customer history.** When the old app loaded its sales file, it turned
   every member's sale into a "PUBLIC" sale, and then saved that back. Member
   history was wiped out after one new sale (BUG-01).
2. **Crash when stock runs low** (BUG-02).
3. **Money stored as `double`**, giving values like $6.349999999 (BUG-05).
4. **Business rules hidden inside screens**, and the same rule written three
   different ways.
5. **Plain-text passwords** and no data checks at all.

## How we know the new system still works the same

We wrote a small Java program that runs the **real old code** on the sample
data and records its answers in a "golden file". Our 91 tests check that the
new system gives the **same** totals, discounts, loyalty points and stock
levels, to the cent. Where the old answer was a bug, the test checks that the
bug is gone.

## The new system

![Checkout screen](screenshots/1-checkout.jpg)

![Payment screen: 10% member discount, 20 points redeemed](screenshots/2-payment.jpg)

![Receipt saved in the database and shown again later](screenshots/3-receipt.jpg)

![Transaction report: old sales keep their member IDs](screenshots/4-transaction-report.jpg)

## Team

| Member | Student ID | Main areas |
|---|---|---|
| Zain Ul Abdin Jadoon | 22i-2463 | Reverse engineering, legacy probe, data restructuring, checkout and core architecture, testing |
| Shafiq Ullah | 22i-2556 | Inventory, legacy documentation, discounts/members/auth, web layer, forward engineering write-up, risk register |
