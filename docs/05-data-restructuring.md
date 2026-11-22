# Phase 5 – Data Restructuring

## 5.1 Goal

The old system kept its data in 11 text files (see Phase 2, section 2.7, and
data smells DS-01 to DS-13 in Phase 3). In this phase we:

1. Designed a new **relational database** (tables with keys and links).
2. **Normalized** it, so each fact is stored in one place only.
3. Wrote a **migration script** that moves the old data into the new database,
   checks every row, and writes a report of everything it fixed or rejected.

We picked **SQLite** for the database and **SQLAlchemy** as the ORM (a library
that maps Python classes to tables). The reasons are in the Forward
Engineering chapter. Because we use an ORM, moving to PostgreSQL or MySQL
later only means changing one setting (`POS_DATABASE_URL`).

## 5.2 New database schema (ER diagram)

```mermaid
erDiagram
    CATEGORY ||--o{ PRODUCT : "has"
    CATEGORY ||--o{ CATEGORY_VENDOR : ""
    VENDOR   ||--o{ CATEGORY_VENDOR : "supplies"
    MEMBER   |o--o{ SALE : "makes"
    DISCOUNT |o--o{ SALE : "used in"
    SALE     ||--|{ SALE_ITEM : "contains"
    PRODUCT  ||--o{ SALE_ITEM : "sold as"

    CATEGORY {
        varchar3 id PK "e.g. CLO, always 3 letters"
        varchar name
    }
    VENDOR {
        int id PK
        varchar name UK
        varchar description
    }
    CATEGORY_VENDOR {
        varchar3 category_id PK,FK
        int vendor_id PK,FK
    }
    PRODUCT {
        int id PK
        varchar3 category_id FK
        int seq_no "CLO/1 -> seq_no 1"
        varchar name
        varchar description
        int quantity "CHECK >= 0"
        numeric unit_price "exact cents"
        varchar barcode UK
        int reorder_threshold
        int order_quantity
    }
    MEMBER {
        varchar id PK
        varchar name
        int loyalty_points "CHECK >= 0"
        bool has_purchased "replaces -1"
    }
    DISCOUNT {
        varchar code PK
        varchar description
        date start_date "NULL = always"
        int period_days "NULL = no end"
        numeric percent "0 < p <= 100"
        bool members_only "replaces M / A"
    }
    STORE_KEEPER {
        int id PK
        varchar username UK
        varchar password_hash "salted hash"
    }
    SALE {
        int id PK
        varchar member_id FK "NULL = PUBLIC"
        datetime sold_at
        numeric subtotal
        varchar discount_code FK
        numeric discount_percent
        numeric discount_amount
        int points_redeemed
        numeric redeem_value
        numeric amount_paid
        numeric change_given
        int points_earned
        bool is_migrated
    }
    SALE_ITEM {
        int sale_id PK,FK
        int product_id PK,FK
        int quantity "CHECK > 0"
        numeric unit_price "price at time of sale"
    }
```

The full SQL is in [`pos/schema.sql`](../pos/schema.sql). It is generated from
the ORM models (`pos/app/models.py`), and a test fails if the two ever differ.

## 5.3 Normalization, step by step

### Example 1 – Transactions.dat

The old file has one line per item:

| transactionId | productId | memberId | qty | date |
|---|---|---|---|---|
| 1 | CLO/1 | F42563743156 | 2 | 2013-09-28 |
| 1 | MUG/1 | F42563743156 | 3 | 2013-09-28 |

- **1NF (one value per cell, has a key):** already true. The key is
  (transactionId, productId).
- **2NF (no column depends on only part of the key):** **broken.** `memberId`
  and `date` depend only on `transactionId`, not on the product. That is why
  they repeat. **Fix:** split into `sale` (one row per sale: member, date) and
  `sale_item` (one row per product in the sale: qty, price).
- **3NF (no column depends on another non-key column):** the product's name
  and description are not stored in the sale, they are looked up through
  `product_id`. ✔

### Example 2 – Vendors*.dat

Five files, each with the same four vendors. The category is only in the file
name. This is a many-to-many link (one vendor → many categories, one category
→ many vendors) stored in a repeated way. **Fix:** a `vendor` table (each
vendor once) plus a link table `category_vendor`. 20 rows became 4 vendors and
20 links.

### Example 3 – Product ID "CLO/1"

The category is hidden inside the ID string. To find a product's category the
old code had to `split("/")`. **Fix:** `category_id` is a real foreign key and
`seq_no` is a number. The pair (category_id, seq_no) is unique. Users still see
the familiar code `CLO/1` – the app builds it from the two columns.

### Example 4 – Magic values

| Old | Meaning | New |
|---|---|---|
| `ALWAYS` in start date | no start date | `start_date = NULL` |
| `ALWAYS` in period | never ends | `period_days = NULL` |
| `M` / `A` | members only / all | `members_only = true / false` |
| points `-1` | never bought | `loyalty_points = 0`, `has_purchased = false` |
| member `PUBLIC` | not a member | `sale.member_id = NULL` |

### A note on the money columns in `sale`

`subtotal`, `discount_amount`, `change_given` and so on could, in theory, be
worked out again from other data. We store them **on purpose**. A receipt is a
record of what really happened. If the point value or a price changes next
year, old receipts must not change. This is a normal, planned exception to 3NF
for financial history (a "snapshot").

