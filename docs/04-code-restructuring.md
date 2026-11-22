# Phase 4 – Code Restructuring (Refactoring Log)

## 4.1 How we did the refactorings

A **refactoring** changes how code is built **without** changing what it does.
We followed the same safe steps every time:

1. **Pick a smell** from Phase 3 (each refactoring names the `CS-`, `DS-` or
   `BUG-` ID it fixes).
2. **Lock the behavior** with a test first. Most rules were already captured in
   the golden file from the legacy probe (`pos/tests/golden/legacy_golden.json`).
3. **Make the change** in small steps.
4. **Run the tests.** If the numbers still match the legacy system, the
   refactoring is safe.

Because we moved from Java to Python, many refactorings are "move this rule out
of the old place and give it one clean home in the new design". For each one we
show the legacy code (**before**) and the new code (**after**).

Refactoring names come from Martin Fowler's catalog (*Refactoring*, 2nd ed.).

## 4.2 Summary table

| ID | Refactoring (Fowler name) | Smell fixed | Owner | Proof (test) |
|---|---|---|---|---|
| R-01 | Separate Domain from Presentation / Extract Class | CS-02, CS-05 | Zain Ul Abdin Jadoon | `test_checkout_matches_legacy` |
| R-02 | Consolidate Duplicate Conditional Fragments | CS-05, BUG-07 | Zain Ul Abdin Jadoon | `test_points_are_capped_so_they_never_become_change` |
| R-03 | Move Function (rules out of the GUI) | CS-04 | Shafiq Ullah | `test_parse_payment_*`, `test_discount_input_checks` |
| R-04 | Replace Primitive with Object (money) | CS-12, BUG-05 | Zain Ul Abdin Jadoon | `test_money_is_exact_where_legacy_double_was_not` |
| R-05 | Replace Magic Literal → Configuration | CS-06, CS-13 | Shafiq Ullah | `test_point_value_is_configurable` |
| R-06 | Replace Conditional with Polymorphism (Strategy) | CS-06, CS-13 | Shafiq Ullah | `test_first_purchase_discount_only_for_new_members` |
| R-07 | Replace Type Code / Sentinel with explicit field | CS-06, DS-01 | Shafiq Ullah | `test_new_member_first_sale_gets_first_purchase_discount_then_subsequent` |
| R-08 | Replace Error Code with Exception | CS-07, BUG-04 | Shafiq Ullah | `test_discount_choice_matches_legacy`, `test_bad_input_shows_message_instead_of_crashing` |
| R-09 | Extract Superclass → Repository | CS-01, CS-03 | Zain Ul Abdin Jadoon | `test_sample_data_counts`, all service tests |
| R-10 | Replace hand wiring with Factory + Dependency Injection | CS-09, CS-14 | Zain Ul Abdin Jadoon | every test uses `create_app(TestConfig)` / `Services(session, …)` |
| R-11 | Replace UI callbacks with Observer (Event Bus) | CS-01, BUG-02 | Zain Ul Abdin Jadoon | `test_low_stock_products_are_reported_after_sale`, `test_sale_completed_event_reaches_receipt_printer` |
| R-12 | Remove Dead Code | CS-08 | Shafiq Ullah | `test_architecture.py` (no leftover prints) |

---

## Zain Ul Abdin Jadoon (22i-2463) – Checkout and money (R-01, R-02, R-04)

> R-03 below is part of the checkout story but was done by Shafiq Ullah.

### R-01 Separate Domain from Presentation (Extract Class)

**Smell:** CS-02 (a model builds a Swing table), CS-05 (checkout math in three classes).

**Before** – `Transaction.java` mixes money rules with a Swing table model:

```java
public class Transaction {
    private double subtotal;
    private AbstractTableModel tableModel;          // GUI inside the model!
    public double getDiscountAmount() { return (discount.getPercent() / 100.0) * subtotal; }
    public double getBalance() { return getSubtotalAfterDiscount() - payment - getRedeemPointValue(); }
    public double getRedeemPointValue() { return redeemPoint * TransactionManager.POINT_TO_DOLLAR; }
    public TableModel getTableModel() { ... 30 lines of Swing code ... }
}
```

