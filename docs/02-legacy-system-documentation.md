# Phase 2 – Document Restructuring (Legacy System Documentation)

## 2.1 Why we had to rebuild the documents

The old project came with two documents:

- `README.md` – only explains how to use git branches.
- `submission/docs/report.doc` – a 2016 course report that does not match the
  final code (for example, it does not mention vendors or the "-1 points" idea).

So the real "documentation" was the code itself. In this phase we read the code
and wrote down how the system **actually** works today. This is the
"Legacy System Documentation" (Part A). Phase 3 adds the weaknesses we found.

## 2.2 System overview

| Item | Value |
|---|---|
| Name | University Souvenir Store Application |
| Type | Desktop POS (Point of Sale) app |
| Language | Java 8 |
| UI | Swing (one window with buttons on the left and a panel on the right) |
| Storage | 11 comma-separated text files in a `data/` folder |
| Users | Store keepers (shop staff). Customers never use the app. |
| Start class | `sg.edu.nus.iss.se24_2ft.unit1.ca.StoreApplication` |

### What happens when the app starts

1. It reads `data/Storekeepers.dat` and shows a login box.
2. If the login fails, the user can try again. If they close the box, the app quits.
3. It reads all the other `.dat` files into memory (lists and maps).
4. It builds 7 panels and puts them in one main window.
5. Every time something changes, the manager **rewrites the whole file**.

## 2.3 Main features (use cases)

```mermaid
graph LR
    SK((Store keeper))
    SK --> UC1[Log in]
    SK --> UC2[Check out a customer]
    SK --> UC3[Add category]
    SK --> UC4[Add member]
    SK --> UC5[Add product]
    SK --> UC6[Check low stock and order more]
    SK --> UC7[Add discount]
    SK --> UC8[View reports]
    UC2 -.includes.-> UC2a[Pick best discount]
    UC2 -.includes.-> UC2b[Redeem loyalty points]
    UC2 -.includes.-> UC2c[Print receipt]
```

## 2.4 Extracted architecture (how the parts fit)

We rebuilt this picture from the `import` lines and constructor calls.

```mermaid
graph TB
    subgraph "Presentation (Swing)"
        MF[MainFrame] --> FP[FeaturePanel x7]
        LP[LoginPanel]
        CP[CheckoutPanel] --> CPD[ConfirmPaymentDialog]
        CP --> RD[ReceiptDialog]
    end
    subgraph "Managers (logic + storage + table models all mixed)"
        SKM[StoreKeeperManager]
        CM[CategoryManager]
        PM[ProductManager]
        MM[MemberManager]
        DM[DiscountManager]
        TM[TransactionManager]
        VM[VendorManager]
    end
    subgraph "Files"
        F[(data/*.dat)]
    end
    APP[StoreApplication<br/>wires everything] --> MF
    APP --> SKM & CM & PM & MM & DM & TM & VM
    FP -- "TableModel objects" --> CM & PM & MM & DM & TM
    CP -- "anonymous subclass calls" --> PM & MM & DM
    CM & PM & MM & DM & TM & SKM & VM --> F
```

**In plain words:** there are really only two layers – screens and managers.
Each manager does three jobs at once:

1. Holds the business rules.
2. Reads and writes its own text file.
3. Builds the Swing `TableModel` that the screen shows.

That is why we call it a "2-tier with mixed responsibilities" design.

## 2.5 Class diagram (domain and managers)

