# Phase 1 – Inventory Analysis

## 1.1 What is this phase about?

Before we change anything, we need to know what we have. Think of it like
cleaning out your room. First you pull everything out and make a list. Then you
decide what to keep, what to throw away, and what to fix.

In this phase we listed every file in the old POS (Point of Sale) system. We
sorted each one into a group, checked how healthy it is, and drew a map of
which parts depend on which.

**Where the old code came from:** `https://github.com/yangzai/unit1-ca`
(last commit `87bee5f`, "Finalize report.doc"). We copied it into the
`legacy/` folder of our repo without changing it. That way we can always go
back and compare.

## 1.2 What does the old system do?

The old system is a desktop app for a university souvenir shop. It was written
in Java 8 with Swing (an old Java toolkit for windows and buttons). A shop
worker (called a *store keeper*) logs in and can:

1. Check out a customer (scan products, apply a discount, take cash, print a receipt).
2. Add a new category (like "Mugs").
3. Add a new member (a customer who collects loyalty points).
4. Add a new product.
5. See products that are running low and "order" more.
6. Add a new discount.
7. Look at reports (categories, products, transactions, members).

All data is kept in plain text files that end in `.dat`. Each line is one
record, and the values are split by commas.

## 1.3 Size of the system

| Thing | Count |
|---|---|
| Java source files (`src/`) | 40 |
| Lines of Java source | 3,861 |
| Java test files (`test/`) | 16 |
| Lines of test code | 1,180 |
| Number of `@Test` methods | 45 |
| Data files (`data-sample/`) | 11 |
| Build / run scripts | 5 |
| `TODO` comments left in code | 12 |
| `printStackTrace()` calls (errors just printed) | 16 |

### Lines of code per package

| Package | Files | Lines | What it does |
|---|---|---|---|
| `gui` | 18 | 1,943 | All the windows, panels and dialogs |
| `transaction` | 3 | 506 | Sales and the items in each sale |
| `product` | 2 | 320 | Products and stock |
| `customer` | 4 | 317 | Members and the "public" customer |
| `discount` | 2 | 224 | Discounts and picking the best one |
| `category` | 2 | 158 | Product categories |
| `vendor` | 2 | 104 | Suppliers for each category |
| `storekeeper` | 2 | 83 | Login |
| `util` | 1 | 50 | Date, number and CSV helpers |
| `printer` | 3 | 42 | Prints the receipt to the console |
| (root) `StoreApplication` | 1 | 114 | Starts the app and wires everything |

About half of the code (50%) is GUI code. That is a warning sign, because
it means a lot of logic may be hiding inside the screens.

## 1.4 Full asset list and classification

We put every asset into one of three groups:

- **Active** – used when the app runs, and we must keep its behavior.
- **Reusable** – the idea or rules are good and we can carry them into the new
  system (maybe rewritten).
- **Obsolete** – not used, broken, or tied to one old computer. We will not
  carry it forward.

### A. Source code

