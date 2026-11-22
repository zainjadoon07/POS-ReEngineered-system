import sg.edu.nus.iss.se24_2ft.unit1.ca.category.Category;
import sg.edu.nus.iss.se24_2ft.unit1.ca.category.CategoryManager;
import sg.edu.nus.iss.se24_2ft.unit1.ca.customer.Customer;
import sg.edu.nus.iss.se24_2ft.unit1.ca.customer.PublicCustomer;
import sg.edu.nus.iss.se24_2ft.unit1.ca.customer.member.Member;
import sg.edu.nus.iss.se24_2ft.unit1.ca.customer.member.MemberManager;
import sg.edu.nus.iss.se24_2ft.unit1.ca.discount.Discount;
import sg.edu.nus.iss.se24_2ft.unit1.ca.discount.DiscountManager;
import sg.edu.nus.iss.se24_2ft.unit1.ca.product.Product;
import sg.edu.nus.iss.se24_2ft.unit1.ca.product.ProductManager;
import sg.edu.nus.iss.se24_2ft.unit1.ca.storekeeper.StoreKeeperManager;
import sg.edu.nus.iss.se24_2ft.unit1.ca.transaction.Transaction;
import sg.edu.nus.iss.se24_2ft.unit1.ca.transaction.TransactionItem;
import sg.edu.nus.iss.se24_2ft.unit1.ca.transaction.TransactionManager;

import java.io.IOException;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Collectors;

/**
 * Runs the REAL legacy classes (no GUI) on a fresh copy of data-sample and
 * prints the results as JSON. The JSON is saved as a "golden file" and the new
 * Python system must give the same answers (characterization testing).
 *
 * It also proves some bugs we found while reading the code.
 *
 * Usage: java -cp <legacy classes>;. LegacyProbe <data-sample dir> <work dir>
 */
public class LegacyProbe {
    private static final List<String> out = new ArrayList<>();
    private static Path sample, work;

    public static void main(String[] args) throws Exception {
        sample = Paths.get(args[0]);
        work = Paths.get(args[1]);

        // ---------- Checkout scenarios ----------
        checkout("G1_public_no_discount", null,
                new String[][]{{"CLO/1", "2"}, {"MUG/1", "3"}}, 0, 80.00);
        checkout("G2_new_member_first_purchase", "R64565FG4",
                new String[][]{{"STA/1", "4"}}, 0, 20.00);
        checkout("G3_member_redeems_points", "F42563743156",
                new String[][]{{"CLO/2", "10"}}, 20, 12.50);
        checkout("G4_redeem_capped_to_total", "X437F356",
                new String[][]{{"SNA/2", "7"}}, 5, 1.30);
        checkout("G5_insufficient_payment", null,
                new String[][]{{"STA/2", "1"}}, 0, 3.00);
        checkout("G6_same_product_merges", null,
                new String[][]{{"SNA/1", "2"}, {"SNA/1", "3"}}, 0, 10.00);

        // ---------- Discount selection ----------
        discountChoice();

        // ---------- Other rules ----------
        productIdGeneration();
        purchaseOrder();
        loginCheck();

        // ---------- Bug proofs ----------
        bugTransactionsLoadWrongCustomer();
        bugDeductQuantityCrash();

        System.out.println("{\n" + String.join(",\n", out) + "\n}");
    }

    // copy the sample data into a clean folder so every scenario starts the same
    private static Path freshData(String name) throws IOException {
        Path dir = work.resolve(name);
        if (Files.exists(dir)) {
            try (DirectoryStream<Path> ds = Files.newDirectoryStream(dir)) {
                for (Path p : ds) Files.delete(p);
            }
        } else Files.createDirectories(dir);
        try (DirectoryStream<Path> ds = Files.newDirectoryStream(sample)) {
            for (Path p : ds) Files.copy(p, dir.resolve(p.getFileName()));
        }
        return dir;
    }

    private static class Ctx {
        CategoryManager cm; ProductManager pm; MemberManager mm;
        DiscountManager dm; TransactionManager tm; Path dir;
    }

    private static Ctx load(String name) throws IOException {
        Ctx c = new Ctx();
        c.dir = freshData(name);
        c.cm = new CategoryManager(c.dir.resolve("Category.dat").toString());
        c.pm = new ProductManager(c.dir.resolve("Products.dat").toString(), c.cm);
        c.mm = new MemberManager(c.dir.resolve("Members.dat").toString());
        c.dm = new DiscountManager(c.dir.resolve("Discounts.dat").toString());
        c.tm = new TransactionManager(c.dir.resolve("Transactions.dat").toString(), c.pm, c.mm);
        // same as the GUI does: table models exist while the app runs
        c.pm.getTableModel(); c.pm.getUnderstockTableModel();
        c.mm.getTableModel(); c.tm.getTableModel();
        return c;
    }