```mermaid
classDiagram
    class Customer {
        <<interface>>
        +getId() String
    }
    class PublicCustomer {
        <<singleton>>
        -instance$ PublicCustomer
        +getInstance()$ PublicCustomer
        +getId() "PUBLIC"
    }
    class Member {
        -id, requestedId, name : String
        -loyaltyPoint : int  (-1 = never bought)
        ~addLoyaltyPoint(int)
        ~removeLoyaltyPoint(int) int
    }
    Customer <|.. PublicCustomer
    Customer <|.. Member

    class Category {
        -id, requestedId, name : String
    }
    class Product {
        -id, name, description : String
        -quantity, barcode, threshold, orderQuantity : int
        -price : double
        +isUnderstock() bool
        ~restock() bool
        ~deductQuantity(int) bool
    }
    Product --> Category

    class Vendor {
        -name, description : String
        -categoryList : List~Category~
    }
    Vendor --> "*" Category

    class Discount {
        -code, description : String
        -start : Date (null = ALWAYS)
        -period : int (-1 = ALWAYS)
        -percent : double
        -memberOnly : bool
        +isDiscountAvailable() bool
    }

    class Transaction {
        -id : Integer
        -customer : Customer
        -date : Date
        -subtotal : double
        -discount : Discount
        -redeemPoint, creditPoint : int
        -payment : double
        +getBalance() double
        +getTableModel() TableModel
    }
    class TransactionItem {
        -product : Product
        -quantity : int
        -parent : Transaction
    }
    Transaction "1" *-- "*" TransactionItem
    TransactionItem --> Product
    Transaction --> Customer
    Transaction --> Discount

    class StoreKeeper {
        -name, password : String
    }

    class CategoryManager
    class ProductManager
    class MemberManager
    class DiscountManager {
        +getMaxDiscount(Customer) Discount
    }
    class TransactionManager {
        +DOLLAR_TO_POINT$ = 10
        +POINT_TO_DOLLAR$ = 5
        +addTransaction(Transaction)
    }
    class StoreKeeperManager {
        +login(name, pw) bool
    }
    class VendorManager
    ProductManager --> CategoryManager
    VendorManager --> CategoryManager
    TransactionManager --> ProductManager
    TransactionManager --> MemberManager
```

## 2.6 Checkout flow (sequence diagram)

This is the most important flow, so we traced it step by step through
`CheckoutPanel`, `ConfirmPaymentDialog` and `TransactionManager`.

```mermaid
sequenceDiagram
    actor SK as Store keeper
    participant CP as CheckoutPanel
    participant T as Transaction
    participant DM as DiscountManager
    participant CPD as ConfirmPaymentDialog
    participant TM as TransactionManager
    participant MM as MemberManager
    participant PM as ProductManager

    SK->>CP: type product ID + qty, click Add Item
    CP->>T: addTransactionItem(item)
    Note right of T: checks stock, merges same product,<br/>adds qty x price to subtotal
    SK->>CP: (optional) enter Member ID
    SK->>CP: Proceed to Payment
    CP->>DM: getMaxDiscount(customer)
    DM-->>CP: best Discount (or null)
    CP->>T: setDiscount(d)
    CP->>CPD: show dialog
    SK->>CPD: Redeem points / enter cash
    SK->>CPD: Confirm (only when balance <= 0)
    CP->>T: setDate(now)
    CP->>TM: addTransaction(t)
    TM->>TM: cap redeem points, check payment
    TM->>MM: debitLoyaltyPoint, creditLoyaltyPoint
    TM->>PM: deductQuantity (each item)
    TM->>TM: give new ID, rewrite Transactions.dat
    CP-->>SK: "Print receipt?" then low-stock alert
```

## 2.7 Data files (recovered formats)

There is no schema file, so we worked out each format from the `load()` and
`toString()` methods.

| File | Columns (in order) | Key | Special values |
|---|---|---|---|
| `Category.dat` | id, name | id (3 letters) | – |
| `Products.dat` | id, name, description, quantity, price, barcode, reorderThreshold, orderQuantity | id (`CAT/n`) | – |
| `Members.dat` | **name**, id, loyaltyPoints | id | `-1` = never bought |
| `Discounts.dat` | code, description, startDate, periodDays, percent, appliesTo | code | `ALWAYS` in date and period; `M` = members only, `A` = all |
| `Storekeepers.dat` | name, password | name | password is plain text |
| `Transactions.dat` | transactionId, productId, memberId, quantity, date | (transactionId, productId) | `PUBLIC` = not a member |
| `Vendors<CAT>.dat` | name, description | name | category comes from the **file name** |

Things that are **not** saved at all: the discount used, cash paid, points
redeemed, points earned, and the price at the time of sale.

## 2.8 Business rules catalog

