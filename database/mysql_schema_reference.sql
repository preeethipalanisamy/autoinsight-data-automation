-- AutoInsight ORM schema reference for MySQL 8. Generated from app/models.py.
-- Review and apply via a migration workflow for any existing database.
SET FOREIGN_KEY_CHECKS=0;

-- Table: analytics_order_facts
CREATE TABLE analytics_order_facts (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	source_id VARCHAR(40) NOT NULL, 
	source_order_id VARCHAR(80) NOT NULL, 
	customer_key VARCHAR(80), 
	category_summary VARCHAR(500) NOT NULL, 
	category_breakdown JSON NOT NULL, 
	seller_summary VARCHAR(500) NOT NULL, 
	order_status VARCHAR(30) NOT NULL, 
	order_value NUMERIC(12, 2) NOT NULL, 
	payment_status VARCHAR(30) NOT NULL, 
	payment_value NUMERIC(12, 2) NOT NULL, 
	review_score FLOAT, 
	item_count INTEGER NOT NULL, 
	order_timestamp DATETIME(6) NOT NULL, 
	source_updated_at DATETIME(6) NOT NULL, 
	loaded_at DATETIME(6) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_fact_source_order UNIQUE (source_id, source_order_id)
);
CREATE INDEX ix_analytics_order_facts_order_status ON analytics_order_facts (order_status);
CREATE INDEX ix_analytics_order_facts_source_id ON analytics_order_facts (source_id);
CREATE INDEX ix_analytics_order_facts_order_timestamp ON analytics_order_facts (order_timestamp);
CREATE INDEX ix_analytics_order_facts_customer_key ON analytics_order_facts (customer_key);
CREATE INDEX ix_analytics_order_facts_source_updated_at ON analytics_order_facts (source_updated_at);

-- Table: categories
CREATE TABLE categories (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	slug VARCHAR(80) NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	description VARCHAR(250) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (slug), 
	UNIQUE (name)
);

