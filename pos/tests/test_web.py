"""End-to-end tests through the web pages (Flask test client)."""
import re

from tests.conftest import post


def test_every_page_needs_login(client):
    for url in ["/checkout", "/categories", "/members", "/products", "/inventory",
                "/discounts", "/reports", "/sales/1/receipt"]:
        response = client.get(url)
        assert response.status_code == 302 and "/login" in response.headers["Location"], url


def test_wrong_password_is_refused(client):
    response = post(client, "/login", {"username": "Stacy", "password": "nope"})
    assert b"Incorrect Username/Password." in response.data


def test_form_without_csrf_token_is_refused(logged_in):
    assert logged_in.post("/categories", data={"id": "BAG", "name": "Bags"}).status_code == 400


def test_all_pages_load(logged_in):
    for url in ["/checkout", "/categories", "/members", "/products", "/inventory", "/discounts",
                "/reports?tab=categories", "/reports?tab=products", "/reports?tab=members",
                "/reports?tab=transactions&start=2013-01-01&end=2013-12-31", "/sales/1/receipt"]:
        assert logged_in.get(url).status_code == 200, url


def test_full_member_checkout_in_the_browser(logged_in):
    c = logged_in
    post(c, "/checkout/add", {"product_code": "clo/2", "quantity": "10"})
    post(c, "/checkout/member", {"member_id": "F42563743156"})
    page = c.get("/checkout/payment").get_data(as_text=True)
    assert "$112.50" in page and "max 22" in page

    post(c, "/checkout/payment", {"points": "20", "amount_paid": "12.50"})
    page = c.get("/checkout/payment").get_data(as_text=True)
    assert re.search(r"Balance</dt>\s*<dd[^>]*>\$0.00", page)

    response = post(c, "/checkout/confirm")
    assert response.headers["Location"].endswith("/sales/4/receipt")
    receipt = c.get("/sales/4/receipt").get_data(as_text=True)
    assert "Transaction ID: 4" in receipt and "142" in receipt and "F42563743156" in receipt
    assert "No items yet." in c.get("/checkout").get_data(as_text=True)  # cart cleared


def test_insufficient_payment_shows_error(logged_in):
    post(logged_in, "/checkout/add", {"product_code": "STA/2", "quantity": "1"})
    post(logged_in, "/checkout/payment", {"amount_paid": "3.00"})
    page = post(logged_in, "/checkout/confirm", follow_redirects=True).get_data(as_text=True)
    assert "Insufficient Amount" in page


def test_bad_input_shows_message_instead_of_crashing(logged_in):
    page = post(logged_in, "/checkout/add", {"product_code": "NOPE/1", "quantity": "1"},
                follow_redirects=True).get_data(as_text=True)
    assert "Product ID is not valid" in page
    page = post(logged_in, "/discounts", {"code": "MEMBER_FIRST", "description": "x", "percent": "5",
                                          "applies_to": "A"}).get_data(as_text=True)
    assert "already existed" in page


def test_add_category_member_product_and_discount(logged_in):
    c = logged_in
    assert "Category added." in post(c, "/categories", {"id": "bag", "name": "Bags"},
                                     follow_redirects=True).get_data(as_text=True)
    assert "Member added." in post(c, "/members", {"id": "Z1", "name": "Zed"},
                                   follow_redirects=True).get_data(as_text=True)
    page = post(c, "/products", {"category_id": "BAG", "name": "Tote", "description": "Big", "quantity": "5",
                                 "price": "8.50", "barcode": "8888", "threshold": "2", "order_quantity": "10"},
                follow_redirects=True).get_data(as_text=True)
    assert "Product BAG/1 added." in page
    page = post(c, "/discounts", {"code": "sale5", "description": "Five", "start_date": "", "period": "",
                                  "percent": "5", "applies_to": "A"}, follow_redirects=True).get_data(as_text=True)
    assert "SALE5" in page


def test_inventory_purchase_order(logged_in):
    post(logged_in, "/checkout/add", {"product_code": "SNA/2", "quantity": "70"})
    post(logged_in, "/checkout/payment", {"amount_paid": "100"})
    receipt = post(logged_in, "/checkout/confirm", follow_redirects=True).get_data(as_text=True)
    assert "Alert! Product understock" in receipt and "SNA/2 (7 left)" in receipt
    assert "SNA/2" in logged_in.get("/inventory").get_data(as_text=True)
    page = post(logged_in, "/inventory/order", {"product": ["SNA/2"]}, follow_redirects=True)
    assert "Purchase order done for: SNA/2" in page.get_data(as_text=True)
    assert "All products have enough stock." in logged_in.get("/inventory").get_data(as_text=True)


def test_logout(logged_in):
    post(logged_in, "/logout")
    assert logged_in.get("/checkout").status_code == 302
