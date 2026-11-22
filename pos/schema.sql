-- Generated from app/models.py by `python -m migration.schema_sql`.
-- Do not edit by hand. Dialect: SQLite.

CREATE TABLE category (
	id VARCHAR(3) NOT NULL,
	name VARCHAR(100) NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT ck_category_id_len CHECK (length(id) = 3)
);

CREATE TABLE discount (
	code VARCHAR(30) NOT NULL,
	description VARCHAR(255) NOT NULL,
	start_date DATE,
	period_days INTEGER,
	percent NUMERIC(5, 2) NOT NULL,
	members_only BOOLEAN NOT NULL,
	PRIMARY KEY (code),
	CONSTRAINT ck_discount_percent CHECK (percent > 0 AND percent <= 100),
	CONSTRAINT ck_discount_period CHECK (period_days IS NULL OR period_days >= 0)
);

CREATE TABLE member (
	id VARCHAR(30) NOT NULL,
	name VARCHAR(100) NOT NULL,
	loyalty_points INTEGER NOT NULL,
	has_purchased BOOLEAN NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT ck_member_points CHECK (loyalty_points >= 0)
);

CREATE TABLE store_keeper (
	id INTEGER NOT NULL,
	username VARCHAR(50) NOT NULL,
	password_hash VARCHAR(255) NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (username)
);

CREATE TABLE vendor (
	id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	description VARCHAR(255) NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (name)
);

CREATE TABLE category_vendor (
	category_id VARCHAR(3) NOT NULL,
	vendor_id INTEGER NOT NULL,
	PRIMARY KEY (category_id, vendor_id),
	FOREIGN KEY(category_id) REFERENCES category (id),
	FOREIGN KEY(vendor_id) REFERENCES vendor (id)
);

CREATE TABLE product (
	id INTEGER NOT NULL,
	category_id VARCHAR(3) NOT NULL,
	seq_no INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	description VARCHAR(255) NOT NULL,
	quantity INTEGER NOT NULL,
	unit_price NUMERIC(10, 2) NOT NULL,
	barcode VARCHAR(32) NOT NULL,
	reorder_threshold INTEGER NOT NULL,
	order_quantity INTEGER NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_product_category_seq UNIQUE (category_id, seq_no),
	CONSTRAINT ck_product_quantity CHECK (quantity >= 0),
	CONSTRAINT ck_product_price CHECK (unit_price >= 0),
	CONSTRAINT ck_product_threshold CHECK (reorder_threshold >= 0),
	CONSTRAINT ck_product_order_qty CHECK (order_quantity >= 0),
	FOREIGN KEY(category_id) REFERENCES category (id),
	UNIQUE (barcode)
);

CREATE TABLE sale (
	id INTEGER NOT NULL,
	member_id VARCHAR(30),
	sold_at DATETIME NOT NULL,
	subtotal NUMERIC(10, 2) NOT NULL,
	discount_code VARCHAR(30),
	discount_percent NUMERIC(5, 2),
	discount_amount NUMERIC(10, 2),
	points_redeemed INTEGER,
	redeem_value NUMERIC(10, 2),
	amount_paid NUMERIC(10, 2),
	change_given NUMERIC(10, 2),
	points_earned INTEGER,
	is_migrated BOOLEAN NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(member_id) REFERENCES member (id),
	FOREIGN KEY(discount_code) REFERENCES discount (code)
);

CREATE TABLE sale_item (
	sale_id INTEGER NOT NULL,
	product_id INTEGER NOT NULL,
	quantity INTEGER NOT NULL,
	unit_price NUMERIC(10, 2) NOT NULL,
	PRIMARY KEY (sale_id, product_id),
	CONSTRAINT ck_sale_item_qty CHECK (quantity > 0),
	FOREIGN KEY(sale_id) REFERENCES sale (id),
	FOREIGN KEY(product_id) REFERENCES product (id)
);
