# Phase 3 – Reverse Engineering and Smell Detection

## 3.1 What we did

Reverse engineering means working backwards: we start from the finished code
and figure out the design, the data and the rules. Phase 2 has the diagrams we
recovered. This phase is about **finding what is wrong**.

We used three methods:

1. **Reading the code.** We went through all 40 source files by hand.
2. **Simple counting.** We used `grep` and `wc` to count lines, `TODO`s,
   `printStackTrace` calls, and imports.
3. **Running the real legacy code.** We wrote a small Java program,
   `legacy-harness/LegacyProbe.java`. It runs the old classes (with no
   windows) on a fresh copy of the sample data and prints the results. This let
   us **prove** bugs instead of just guessing. It also saved the results to
   `pos/tests/golden/legacy_golden.json`, which our new tests compare against
   (see the Testing chapter).

Run it yourself with:

```bash
bash legacy-harness/run_probe.sh
```

Each problem has an ID so we can trace it later:

- `CS-xx` = code smell (the code works but is hard to change)
- `BUG-xx` = real defect (the code does the wrong thing)
- `DS-xx` = data smell (the data or file design is weak)

Severity: **High** = can lose data or money, **Medium** = makes changes hard
or risky, **Low** = messy but harmless.

## 3.2 Bugs we proved by running the code

### BUG-01 – Member sales turn into "PUBLIC" sales (High)

In `TransactionManager.load()`:

```java
if (memberId.toUpperCase().equals("PUBLIC"))
    customer = memberManager.getMember(memberId);   // looks up a member called "PUBLIC"
else customer = PublicCustomer.getInstance();      // every real member becomes PUBLIC
```

The `if` is upside down. Our probe showed this:

| | Transaction 1 | Transaction 3 |
|---|---|---|
| In the file before | `F42563743156` (Yan Martel) | `R64565FG4` (Ang Lee) |
| After loading | `PUBLIC` | `PUBLIC` |
| File after **one** new sale | `PUBLIC` | `PUBLIC` |

Because the manager rewrites the whole file after every sale, the member IDs are
**lost forever**. This is the worst bug in the system.

### BUG-02 – Crash when stock goes low (High)

`ProductManager.deductQuantity()` calls
`understockTableModel.fireTableRowsInserted(...)` without checking for `null`.
If no screen has asked for the low-stock table yet, selling enough of a product
to make it low crashes with a `NullPointerException`. The probe hit this by
selling 70 of `SNA/2` (77 → 7, threshold 10). It works in the GUI only by luck,
because the Inventory panel creates the table model at start-up.

### BUG-03 – Lower-case category IDs disappear (Medium)

`addCategory` saves the ID as typed (`toy`), but `getCategory` always looks up
the UPPER CASE version (`TOY`). The probe added `toy` and then could not find
it (`lowercase_category_found: false`). Any product for that category can never
be added.

### BUG-04 – Duplicate discount is silently ignored (Medium)

`DiscountManager.addDiscount` returns `false` for a code that already exists,
but `DiscountPanel` ignores the return value. The user clicks "Add", nothing
happens, and no error is shown. The probe confirmed `duplicate_code_accepted: false`.

### BUG-05 – Money is stored as `double` (Medium)

`double` cannot store most cents exactly. The probe printed raw balances like
`-6.349999999999994` instead of `-6.35`, and `0.1499999999999999` instead of
`0.15`. The Confirm button is enabled only when `balance <= 0`, so a tiny error
like `0.0000000000001` could block a correct payment.

## 3.3 Bugs we found by reading the code