| # | Asset | Type | Status | Notes |
|---|---|---|---|---|
| S1 | `StoreApplication.java` | Entry point | Active | Builds every manager and panel by hand. Hard-codes file paths like `data/Products.dat`. |
| S2 | `category/Category.java` | Domain class | Reusable | Simple data holder. Rules (3-letter ID) move to the new service. |
| S3 | `category/CategoryManager.java` | Manager | Reusable | Mixes loading files, rules, and Swing table code. Rules are kept. |
| S4 | `customer/Customer.java` | Interface | Reusable | Only has `getId()`. |
| S5 | `customer/PublicCustomer.java` | Singleton | Reusable | Has a large block of commented-out code. |
| S6 | `customer/member/Member.java` | Domain class | Reusable | Uses `-1` points to mean "never bought anything". Has 40 lines of dead code. |
| S7 | `customer/member/MemberManager.java` | Manager | Reusable | Point add/remove rules are kept. |
| S8 | `discount/Discount.java` | Domain class | Reusable | Date check has a bug (see Phase 3). |
| S9 | `discount/DiscountManager.java` | Manager | Reusable | "Best discount" rule is the heart of pricing. Kept and tested. |
| S10 | `product/Product.java` | Domain class | Reusable | Understock and restock rules kept. |
| S11 | `product/ProductManager.java` | Manager | Reusable | Makes product IDs like `CLO/3`. Has a crash bug in `deductQuantity`. |
| S12 | `storekeeper/StoreKeeper.java` | Domain class | Reusable | Stores the password in plain text. |
| S13 | `storekeeper/StoreKeeperManager.java` | Manager | Reusable | Login check. |
| S14 | `transaction/Transaction.java` | Domain class | Reusable | Holds money math **and** a Swing table model. |
| S15 | `transaction/TransactionItem.java` | Domain class | Reusable | Its `toString()` is the file format. |
| S16 | `transaction/TransactionManager.java` | Manager | Reusable | Checkout rules (points, payment). Has a serious loading bug. |
| S17 | `vendor/Vendor.java` | Domain class | Reusable | |
| S18 | `vendor/VendorManager.java` | Manager | Reusable (not used!) | Loaded at start-up, but **no screen ever uses it**. |
| S19 | `util/Util.java` | Helper | Reusable | Shared `SimpleDateFormat` is not thread safe. |
| S20 | `printer/Printer.java` | Abstract class | Obsolete | `id` and `getTag()` are never used. `print()` just calls `System.out.println`. |
| S21 | `printer/ReceiptPrinter.java` | Class | Obsolete | Empty subclass; `getTag()` returns `null`. |
| S22 | `printer/AdhesiveLabelPrinter.java` | Class | Obsolete | Never used anywhere. |
| S23 | `gui/MainFrame.java`, `FeaturePanel.java` | GUI | Obsolete | Replaced by the web layout. |
| S24 | `gui/LoginPanel.java` | GUI | Obsolete | Replaced by web login page. |
| S25 | `gui/CategoryPanel.java`, `MemberPanel.java`, `ProductPanel.java`, `DiscountPanel.java`, `InventoryPanel.java`, `ReportPanel.java` | GUI | Obsolete (screens) / Reusable (input checks) | Some input checks (for example "period must be a whole number") live only here. We moved them into services. |
| S26 | `gui/checkout/CheckoutPanel.java`, `ConfirmPaymentDialog.java`, `ReceiptDialog.java` | GUI | Obsolete (screens) / Reusable (rules) | Payment checks (no negative cash, max 2 decimal places, max redeem points) are hidden in here. |
| S27 | `gui/*Listener.java` (6 files) | Interfaces | Obsolete | One-method callback interfaces. Replaced by web routes. |

### B. Libraries and platform

| # | Asset | Status | Notes |
|---|---|---|---|
| L1 | Java 8 (JDK 1.8.0_77) | Obsolete | Public updates for Java 8 ended long ago. The code still compiles on JDK 25 (we checked). |
| L2 | Java Swing / AWT | Obsolete | Desktop only. Cannot be used from a phone or another PC. |
| L3 | JUnit 4 | Obsolete | Not included in the repo. No build file says which version. Tests cannot run "out of the box". |
| L4 | `tools/7z.exe`, `tools/7z.dll` | Obsolete | A zip program checked into the repo. Only used to build a hand-in zip. Security risk (unknown binary). |

### C. Configuration and build files

| # | Asset | Status | Notes |
|---|---|---|---|
| C1 | `submission/compile.bat` | Obsolete | Reads the Java path from the Windows registry. Windows only. |
| C2 | `submission/setenv.bat` | Obsolete | Hard-codes `C:\Program Files\Java\jdk1.8.0_77`. Works on one machine only. |
| C3 | `submission/run.bat` | Obsolete | Runs the app from the `classes` folder. |
| C4 | `submission.bat`, `submission.sh` | Obsolete | Packs a zip for the old course. `submission.sh` has a typo (`sunmission/data`). |
| C5 | `.classpath`, `.project` (Eclipse) | Obsolete | IDE files. |
| C6 | `.idea/`, `unit1-ca.iml`, `unit1-ca.eml`, `unit1-ca.userlibraries` (IntelliJ) | Obsolete | IDE files. Two IDEs' files are mixed together. |
| C7 | `src/META-INF/MANIFEST.MF` | Obsolete | Jar manifest. |
| C8 | `.gitignore` | Reusable (idea) | Ignores `/data/`, so real data is never saved to git. Good idea, we kept it. |

### D. Data files