**After** – the math is in one pure class that knows nothing about screens or
databases (`pos/app/domain/pricing.py`):

```python
class PricingCalculator:
    def calculate(self, lines, *, discount_code=None, discount_percent=ZERO,
                  points_requested=0, amount_paid=ZERO, is_member=False) -> PriceBreakdown:
        subtotal = self.subtotal(lines)
        discount = self.discount_amount(subtotal, percent)
        total = subtotal - discount
        ...
        return PriceBreakdown(subtotal=..., total=..., points_redeemed=..., ...)
```

The table is now just an HTML template (`checkout.html`).

**Why:** The checkout rules can now be tested in a fraction of a second with
plain numbers. A new screen (or a phone app) can reuse the same class.

### R-02 Consolidate Duplicate Conditional Fragments

**Smell:** CS-05 and BUG-07 – the "how many points can be redeemed" rule was
written three times, and the three copies did not agree.

**Before:**

```java
// ConfirmPaymentDialog.java
int maxPoint = (int) (transaction.getSubtotalAfterDiscount() / TransactionManager.POINT_TO_DOLLAR);
if (memberPoint < maxPoint) maxPoint = memberPoint;
// Transaction.setDiscount  (compares POINTS with DOLLARS – BUG-07)
if (redeemPoint > total) redeemPoint = (int) total;
// TransactionManager.addTransaction
if (debitPointDollarValue > subtotalAfterDiscount)
    debitPoint = (int) (subtotalAfterDiscount / POINT_TO_DOLLAR);
```

**After** – two small, named methods used everywhere:

```python
def points_covering(self, total) -> int:
    """Most points the total can absorb, so points never turn into change."""
    return int((total / self.point_value).to_integral_value(rounding=ROUND_FLOOR))

def max_redeemable(self, total, member_points) -> int:
    return min(max(member_points, 0), self.points_covering(total))
```

**Why:** One rule, one place. The wrong-units bug simply disappeared because
there is no third copy any more.

### R-03 Move Function (business rules out of the GUI) – *Shafiq Ullah*

**Smell:** CS-04 – input rules only existed inside Swing dialogs.

**Before** – `ConfirmPaymentDialog.java` (inside a button click handler):

```java
if (paidAmount < 0) { JOptionPane.showMessageDialog(this, "Value cannot be negative."); return; }
int decimalIndex = input.indexOf('.');
if (decimalIndex >= 0 && input.length() - decimalIndex - 1 > 2) {
    JOptionPane.showMessageDialog(this, "Value cannot be in more that 2 decimal places."); return; }
```

and `DiscountPanel.java`:

```java
if (periodTextField.getText().contains(".")) { ... if (fracPart != 0) { showMessageDialog("The period input is not valid"); ...
```

**After** – the rules live in the domain/service layer and raise errors; the web
page just shows the message:

```python
# app/domain/money.py
def parse_payment(text: str) -> Decimal:
    ...
    if amount < 0:
        raise ValidationError("Value cannot be negative.")
    if "." in text and len(text.split(".", 1)[1]) > 2:
        raise ValidationError("Value cannot be in more than 2 decimal places.")
```

```python
# app/services/discount_service.py
if value != value.to_integral_value() or value < 0:
    raise ValidationError("The period input is not valid")
```

**Why:** Any screen gets the same checks for free, and they can be unit-tested.
(We also fixed the "more that" typo.)

### R-04 Replace Primitive with Object (money as `Decimal`)

**Smell:** CS-12 and BUG-05 – money was a `double`. The probe showed balances
like `-6.349999999999994`.

**Before:**

```java
private double subtotal;
subtotal += transactionItem.getQuantity() * product.getPrice();
public static String formatDollar(double amount) { return "$" + String.format("%.2f", amount); }
```