    private static void checkout(String name, String memberId, String[][] items,
                                 int redeem, double payment) throws IOException {
        Ctx c = load(name);
        Transaction t = new Transaction();
        Customer customer = memberId == null ? null : c.mm.getMember(memberId);
        t.setCustomer(customer);
        for (String[] it : items)
            t.addTransactionItem(new TransactionItem(c.pm.getProduct(it[0]), Integer.parseInt(it[1])));

        Discount d = c.dm.getMaxDiscount(customer == null ? PublicCustomer.getInstance() : customer);
        t.setDiscount(d);
        t.setRedeemPoint(redeem);
        t.setPayment(payment);
        t.setDate(new Date());

        int pointsBefore = customer instanceof Member ? ((Member) customer).getLoyaltyPoint() : 0;
        String error = null;
        try {
            c.tm.addTransaction(t);
        } catch (IllegalArgumentException e) {
            error = e.getMessage();
        }

        Map<String, Object> m = new LinkedHashMap<>();
        m.put("member", memberId);
        m.put("items", Arrays.stream(items).map(a -> a[0] + "x" + a[1]).collect(Collectors.toList()));
        m.put("lines", t.getTransactionItemList().size());
        m.put("discount_code", d == null ? null : d.getCode());
        m.put("discount_percent", d == null ? 0 : d.getPercent());
        m.put("subtotal", round(t.getSubtotal()));
        m.put("discount_amount", round(t.getDiscountAmount()));
        m.put("total", round(t.getSubtotalAfterDiscount()));
        m.put("points_redeemed", t.getRedeemPoint());
        m.put("redeem_value", round(t.getRedeemPointValue()));
        m.put("payment", payment);
        m.put("change", round(-t.getBalance()));
        m.put("raw_balance", t.getBalance());
        m.put("points_earned", t.getCreditPoint());
        m.put("points_before", pointsBefore);
        m.put("points_after", customer instanceof Member ? ((Member) customer).getLoyaltyPoint() : 0);
        m.put("error", error);
        Map<String, Object> stock = new LinkedHashMap<>();
        for (String[] it : items) stock.put(it[0], c.pm.getProduct(it[0]).getQuantity());
        m.put("stock_after", stock);
        m.put("transaction_id", error == null ? t.getId() : null);
        put(name, m);
    }

    private static void discountChoice() throws IOException {
        Ctx c = load("discounts");
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("public_sample", code(c.dm.getMaxDiscount(PublicCustomer.getInstance())));
        m.put("new_member_sample", code(c.dm.getMaxDiscount(c.mm.getMember("R64565FG4"))));
        m.put("old_member_sample", code(c.dm.getMaxDiscount(c.mm.getMember("F42563743156"))));

        // add an "everyone, always" discount of 15%: beats SUBSEQ (10) but not FIRST (20)
        c.dm.addDiscount(new Discount("everyone15", "Everyone 15", null, -1, 15, false));
        m.put("public_with_all15", code(c.dm.getMaxDiscount(PublicCustomer.getInstance())));
        m.put("new_member_with_all15", code(c.dm.getMaxDiscount(c.mm.getMember("R64565FG4"))));
        m.put("old_member_with_all15", code(c.dm.getMaxDiscount(c.mm.getMember("F42563743156"))));
        m.put("duplicate_code_accepted", c.dm.addDiscount(new Discount("EVERYONE15", "dup", null, -1, 1, false)));

        // a future discount must be ignored
        Calendar cal = Calendar.getInstance(); cal.add(Calendar.DATE, 5);
        c.dm.addDiscount(new Discount("FUTURE90", "Future", cal.getTime(), 10, 90, false));
        // a discount that started 3 days ago and lasts 3 days is still on today
        cal = Calendar.getInstance(); cal.add(Calendar.DATE, -3);
        c.dm.addDiscount(new Discount("ENDS_TODAY", "Ends today", cal.getTime(), 3, 40, false));
        m.put("public_with_future_and_ends_today", code(c.dm.getMaxDiscount(PublicCustomer.getInstance())));
        put("discount_choice", m);
    }

    private static void productIdGeneration() throws IOException {
        Ctx c = load("product_id");
        Category mug = c.cm.getCategory("MUG");
        Product p = new Product("Big Mug", "Huge", 10, 12.0, 55555, 2, 10);
        c.pm.addProduct(mug, p);
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("new_mug_id", p.getId());
        String dupError = null;
        try { c.pm.addProduct(mug, new Product("X", "Y", 1, 1, 55555, 1, 1)); }
        catch (IllegalArgumentException e) { dupError = e.getMessage(); }
        m.put("duplicate_barcode_error", dupError);
        String catError = null;
        try { c.cm.addCategory(new Category("TOYS", "Toys")); }
        catch (IllegalArgumentException e) { catError = e.getMessage(); }
        m.put("four_letter_category_error", catError);
        // lower case category ID is saved as-is, but lookups upper-case the key
        c.cm.addCategory(new Category("toy", "Toys"));
        m.put("lowercase_category_found", c.cm.getCategory("toy") != null);
        put("product_rules", m);
    }

