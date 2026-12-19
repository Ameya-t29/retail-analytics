-- Day 1 sanity checks: run these in the Supabase SQL editor (or any SQL client)

-- 1. Row counts per table
SELECT 'customers' AS table_name, COUNT(*) AS rows FROM customers
UNION ALL SELECT 'products',      COUNT(*) FROM products
UNION ALL SELECT 'invoices',      COUNT(*) FROM invoices
UNION ALL SELECT 'invoice_items', COUNT(*) FROM invoice_items;

-- 2. Overall numbers: net revenue, sales only, returns only
SELECT
    ROUND(SUM(ii.revenue), 2)                                      AS net_revenue,
    ROUND(SUM(ii.revenue) FILTER (WHERE NOT i.is_cancelled), 2)    AS sales_revenue,
    ROUND(SUM(ii.revenue) FILTER (WHERE i.is_cancelled), 2)        AS returns_revenue
FROM invoice_items ii
JOIN invoices i ON i.invoice_no = ii.invoice_no;

-- 3. Date range of the data
SELECT MIN(invoice_date) AS first_invoice, MAX(invoice_date) AS last_invoice FROM invoices;

-- 4. Done-when test: a query joining all four tables (top 10 products by sales)
SELECT p.stock_code,
       p.description,
       SUM(ii.quantity)           AS units_sold,
       ROUND(SUM(ii.revenue), 2)  AS revenue
FROM invoice_items ii
JOIN invoices  i ON i.invoice_no  = ii.invoice_no
JOIN customers c ON c.customer_id = i.customer_id
JOIN products  p ON p.stock_code  = ii.stock_code
WHERE NOT i.is_cancelled
GROUP BY p.stock_code, p.description
ORDER BY revenue DESC
LIMIT 10;

-- 5. Integrity checks: every result below should be 0
SELECT COUNT(*) AS items_without_invoice
FROM invoice_items ii LEFT JOIN invoices i ON i.invoice_no = ii.invoice_no
WHERE i.invoice_no IS NULL;

SELECT COUNT(*) AS invoices_without_customer
FROM invoices i LEFT JOIN customers c ON c.customer_id = i.customer_id
WHERE c.customer_id IS NULL;

SELECT COUNT(*) AS normal_invoices_with_negative_qty
FROM invoice_items ii JOIN invoices i ON i.invoice_no = ii.invoice_no
WHERE NOT i.is_cancelled AND ii.quantity <= 0;