| ID | Where | What is wrong | Severity |
|---|---|---|---|
| BUG-06 | `Util.addDate` | Uses `Calendar.HOUR` (12-hour clock) instead of `HOUR_OF_DAY`. For a date in the afternoon, "end of day" jumps to 11 AM the next day. It does not show up today only because dates are read at midnight. | Low |
| BUG-07 | `Transaction.setDiscount` | `if (redeemPoint > total)` compares **points** with **dollars**. Wrong units. | Low |
| BUG-08 | `ConfirmPaymentDialog` | Copy-paste error: it hides `redeemLabel` and `redeemTA` twice, but never hides `redeemValueLabel` / `redeemValueTA`. So "Redeem Value: $0.00" shows even for non-members. | Low |
| BUG-09 | `ConfirmPaymentDialog` (Redeem button) | Tries to read a number from the label text `"Balance:"`. That is always 0, so the "did the balance change?" check is meaningless. | Low |
| BUG-10 | `ReportPanel` | New sales are saved with the current **time**, but the end date filter is at 00:00 (or at the time the panel opened). Sales from later today can be left out of "today's" report. | Medium |
| BUG-11 | `Members.dat` vs `Transactions.dat` | Ang Lee has `-1` points ("never bought") but transaction 3 is his. The data does not agree with itself. | Medium |

### Rules that look odd but we **kept**

Our job is to keep the old behavior, not invent new rules. These look strange,
but the shop may depend on them, so we kept them and made them easy to change
in the config file:

- **1 point = $5** (`POINT_TO_DOLLAR = 5`). That is very generous.
- **Points are earned on the subtotal before discount.**

## 3.4 Code smells

| ID | Smell | Where (inventory ID) | Why it hurts | Severity |
|---|---|---|---|---|
| CS-01 | **Mixed responsibilities** (Divergent Change) | All 6 managers (S3, S7, S9, S11, S13, S16) | Each manager holds rules **and** file reading/writing **and** Swing table code. Changing the file format, the screen, or a rule all touch the same class. | High |
| CS-02 | **Model depends on the UI library** | `Transaction` (S14) | A sale object builds a Swing `TableModel`. You cannot use the sale rules without Swing. | High |
| CS-03 | **Duplicated code** | `load()`, `store()`, `getTableModel()` in 6 managers; two identical table models in `ProductManager` | Same 20–30 lines copied 6+ times. A fix in one place is missed in others (BUG-02 is an example). | Medium |
| CS-04 | **Business rules hidden in the GUI** | `ConfirmPaymentDialog`, `DiscountPanel`, `CheckoutPanel` (S25, S26) | "Payment max 2 decimals", "period must be whole", "max redeem points", "quantity > 0" exist only in screens. A new screen would have to copy them. | High |
| CS-05 | **Same rule written 3 times** | Redeem limit in `ConfirmPaymentDialog`, `Transaction.setDiscount`, `TransactionManager.addTransaction` | The three versions are not the same (one has BUG-07). | Medium |
| CS-06 | **Magic numbers and strings** | `-1`, `"ALWAYS"`, `"PUBLIC"`, `"MEMBER_FIRST"`, `"MEMBER_SUBSEQ"`, `"M"`/`"A"` | Meaning is hidden. Easy to type wrong. | Medium |
| CS-07 | **Swallowed exceptions** | 16 × `e.printStackTrace()` | If a file cannot be saved, the user is never told. Data can be lost quietly. | High |
| CS-08 | **Dead code** | `printer/*` (S20–S22), commented blocks in `Member`, `PublicCustomer`, `DiscountPanel`, unused `VendorManager` (S18) | Confuses readers. About 120 lines do nothing. | Low |
| CS-09 | **God wiring class + hard-coded paths** | `StoreApplication` (S1) | Builds every object by hand with paths like `"data/Products.dat"`. Cannot change config or swap parts for testing. | Medium |
| CS-10 | **Long methods** | `ConfirmPaymentDialog.getPaymentPanel` (~200 lines), `ReceiptDialog.getAdditionalInfo` (~140 lines) | Hard to read and test. Receipt layout is written twice (screen + text). | Medium |
| CS-11 | **Two-step ID trick** | `requestedId` + `setId()` in Category, Member, Discount | Object is half-built until the manager calls `setId()`. Easy to forget. | Low |
| CS-12 | **Primitive obsession** | Money as `double`; product ID as `"CAT/n"` string split by `/`; `Date` + one shared `SimpleDateFormat` | Rounding bugs, parsing bugs, and `SimpleDateFormat` is not thread safe. | Medium |
| CS-13 | **Feature envy / wrong direction** | `Transaction` uses `TransactionManager.POINT_TO_DOLLAR`; `DiscountManager` uses `instanceof Member` and reads points | Classes reach into each other. Config constants live in the wrong place. | Medium |
| CS-14 | **Abstract class used for wiring** | `CheckoutPanel`, `LoginPanel` are abstract and filled in with anonymous classes inside `main` | A strange way to pass dependencies. Cannot test the panel alone. | Low |
| CS-15 | **Naming mistakes** | `addMemberPaneListener`, `CompileOpiton`, `@Moudle`, column `"Reorder Quantity"` that actually shows the threshold | Misleading names. | Low |
| CS-16 | **Leaking internal lists** | `getProductList()`, `getCategoryList()`, `getDiscountList()` return the real list; `getMemberList()` returns a copy | Other code can change the list behind the manager's back. Inconsistent. | Low |
| CS-17 | **Weak, fragile tests** | `test/` (T1–T3) | Tests write files to a shared `test/` folder. Checkout math has no tests. `TransactionManagerTest` only checks an empty sale. | Medium |