    private static void purchaseOrder() throws IOException {
        Ctx c = load("purchase_order");
        // make MUG/2 understocked by selling (400 -> 20, threshold 25)
        Transaction t = new Transaction();
        t.addTransactionItem(new TransactionItem(c.pm.getProduct("MUG/2"), 380));
        t.setPayment(10000);
        t.setDate(new Date());
        c.tm.addTransaction(t);
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("mug2_after_sale", c.pm.getProduct("MUG/2").getQuantity());
        m.put("mug2_understock", c.pm.getProduct("MUG/2").isUnderstock());
        TableModelIndex idx = new TableModelIndex(c.pm, "MUG/2");
        c.pm.generatePurchaseOrder(Collections.singletonList(idx.index));
        m.put("mug2_after_order", c.pm.getProduct("MUG/2").getQuantity());
        put("purchase_order", m);
    }

    private static class TableModelIndex {
        int index = -1;
        TableModelIndex(ProductManager pm, String id) {
            javax.swing.table.TableModel tm = pm.getUnderstockTableModel();
            for (int i = 0; i < tm.getRowCount(); i++)
                if (id.equals(tm.getValueAt(i, 0))) index = i;
        }
    }

    private static void loginCheck() throws IOException {
        Path dir = freshData("login");
        StoreKeeperManager skm = new StoreKeeperManager(dir.resolve("Storekeepers.dat").toString());
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("stacy_correct", skm.login("Stacy", "Dean56s"));
        m.put("stacy_wrong", skm.login("Stacy", "dean56s"));
        m.put("unknown_user", skm.login("Bob", "x"));
        m.put("name_case_sensitive", skm.login("stacy", "Dean56s"));
        put("login", m);
    }

    // BUG: TransactionManager.load() has the PUBLIC check upside down.
    private static void bugTransactionsLoadWrongCustomer() throws IOException {
        Ctx c = load("bug_load");
        Map<String, Object> m = new LinkedHashMap<>();
        List<String> before = Files.readAllLines(c.dir.resolve("Transactions.dat"));
        javax.swing.table.TableModel tm = c.tm.getTableModel();
        List<String> loaded = new ArrayList<>();
        for (int i = 0; i < tm.getRowCount(); i++)
            loaded.add(tm.getValueAt(i, 0) + ":" + tm.getValueAt(i, 4));
        m.put("file_before", before);
        m.put("customer_after_load", loaded);
        // any new sale rewrites the file -> member IDs are lost forever
        Transaction t = new Transaction();
        t.addTransactionItem(new TransactionItem(c.pm.getProduct("SNA/1"), 1));
        t.setPayment(5);
        t.setDate(new Date());
        c.tm.addTransaction(t);
        m.put("file_after_one_new_sale", Files.readAllLines(c.dir.resolve("Transactions.dat")));
        put("bug_transactions_lose_member", m);
    }

    // BUG: deductQuantity() calls understockTableModel without a null check.
    private static void bugDeductQuantityCrash() throws IOException {
        Path dir = freshData("bug_npe");
        CategoryManager cm = new CategoryManager(dir.resolve("Category.dat").toString());
        ProductManager pm = new ProductManager(dir.resolve("Products.dat").toString(), cm);
        String crash = null;
        try { pm.deductQuantity("SNA/2", 70); } // 77 -> 7, threshold 10 => becomes understock
        catch (NullPointerException e) { crash = "NullPointerException"; }
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("result", crash);
        put("bug_deduct_quantity_npe", m);
    }

    // ---------- tiny JSON helpers ----------
    private static String code(Discount d) { return d == null ? null : d.getCode(); }
    private static double round(double v) { return Math.round(v * 100.0) / 100.0; }

    private static void put(String key, Map<String, Object> m) { out.add("  " + json(key) + ": " + json(m)); }

    @SuppressWarnings("unchecked")
    private static String json(Object o) {
        if (o == null) return "null";
        if (o instanceof String) return "\"" + ((String) o).replace("\\", "\\\\").replace("\"", "\\\"") + "\"";
        if (o instanceof Number || o instanceof Boolean) return o.toString();
        if (o instanceof Map) {
            return "{" + ((Map<String, Object>) o).entrySet().stream()
                    .map(e -> json(e.getKey()) + ": " + json(e.getValue()))
                    .collect(Collectors.joining(", ")) + "}";
        }
        if (o instanceof Collection) {
            return "[" + ((Collection<Object>) o).stream().map(LegacyProbe::json)
                    .collect(Collectors.joining(", ")) + "]";
        }
        return json(o.toString());
    }
}
