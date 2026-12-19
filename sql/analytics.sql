-- Query 1: Monthly revenue and growth
WITH monthly AS (
  SELECT DATE_TRUNC('month', i.invoice_date)::date AS month,
         ROUND(SUM(ii.revenue), 2) AS revenue
  FROM invoice_items ii
  JOIN invoices i ON i.invoice_no = ii.invoice_no
  WHERE NOT i.is_cancelled
  GROUP BY 1
)
SELECT month,
       revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
             / NULLIF(LAG(revenue) OVER (ORDER BY month), 0), 1) AS mom_growth_pct
FROM monthly
ORDER BY month;

-- Query 2: Revenue by country
SELECT c.country,
       ROUND(SUM(ii.revenue), 2) AS revenue,
       ROUND(100.0 * SUM(ii.revenue) / SUM(SUM(ii.revenue)) OVER (), 1) AS pct_of_total
FROM invoice_items ii
JOIN invoices  i ON i.invoice_no  = ii.invoice_no
JOIN customers c ON c.customer_id = i.customer_id
WHERE NOT i.is_cancelled
GROUP BY c.country
ORDER BY revenue DESC
LIMIT 10;

-- Query 3: Orders and average order value by month
WITH order_totals AS (
  SELECT i.invoice_no,
         DATE_TRUNC('month', i.invoice_date)::date AS month,
         SUM(ii.revenue) AS order_value
  FROM invoice_items ii
  JOIN invoices i ON i.invoice_no = ii.invoice_no
  WHERE NOT i.is_cancelled
  GROUP BY i.invoice_no, 2
)
SELECT month,
       COUNT(*) AS orders,
       ROUND(AVG(order_value), 2) AS avg_order_value
FROM order_totals
GROUP BY month
ORDER BY month;

-- Query 4: New vs returning customers per month
WITH first_purchase AS (
  SELECT customer_id, MIN(invoice_date) AS first_date
  FROM invoices
  WHERE NOT is_cancelled
  GROUP BY customer_id
),
monthly AS (
  SELECT DATE_TRUNC('month', i.invoice_date)::date AS month,
         i.customer_id,
         (DATE_TRUNC('month', i.invoice_date) = DATE_TRUNC('month', f.first_date)) AS is_new
  FROM invoices i
  JOIN first_purchase f ON f.customer_id = i.customer_id
  WHERE NOT i.is_cancelled
)
SELECT month,
       COUNT(DISTINCT customer_id) FILTER (WHERE is_new)     AS new_customers,
       COUNT(DISTINCT customer_id) FILTER (WHERE NOT is_new) AS returning_customers
FROM monthly
GROUP BY month
ORDER BY month;

-- Query 5: Top 10 customers
WITH cust AS (
  SELECT i.customer_id, SUM(ii.revenue) AS revenue
  FROM invoice_items ii
  JOIN invoices i ON i.invoice_no = ii.invoice_no
  WHERE NOT i.is_cancelled
  GROUP BY i.customer_id
)
SELECT RANK() OVER (ORDER BY revenue DESC) AS rank,
       customer_id,
       ROUND(revenue, 2) AS revenue,
       ROUND(100.0 * revenue / SUM(revenue) OVER (), 2) AS pct_of_total
FROM cust
ORDER BY rank
LIMIT 10;

-- Query 6: The 80/20 test (your headline finding)
WITH cust AS (
  SELECT i.customer_id, SUM(ii.revenue) AS revenue
  FROM invoice_items ii
  JOIN invoices i ON i.invoice_no = ii.invoice_no
  WHERE NOT i.is_cancelled
  GROUP BY i.customer_id
),
ranked AS (
  SELECT revenue, NTILE(5) OVER (ORDER BY revenue DESC) AS quintile
  FROM cust
)
SELECT quintile,
       COUNT(*) AS customers,
       ROUND(SUM(revenue), 2) AS revenue,
       ROUND(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 1) AS pct_of_revenue
FROM ranked
GROUP BY quintile
ORDER BY quintile;

-- Query 7: Create a reusable view (needed for Day 3 forecasting)
CREATE OR REPLACE VIEW daily_sales WITH (security_invoker = true) AS
SELECT i.invoice_date::date AS sale_date,
       COUNT(DISTINCT i.invoice_no)   AS orders,
       COUNT(DISTINCT i.customer_id)  AS customers,
       SUM(ii.quantity)               AS units,
       ROUND(SUM(ii.revenue), 2)      AS revenue
FROM invoice_items ii
JOIN invoices i ON i.invoice_no = ii.invoice_no
WHERE NOT i.is_cancelled
GROUP BY 1;

SELECT * FROM daily_sales ORDER BY sale_date LIMIT 10;