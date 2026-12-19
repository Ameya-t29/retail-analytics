-- Reusable views (created automatically by etl/load_data.py)
CREATE OR REPLACE VIEW daily_sales WITH (security_invoker = true) AS
SELECT i.invoice_date::date          AS sale_date,
       COUNT(DISTINCT i.invoice_no)  AS orders,
       COUNT(DISTINCT i.customer_id) AS customers,
       SUM(ii.quantity)              AS units,
       ROUND(SUM(ii.revenue), 2)     AS revenue
FROM invoice_items ii
JOIN invoices i ON i.invoice_no = ii.invoice_no
WHERE NOT i.is_cancelled
GROUP BY 1;