We pulled every rule out of the code and gave it an ID. These IDs are used in
our tests, so you can see which test proves which rule still works.

| ID | Rule | Found in |
|---|---|---|
| BR-01 | Login works only if the name exists and the password matches exactly. | `StoreKeeperManager.login` |
| BR-02 | Category ID is required, must be exactly 3 characters, and must be unique. | `CategoryManager.addCategory` |
| BR-03 | Member ID is required and must be unique. A new member starts with "no purchase yet" (`-1`). | `MemberManager.addMember`, `Member` |
| BR-04 | A product needs an existing category and a unique barcode. Its ID is `CATEGORY/n` where `n` is the highest number used in that category plus 1. | `ProductManager.addProduct` |
| BR-05 | A product is "understocked" when quantity ≤ reorder threshold. | `Product.isUnderstock` |
| BR-06 | Ordering more stock adds `orderQuantity` to each selected understocked product (we pretend it arrives at once). | `ProductManager.generatePurchaseOrder` |
| BR-07 | Discount code is trimmed, made UPPER CASE, and must be unique. | `Discount`, `DiscountManager.addDiscount` |
| BR-08 | A discount is active if: it has no start date; **or** the start date is not in the future **and** (it has no period **or** today is on or before start + period days). | `Discount.isDiscountAvailable` |
| BR-09 | The system picks the **one** active discount with the highest percent. "A" discounts are for everyone. "M" discounts are only for members. `MEMBER_FIRST` only for members who have never bought (`-1`). `MEMBER_SUBSEQ` only for members who have bought before. | `DiscountManager.getMaxDiscount` |
| BR-10 | When adding to the cart: quantity must be more than 0, the product must exist, and the total of that product in the cart cannot be more than the stock. Adding the same product again adds to the same line. | `CheckoutPanel`, `Transaction.addTransactionItem` |
| BR-11 | Subtotal = sum of (qty × price). Discount = percent ÷ 100 × subtotal. Total = subtotal − discount. | `Transaction` |
| BR-12 | Only members can redeem points. 1 point is worth **$5** (`POINT_TO_DOLLAR`). Max points = the smaller of (member's points) and (total ÷ 5, rounded down). | `ConfirmPaymentDialog`, `TransactionManager` |
| BR-13 | Cash paid cannot be negative or have more than 2 decimal places. Cash + point value must be ≥ total, or the sale fails with "Insufficient Amount". Change = cash + point value − total. | `ConfirmPaymentDialog`, `TransactionManager.addTransaction` |
| BR-14 | Members earn 1 point for every **$10 of the subtotal before discount**, rounded down (`DOLLAR_TO_POINT`). Points are taken off first, then added. A member with `-1` gets exactly the earned points. | `TransactionManager.addTransaction`, `Member.addLoyaltyPoint` |
| BR-15 | After a sale, each item's quantity is taken off the stock. | `TransactionManager.addTransaction` |
| BR-16 | After a sale, the app shows any product in that sale that is now understocked. | `CheckoutPanel` |
| BR-17 | A new transaction ID = biggest existing ID + 1. | `TransactionManager` |
| BR-18 | The transaction report can be filtered by a start and end date. Both ends are included. | `ReportPanel` |
| BR-19 | A sale with no member is a "PUBLIC" sale. | `PublicCustomer` |
| BR-20 | Each category can have a list of vendors (suppliers). One vendor can supply many categories. | `VendorManager` |

## 2.9 Limitations of the legacy system

1. **One computer, one user.** Data is in local files. Two tills cannot share it.
2. **No real database.** Every change rewrites the whole file. If the app
   crashes halfway, the file can be left broken.
3. **Lost money history.** Discounts, cash and points used in a sale are
   never saved. You cannot rebuild a receipt later.
4. **Price history is lost.** Old sales show today's price, not the price paid.
5. **No way to edit or delete** anything (categories, products, members, discounts).
6. **Weak security.** Passwords are stored as plain text.
7. **Windows-only scripts** with a hard-coded Java path.
8. **Errors are hidden.** Most file errors are only printed to the console.