## 3.5 Data smells

| ID | Smell | Example | Why it hurts | Severity |
|---|---|---|---|---|
| DS-01 | **Magic values inside data columns** | `ALWAYS` in date and number columns; `-1` points; `PUBLIC` member | A column holds two kinds of values. Every reader must know the trick. | Medium |
| DS-02 | **Repeated data (not 2NF)** | `Transactions.dat` repeats member and date on every item line | If two lines of one sale disagree, which one is right? (The code just "assumes no conflict".) | Medium |
| DS-03 | **Same data copied in many files** | The same 4 vendors in all 5 `Vendors*.dat` files | Changing a vendor's description means editing 5 files. | Medium |
| DS-04 | **Meaning packed into a key** | Product ID `CLO/1` holds the category; vendor files hold the category in the file name | Must split strings to find facts. Test data even has a broken ID `PEN/1/1`. | Medium |
| DS-05 | **Missing data** | Discount used, cash paid, points used/earned, price at time of sale are not saved | Cannot rebuild a receipt or do accounting later. | High |
| DS-06 | **Plain-text passwords** | `Stacy,Dean56s` | Anyone who opens the folder can log in. | High |
| DS-07 | **Inconsistent column order** | `Members.dat` is `name,id,…`; every other file starts with the ID | Easy to read the wrong column. | Low |
| DS-08 | **No links checked** | A sale can point to a product or member that does not exist; bad lines are just skipped | Silent data loss and broken reports. | Medium |
| DS-09 | **Data disagrees with itself** | Ang Lee: `-1` points but has a sale (BUG-11) | Wrong discount (FIRST vs SUBSEQ) may be given. | Medium |
| DS-10 | **Odd characters and spelling** | Curly `’` in `Nancy’s Gifts`; "Stationary", "Sovenirs" | Can break on systems that do not read UTF-8. | Low |
| DS-11 | **Barcode is a 32-bit `int`** | `123459876` | Real EAN-13 barcodes have 13 digits and do not fit. | Low |
| DS-12 | **No escaping** | `split(",")` | A name with a comma, like "Mugs, Large", breaks the whole line. | Medium |
| DS-13 | **Whole-file rewrite, no transactions** | Every `store()` | A crash in the middle of a write can wipe a file. Stock and points are saved to two different files, so a crash can save one and not the other. | High |

## 3.6 Summary – what must change

| Problem group | Smells / bugs | What we will do (phase) |
|---|---|---|
| Logic stuck to Swing and files | CS-01, CS-02, CS-03, CS-04, CS-05 | Split into layers: UI → Services → Repositories (Phases 4 and 6) |
| Weak data model | DS-01 … DS-13, BUG-01, BUG-11 | Normalized SQL database + migration script (Phase 5) |
| Hidden errors | CS-07, BUG-02, BUG-04 | Clear exceptions in services, messages shown to the user (Phase 4) |
| Money math | BUG-05, BUG-07, CS-12 | Use `Decimal` and one pricing class (Phase 4) |
| Hard-coded setup | CS-09, CS-13, CS-06 | Config file + app factory (Phases 4 and 6) |
| Dead code and naming | CS-08, CS-15 | Remove / rename (Phase 4) |
| Tests | CS-17 | pytest with a fresh in-memory database per test + golden files from the legacy code |