## 5.4 Mapping old data to new tables

| Old file : column | New table.column | Change |
|---|---|---|
| Category.dat : id | category.id | Made UPPER CASE, must be 3 letters |
| Category.dat : name | category.name | – |
| Vendors`XXX`.dat : name, description | vendor.name, vendor.description | Duplicates merged |
| Vendors`XXX`.dat : (file name `XXX`) | category_vendor.category_id | From file name to a real column |
| Products.dat : id `CAT/n` | product.category_id + product.seq_no | Split into 2 columns |
| Products.dat : name, description | product.name, product.description | – |
| Products.dat : quantity | product.quantity | Must be ≥ 0 |
| Products.dat : price | product.unit_price | `double` → exact `NUMERIC(10,2)` |
| Products.dat : barcode | product.barcode | `int` → text, unique |
| Products.dat : threshold, orderQuantity | product.reorder_threshold, product.order_quantity | – |
| Members.dat : name, id | member.name, member.id | Column order fixed |
| Members.dat : points | member.loyalty_points + member.has_purchased | `-1` split into two clear columns |
| Discounts.dat : code | discount.code | UPPER CASE |
| Discounts.dat : start, period | discount.start_date, discount.period_days | `ALWAYS` → NULL |
| Discounts.dat : percent | discount.percent | Must be 0 < p ≤ 100 |
| Discounts.dat : M/A | discount.members_only | → true/false |
| Storekeepers.dat : name | store_keeper.username | – |
| Storekeepers.dat : password | store_keeper.password_hash | **Hashed**, plain text is gone |
| Transactions.dat : transactionId | sale.id | Same numbers kept, so the next sale is still 4 |
| Transactions.dat : memberId | sale.member_id | `PUBLIC` → NULL (and BUG-01 fixed) |
| Transactions.dat : date | sale.sold_at | – |
| Transactions.dat : productId, qty | sale_item.product_id, sale_item.quantity | – |
| (not saved before) | sale_item.unit_price | Filled with current price for old sales |
| (not saved before) | sale.discount_*, points_*, amount_paid, change_given | NULL for old sales, `is_migrated = true` |

## 5.5 The migration script

File: [`pos/migration/migrate_legacy.py`](../pos/migration/migrate_legacy.py)

```bash
cd pos
python -m migration.migrate_legacy --source ../legacy/data-sample --reset
```

How it works:

1. Creates the tables (with `--reset` it drops old ones first). If the
   database already has data and `--reset` is not given, it stops, so you
   cannot import the same data twice by accident.
2. Loads the tables in foreign-key order: categories → vendors → products →
   members → discounts → store keepers → sales.
3. Checks every row (right number of columns, numbers are numbers, IDs exist,
   no duplicates).
4. Every row is either **imported**, **fixed** (changed and imported),
   **rejected** (not imported) or flagged with a **warning** (imported as is,
   but a person should look at it). The old code skipped bad rows silently
   (DS-08). Ours writes the reason down.
5. Everything runs in **one database transaction**. If anything crashes, no
   half-finished data is left behind.

### Result on the sample data

This is the real output (also saved in
[`docs/evidence/migration-report.txt`](evidence/migration-report.txt)):

```
Table             Read  Imported  Rejected  Fixed  Warning
category             5         5         0      0        0
vendor              20         4         0      1        0
category_vendor     20        20         0      0        0
product             10        10         0      0        0
member              11        11         0      0        0
discount             5         5         0      0        0
store_keeper         2         2         0      1        0
sale                 3         3         0      1        1
sale_item            4         4         0      0        0
```

### Data inconsistencies we found and how we handled them

| Problem | Smell / bug | What we did |
|---|---|---|
| The same 4 vendors repeated in 5 files | DS-03 | Merged into 4 vendor rows + 20 links |
| Passwords in plain text | DS-06 | Replaced with salted hashes (`werkzeug.security`) |
| Member IDs in sales were lost when the legacy app loaded them | BUG-01 | Our reader uses the correct check, so sales 1 and 3 keep their members |
| Ang Lee has `-1` points ("never bought") but owns sale 3 | DS-09 / BUG-11 | **Warning, not changed.** The `-1` decides whether he gets the 20% first-purchase discount. Changing it would change what he pays, so the shop owner must decide. |
| Old sales have no price-paid, discount, cash or points | DS-05 | Price = current price (best guess), other columns NULL, `is_migrated = true` so reports can tell them apart |

We also tested the script on **broken** data (bad IDs, unknown categories,
duplicate barcodes, bad dates, lower-case IDs, unknown products in a sale). See
`pos/tests/test_migration.py`. Each kind of bad row ends up in the report with
the right reason.

## 5.6 Benefits

| Before | After |
|---|---|
| 11 files, each rewritten in full on every change | 1 database file, only changed rows are written |
| A crash could save stock but not points | One transaction per sale: all or nothing |
| No checks on links | Foreign keys are switched on (`PRAGMA foreign_keys=ON`) |
| Bad lines silently skipped | `CHECK` and `UNIQUE` rules + a migration report |
| Receipts could not be rebuilt | Every new sale stores its full money details |
| Plain-text passwords | Salted hashes |