-- Table: customers
CREATE TABLE customers (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	customer_code VARCHAR(36) NOT NULL, 
	full_name VARCHAR(120) NOT NULL, 
	email VARCHAR(190) NOT NULL, 
	password_hash VARCHAR(256) NOT NULL, 
	city VARCHAR(100) NOT NULL, 
	state VARCHAR(80) NOT NULL, 
	is_admin BOOL NOT NULL, 
	is_active BOOL NOT NULL, 
	created_at DATETIME(6) NOT NULL, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_customers_email ON customers (email);
CREATE UNIQUE INDEX ix_customers_customer_code ON customers (customer_code);

-- Table: pipeline_runs
CREATE TABLE pipeline_runs (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	run_type VARCHAR(30) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	records_read INTEGER NOT NULL, 
	records_loaded INTEGER NOT NULL, 
	records_updated INTEGER NOT NULL, 
	records_rejected INTEGER NOT NULL, 
	duplicates_skipped INTEGER NOT NULL, 
	started_at DATETIME(6) NOT NULL, 
	finished_at DATETIME(6), 
	duration_seconds FLOAT NOT NULL, 
	message TEXT NOT NULL, 
	PRIMARY KEY (id)
);
CREATE INDEX ix_pipeline_runs_status ON pipeline_runs (status);

-- Table: pipeline_watermarks
CREATE TABLE pipeline_watermarks (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	pipeline_name VARCHAR(80) NOT NULL, 
	`last_value` VARCHAR(80) NOT NULL, 
	updated_at DATETIME(6) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (pipeline_name)
);

-- Table: raw_source_records
CREATE TABLE raw_source_records (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	source_id VARCHAR(40) NOT NULL, 
	entity_name VARCHAR(80) NOT NULL, 
	source_key VARCHAR(100) NOT NULL, 
	payload JSON NOT NULL, 
	ingested_at DATETIME(6) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_raw_source_key UNIQUE (source_id, entity_name, source_key)
);
CREATE INDEX ix_raw_source_records_source_id ON raw_source_records (source_id);

-- Table: sellers
CREATE TABLE sellers (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	seller_code VARCHAR(36) NOT NULL, 
	seller_name VARCHAR(120) NOT NULL, 
	city VARCHAR(100) NOT NULL, 
	state VARCHAR(80) NOT NULL, 
	is_active BOOL NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (seller_code)
);

-- Table: data_quality_issues
CREATE TABLE data_quality_issues (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	pipeline_run_id INTEGER, 
	source_id VARCHAR(40) NOT NULL, 
	severity VARCHAR(20) NOT NULL, 
	rule_code VARCHAR(80) NOT NULL, 
	details TEXT NOT NULL, 
	record_key VARCHAR(100), 
	created_at DATETIME(6) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(pipeline_run_id) REFERENCES pipeline_runs (id)
);

-- Table: orders
CREATE TABLE orders (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_code VARCHAR(40) NOT NULL, 
	customer_id INTEGER NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	total_amount NUMERIC(12, 2) NOT NULL, 
	source_id VARCHAR(40) NOT NULL, 
	idempotency_key VARCHAR(100), 
	created_at DATETIME(6) NOT NULL, 
	updated_at DATETIME(6) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(customer_id) REFERENCES customers (id), 
	UNIQUE (idempotency_key)
);
CREATE UNIQUE INDEX ix_orders_order_code ON orders (order_code);
CREATE INDEX ix_orders_updated_at ON orders (updated_at);
CREATE INDEX ix_orders_status ON orders (status);
CREATE INDEX ix_orders_created_at ON orders (created_at);
CREATE INDEX ix_orders_customer_id ON orders (customer_id);

-- Table: products
CREATE TABLE products (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	sku VARCHAR(40) NOT NULL, 
	name VARCHAR(160) NOT NULL, 
	description TEXT NOT NULL, 
	price NUMERIC(12, 2) NOT NULL, 
	image_key VARCHAR(40) NOT NULL, 
	category_id INTEGER NOT NULL, 
	seller_id INTEGER NOT NULL, 
	is_active BOOL NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(category_id) REFERENCES categories (id), 
	FOREIGN KEY(seller_id) REFERENCES sellers (id)
);
CREATE INDEX ix_products_name ON products (name);
CREATE UNIQUE INDEX ix_products_sku ON products (sku);

-- Table: fulfillment_events
CREATE TABLE fulfillment_events (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	event_type VARCHAR(40) NOT NULL, 
	location VARCHAR(120) NOT NULL, 
	occurred_at DATETIME(6) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id)
);
CREATE INDEX ix_fulfillment_events_order_id ON fulfillment_events (order_id);

-- Table: inventory
CREATE TABLE inventory (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	product_id INTEGER NOT NULL, 
	quantity_available INTEGER NOT NULL, 
	reorder_level INTEGER NOT NULL, 
	updated_at DATETIME(6) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (product_id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);

-- Table: order_items
CREATE TABLE order_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	unit_price NUMERIC(12, 2) NOT NULL, 
	line_total NUMERIC(12, 2) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_order_item_quantity_positive CHECK (quantity > 0), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
);
CREATE INDEX ix_order_items_order_id ON order_items (order_id);

-- Table: order_status_history
CREATE TABLE order_status_history (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	from_status VARCHAR(30), 
	to_status VARCHAR(30) NOT NULL, 
	note VARCHAR(250) NOT NULL, 
	occurred_at DATETIME(6) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id)
);
CREATE INDEX ix_order_status_history_order_id ON order_status_history (order_id);

-- Table: payments
CREATE TABLE payments (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	payment_reference VARCHAR(50) NOT NULL, 
	method VARCHAR(30) NOT NULL, 
	amount NUMERIC(12, 2) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	created_at DATETIME(6) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	UNIQUE (payment_reference)
);
CREATE INDEX ix_payments_order_id ON payments (order_id);

SET FOREIGN_KEY_CHECKS=1;