| # | Asset | Records | Status | Notes |
|---|---|---|---|---|
| D1 | `Category.dat` | 5 | Active | `id,name` |
| D2 | `Products.dat` | 10 | Active | `id,name,description,qty,price,barcode,threshold,orderQty` |
| D3 | `Members.dat` | 11 | Active | `name,id,points` (note: name comes **before** id) |
| D4 | `Discounts.dat` | 5 | Active | `code,description,start,period,percent,M/A`. Uses the word `ALWAYS` inside date and number columns. |
| D5 | `Storekeepers.dat` | 2 | Active | `name,password` in plain text. |
| D6 | `Transactions.dat` | 4 lines / 3 sales | Active | One line per **item**, so the customer and date are repeated. |
| D7 | `VendorsCLO.dat` … `VendorsSTA.dat` | 5 files × 4 | Active | Same 4 vendors copied into all 5 files. |

### E. Documentation

| # | Asset | Status | Notes |
|---|---|---|---|
| E1 | `README.md` | Obsolete | Only talks about git branches. Says nothing about how the system works. |
| E2 | `submission/docs/report.doc` | Obsolete | Old Word file from 2016 for the original course. Does not match the final code. |
| E3 | Code comments / Javadoc | Partly useful | Very few. Some files have author headers only. |

### F. Tests

| # | Asset | Status | Notes |
|---|---|---|---|
| T1 | 15 test classes, 45 tests | Reusable (ideas) | Test the managers and models. **No tests for checkout money math or the GUI.** |
| T2 | `test/util/TestUtil.java` | Reusable (data) | Writes test data into a `test/` folder and deletes it after. Tests can break each other if run in parallel. |
| T3 | `TransactionManagerTest` | Weak | Only checks that adding an **empty** transaction does not crash. |

## 1.5 Dependency map

The arrows mean "uses". For example `ProductManager → CategoryManager` means
ProductManager needs CategoryManager to work.

```mermaid
graph LR
    APP[StoreApplication] --> SKM[StoreKeeperManager]
    APP --> CM[CategoryManager]
    APP --> VM[VendorManager]
    APP --> PM[ProductManager]
    APP --> MM[MemberManager]
    APP --> DM[DiscountManager]
    APP --> TM[TransactionManager]
    APP --> GUI[All GUI panels]

    VM --> CM
    PM --> CM
    TM --> PM
    TM --> MM
    DM --> MEM[Member]
    TX[Transaction] --> TMC["TransactionManager.POINT_TO_DOLLAR (constant)"]
    GUI --> TX
    GUI --> UTIL[Util]
    CM & PM & MM & DM & TM & SKM & VM --> FILES[(.dat text files)]
    CM & PM & MM & DM & TM & TX --> SWING[javax.swing.table]
    RD[ReceiptDialog] --> RP[ReceiptPrinter]
```

**What the map tells us:**

1. Every manager depends on **Swing** (`javax.swing.table`). So the business
   rules cannot be used without the GUI library. This is the biggest coupling
   problem.
2. Every manager reads and writes its own file. There is no shared data layer.
3. `StoreApplication` knows about everything. It is a "God" wiring class.
4. `Transaction` (a model) reaches into `TransactionManager` for a constant.
   That is a model depending on a manager, which is backwards.
5. `VendorManager` is built but nothing ever asks it for data.

## 1.6 Health check (1 = bad, 5 = good)

| Area | Score | Why |
|---|---|---|
| Business value | 5 | The rules (pricing, points, stock) are still exactly what a shop needs. |
| Code quality | 2 | Logic mixed with GUI and files. Many silent errors. |
| Documentation | 1 | Almost none that matches the code. |
| Testability | 2 | Tests exist but need JUnit set up by hand. Checkout is not tested. |
| Data quality | 2 | Magic values (`-1`, `ALWAYS`, `PUBLIC`), copies, plain passwords. |
| Platform | 1 | Java 8 desktop with Windows-only scripts. |

**Decision:** The business rules are worth saving, but the structure is not.
So we chose to **re-engineer** (keep the rules, rebuild the structure) instead
of just patching the old code or throwing everything away.

## 1.7 What we carried into the next phases

Every finding here got an ID (S1–S27, L1–L4, C1–C8, D1–D7, E1–E3, T1–T3).
In later phases, every smell, refactoring, and data change points back to one
of these IDs, so you can trace why we changed something.