**After:**

```python
CENT = Decimal("0.01")
def to_money(value) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
```

The database also stores money as `NUMERIC(10,2)`.

**Why:** Cents are exact, so "is the balance ≤ 0?" can never be fooled by a
tiny rounding error.

---

## Shafiq Ullah (22i-2556) – Discounts and members (R-05 … R-08)

### R-05 Replace Magic Literal with Configuration

**Smell:** CS-06 and CS-13 – loyalty constants were hard-coded in
`TransactionManager`, and `Transaction` (a model) reached into that manager to
read them.

**Before:**

```java
public class TransactionManager {
    public static final int DOLLAR_TO_POINT = 10;
    public static final int POINT_TO_DOLLAR = 5;
// Transaction.java
return redeemPoint * TransactionManager.POINT_TO_DOLLAR;
```

**After** – `pos/app/config.py`:

```python
POINT_VALUE = Decimal(os.environ.get("POS_POINT_VALUE", "5"))
DOLLARS_PER_POINT = Decimal(os.environ.get("POS_DOLLARS_PER_POINT", "10"))
FIRST_PURCHASE_CODE = "MEMBER_FIRST"
SUBSEQUENT_PURCHASE_CODE = "MEMBER_SUBSEQ"
```

These are passed into `PricingCalculator` and `DiscountPolicy` by the
`Services` container.

**Why:** The shop can change the loyalty program without a programmer. It also
removes the backwards "model depends on manager" link.

### R-06 Replace Conditional with Polymorphism (Strategy)

**Smell:** CS-06 / CS-13 – one long filter used `instanceof`, a `-1` check and
hard-coded code strings.

**Before** – `DiscountManager.getMaxDiscount`:

```java
.filter(d -> {
    if (!d.isDiscountAvailable()) return false;
    if (!d.isMemberOnly()) return true;
    if (customer instanceof Member) {
        int loyaltyPoint = ((Member) customer).getLoyaltyPoint();
        String code = d.getCode().toUpperCase();
        if (code.equals("MEMBER_FIRST") && loyaltyPoint != -1) return false;
        if (code.equals("MEMBER_SUBSEQ") && loyaltyPoint == -1) return false;
        return true;
    }
    return false;
}).max(Comparator.comparing(Discount::getPercent));
```

**After** – each "who may use this?" rule is its own small class
(`pos/app/domain/discount_policy.py`):

```python
class EveryoneRule:
    def allows(self, customer): return True

class MembersOnlyRule:
    def allows(self, customer): return customer.is_member

class FirstPurchaseRule:
    def allows(self, customer): return customer.is_member and not customer.has_purchased

class SubsequentPurchaseRule:
    def allows(self, customer): return customer.is_member and customer.has_purchased

def rule_for(self, discount):
    if not discount.members_only:
        return EveryoneRule()
    return self._special_rules.get(discount.code.upper(), MembersOnlyRule())
```

**Why:** Adding a new kind of discount (for example "staff only") means adding
one small class, not editing a tricky `if` chain. Each rule has its own test.

### R-07 Replace Sentinel Value with an Explicit Field

**Smell:** CS-06 / DS-01 – `loyaltyPoint == -1` secretly meant "has never
bought anything". Every reader had to know this trick.

**Before:**

```java
loyaltyPoint = -1;   // in the Member constructor
/*package*/ void addLoyaltyPoint(int loyaltyPoint) {
    if (this.loyaltyPoint < 0) setLoyaltyPoint(loyaltyPoint);
    else this.loyaltyPoint += loyaltyPoint;
}
```

**After:**

```python
class Member(Base):
    loyalty_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # CHECK >= 0
    has_purchased: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

@staticmethod
def apply_sale_points(member, redeemed, earned):
    if redeemed > member.loyalty_points:
        raise BusinessRuleError("Loyalty Point is not enough")
    member.loyalty_points = member.loyalty_points - redeemed + earned
    member.has_purchased = True
```

