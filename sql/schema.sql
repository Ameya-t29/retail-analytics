-- Retail Analytics Platform: database schema
-- WARNING: running this script drops and recreates all four tables.

DROP TABLE IF EXISTS invoice_items CASCADE;
DROP TABLE IF EXISTS invoices      CASCADE;
DROP TABLE IF EXISTS products      CASCADE;
DROP TABLE IF EXISTS customers     CASCADE;

-- One row per customer
CREATE TABLE customers (
    customer_id  INTEGER PRIMARY KEY,
    country      TEXT    NOT NULL
);

-- One row per product (stock code)
CREATE TABLE products (
    stock_code   TEXT PRIMARY KEY,
    description  TEXT
);

-- One row per invoice (an order, or a cancellation if is_cancelled = TRUE)
CREATE TABLE invoices (
    invoice_no    TEXT      PRIMARY KEY,
    customer_id   INTEGER   NOT NULL REFERENCES customers (customer_id),
    invoice_date  TIMESTAMP NOT NULL,
    is_cancelled  BOOLEAN   NOT NULL DEFAULT FALSE
);

-- One row per line on an invoice.
-- item_id is a surrogate key: the same stock_code can appear twice on one invoice.
-- For cancelled invoices quantity and revenue are negative (returns).
CREATE TABLE invoice_items (
    item_id     BIGSERIAL     PRIMARY KEY,
    invoice_no  TEXT          NOT NULL REFERENCES invoices (invoice_no),
    stock_code  TEXT          NOT NULL REFERENCES products (stock_code),
    quantity    INTEGER       NOT NULL,
    unit_price  NUMERIC(10,2) NOT NULL,
    revenue     NUMERIC(12,2) NOT NULL
);

-- Indexes for the queries we will run most (time filters, per-customer, joins)
CREATE INDEX idx_invoices_date      ON invoices (invoice_date);
CREATE INDEX idx_invoices_customer  ON invoices (customer_id);
CREATE INDEX idx_items_invoice      ON invoice_items (invoice_no);
CREATE INDEX idx_items_stock        ON invoice_items (stock_code);