**Why:** Points are always a real number of points. "Bought before?" is a clear
yes/no. The migration turns `-1` into `0 + has_purchased = false`, so the
discount result is the same as before (checked by golden scenario G2).

### R-08 Replace Error Code with Exception

**Smell:** CS-07 / BUG-04 – errors were printed to the console or returned as
`false`, and the screen never told the user.

**Before:**

```java
public boolean addDiscount(Discount discount) {
    if (discountMap.containsKey(code)) return false;     // DiscountPanel ignores this!
...
} catch (IOException e) {
    e.printStackTrace();                                  // 16 places like this
}
```

**After:**

```python
if self.discounts.get(code) is not None:
    raise BusinessRuleError(f"Discount code {code} already existed. Please input again")
```

and in the web layer, one helper shows any rule error to the user:

```python
def run_action(action, success_message=None):
    try:
        result = action()
    except PosError as error:
        services().session.rollback()
        flash(str(error), "error")
```

**Why:** The user always sees what went wrong, and a failed action never leaves
half-saved data behind (rollback).

---

## Zain Ul Abdin Jadoon – Data access and architecture (R-09, R-10, R-11)

> R-12 at the end of this section was done by Shafiq Ullah.

### R-09 Extract Superclass → Repository

**Smell:** CS-01 / CS-03 – six managers each had their own copy of `load()`,
`store()` and a table model.

**Before** (repeated with small changes in 6 classes):

```java
private void load() {
    try (Stream<String> stream = Files.lines(Paths.get(filename))) {
        stream.map(Util::splitCsv).forEach(a -> { ... });
    } catch (IOException e) { e.printStackTrace(); }
}
private void store() {
    Stream<String> stream = memberList.stream().sorted(...).map(Member::toString);
    try { Files.write(Paths.get(filename), (Iterable<String>) stream::iterator); }
    catch (IOException e) { e.printStackTrace(); }
}
```

**After** – one generic base class plus tiny subclasses
(`pos/app/repositories/__init__.py`):

```python
class Repository(Generic[T]):
    model: Type[T]
    def __init__(self, session): self.session = session
    def get(self, key): return self.session.get(self.model, key)
    def add(self, entity): self.session.add(entity); self.session.flush(); return entity
    def list_all(self): return list(self.session.scalars(select(self.model)))

class ProductRepository(Repository[Product]):
    model = Product
    def next_seq_no(self, category_id): ...
    def list_understocked(self): ...
```

**Why:** Storage code is written once. Services never write SQL. Changing from
SQLite to PostgreSQL only touches the connection URL.

### R-10 Replace Hand Wiring with a Factory and Dependency Injection

**Smell:** CS-09 / CS-14 – `StoreApplication.main` built everything with
hard-coded paths, and passed dependencies by writing anonymous subclasses of
abstract panels.

**Before:**

```java
ProductManager productManager = new ProductManager("data/Products.dat", categoryManager);
...
CheckoutPanel checkoutPanel = new CheckoutPanel() {
    @Override protected Product getProduct(String id) { return productManager.getProduct(id); }
    @Override protected Member getMember(String id) { return memberManager.getMember(id); }
    @Override protected Discount getDiscount(Customer c) { return discountManager.getMaxDiscount(c); }
};
```

**After:**

```python
def create_app(config=Config, database=None) -> Flask:        # app/__init__.py
    database = database or Database(config.DATABASE_URL)
    events = EventBus(); events.subscribe("sale_completed", ReceiptPrinter(...))
    ...

class Services:                                                # app/services/__init__.py
    def __init__(self, session, config, events=None, today=None, clock=None):
        self.catalog = CatalogService(CategoryRepository(session), ProductRepository(session))
        self.checkout = CheckoutService(catalog=self.catalog, members=self.members, ...)
```

**Why:** Tests can build the whole system with an in-memory database, a fixed
"today" and a fixed clock. Nothing is hard-coded.

### R-11 Replace UI Callbacks with an Observer (Event Bus)

**Smell:** CS-01 – business code called Swing methods like
`fireTableRowsInserted` to update screens. One missing `null` check caused
BUG-02 (a crash when stock went low).

**Before:**

```java
index = understockProductList.indexOf(product);
if (index > -1 && understockTableModel != null) understockTableModel.fireTableCellUpdated(index, 3);
else if (index == -1 && product.isUnderstock()) {
    understockProductList.add(product);
    understockTableModel.fireTableRowsInserted(rowIndex, rowIndex);   // NullPointerException
}
```

**After:**

```python
# app/services/inventory_service.py
if product.is_understocked and not was_low:
    self.events.publish("stock_low", product=product)

# app/__init__.py – listeners are plugged in from outside
events.subscribe("sale_completed", printer)
events.subscribe("stock_low", lambda product: log.warning("Low stock: %s ...", product.code))
```

**Why:** Services just announce what happened. They do not know who listens,
so they cannot crash because a listener is missing.

### R-12 Remove Dead Code – *Shafiq Ullah*

**Smell:** CS-08 – about 110 lines that never run.

**Removed / not carried over:**

| Legacy dead code | Why it was dead |
|---|---|
| `printer/Printer.java`: `count`, `id`, abstract `getTag()` | `getTag()` returned `null` in both subclasses and was never called |
| `printer/AdhesiveLabelPrinter.java` | never used anywhere |
| 40 commented lines in `Member.java`, 20 in `PublicCustomer.java`, `DiscountPanel` "Back" button | commented out |

The one useful piece – "print the receipt text" – became the small
`ReceiptPrinter` listener (R-11). `VendorManager` was *not* dead in spirit, but
no screen used it; its data is now shown in the Category report.

**Why:** Less code to read, nothing that looks important but isn't.

---

## 4.3 Bug fixes made during restructuring

These are not refactorings (they **change** behavior on purpose), so we list
them apart. Each has a test.

| Bug | Fix | Test |
|---|---|---|
| BUG-01 member sales loaded as PUBLIC | Correct check in migration; no load step any more | `test_member_sales_keep_their_member` |
| BUG-02 crash when stock goes low | No table models; Observer instead | `test_selling_into_low_stock_does_not_crash` |
| BUG-03 lower-case category lost | Category IDs saved in UPPER CASE | `test_lowercase_category_is_found_now` |
| BUG-04 silent duplicate discount | Raises an error that the page shows | `test_discount_choice_matches_legacy` |
| BUG-05 `double` money | `Decimal` + `NUMERIC(10,2)` | `test_money_is_exact_where_legacy_double_was_not` |
| BUG-06 `Calendar.HOUR` | Dates compared as whole days | `test_discount_active_dates` |
| BUG-07 points vs dollars | Single `points_covering` rule | `test_points_are_capped_so_they_never_become_change` |
| BUG-08 "Redeem Value" shown for public | Template shows it only for members | `test_full_member_checkout_in_the_browser` |
| BUG-10 today's sales missing from report | Filter by whole days | `test_todays_sales_show_in_todays_report` |

## 4.4 Before and after in numbers

| Measure | Legacy | New |
|---|---|---|
| Business classes that import Swing | 6 | 0 (checked by `test_architecture.py`) |
| Places the redeem limit is computed | 3 | 1 |
| Copies of load/store code | 6 | 1 base `Repository` |
| `printStackTrace()` / silent `false` errors | 16 + 1 | 0 |
| Longest method | ~200 lines (`getPaymentPanel`) | 40 lines (`complete_sale`) |
| Average function length | – | 6.5 lines (146 functions) |
| Application code (excl. tests) | 3,861 Java lines | 1,829 Python lines + 405 template lines |
| Automated tests | 45 (checkout math untested) | 91 (every rule BR-01…BR-20) |
