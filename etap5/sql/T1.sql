WITH product_sales AS (
  SELECT TRUNC(o.ordered_at, 'MM') month_start, l.product_id, SUM(l.quantity) units_sold
  FROM customer_order o JOIN order_line l ON l.order_id = o.order_id
  WHERE o.order_status = 'COMPLETED'
    AND o.ordered_at >= ADD_MONTHS(TRUNC(DATE '2026-10-01', 'MM'), -24)
    AND o.ordered_at < TRUNC(DATE '2026-10-01', 'MM')
  GROUP BY TRUNC(o.ordered_at, 'MM'), l.product_id
), top_products AS (
  SELECT month_start, product_id,
         PERCENT_RANK() OVER (PARTITION BY month_start ORDER BY units_sold DESC) product_rank
  FROM product_sales
), bestseller_lines AS (
  SELECT tp.month_start, o.order_id, o.customer_id, u.customer_segment, p.category,
         CASE WHEN u.birth_date IS NULL THEN 'BRAK DANYCH'
              WHEN MONTHS_BETWEEN(TRUNC(o.ordered_at), u.birth_date) < 12 * 30 THEN '<30'
              WHEN MONTHS_BETWEEN(TRUNC(o.ordered_at), u.birth_date) < 12 * 45 THEN '30-44'
              WHEN MONTHS_BETWEEN(TRUNC(o.ordered_at), u.birth_date) < 12 * 60 THEN '45-59'
              ELSE '60+' END age_group,
         CASE WHEN TRUNC(o.ordered_at) - TRUNC(o.ordered_at, 'IW') >= 5 THEN 1 ELSE 0 END is_weekend,
         l.quantity, l.line_net_amount
  FROM customer_order o
  JOIN customer u ON u.customer_id = o.customer_id AND u.account_status = 'ACTIVE'
  JOIN order_line l ON l.order_id = o.order_id
  JOIN product p ON p.product_id = l.product_id
  JOIN top_products tp ON tp.month_start = TRUNC(o.ordered_at, 'MM')
                      AND tp.product_id = l.product_id AND tp.product_rank <= 0.05
  WHERE o.order_status = 'COMPLETED'
    AND o.ordered_at >= ADD_MONTHS(TRUNC(DATE '2026-10-01', 'MM'), -24)
    AND o.ordered_at < TRUNC(DATE '2026-10-01', 'MM')
), group_month AS (
  SELECT month_start, customer_segment, age_group, category,
         COUNT(DISTINCT customer_id) customers, COUNT(DISTINCT order_id) order_count,
         SUM(quantity) units, SUM(line_net_amount) net_sales,
         ROUND(100 * SUM(CASE WHEN is_weekend = 1 THEN line_net_amount ELSE 0 END)
               / NULLIF(SUM(line_net_amount), 0), 2) weekend_share_pct
  FROM bestseller_lines
  GROUP BY month_start, customer_segment, age_group, category
), measures AS (
  SELECT g.*,
         ROUND(net_sales / customers, 2) net_per_customer,
         ROUND(100 * RATIO_TO_REPORT(net_sales) OVER (PARTITION BY month_start), 2) month_share_pct,
         LAG(month_start) OVER (PARTITION BY customer_segment, age_group, category
                                ORDER BY month_start) prev_month,
         LAG(net_sales) OVER (PARTITION BY customer_segment, age_group, category
                              ORDER BY month_start) prev_net,
         LAG(month_start) OVER (PARTITION BY customer_segment, age_group, category,
                                             EXTRACT(MONTH FROM month_start)
                                ORDER BY month_start) last_year_month,
         LAG(net_sales) OVER (PARTITION BY customer_segment, age_group, category,
                                           EXTRACT(MONTH FROM month_start)
                              ORDER BY month_start) last_year_net,
         DENSE_RANK() OVER (PARTITION BY month_start, customer_segment
                            ORDER BY net_sales DESC) segment_rank
  FROM group_month g
)
SELECT TO_CHAR(month_start, 'YYYY-MM') miesiac,
       TO_CHAR(month_start, 'FMMonth', 'NLS_DATE_LANGUAGE=POLISH') nazwa_miesiaca,
       TO_CHAR(month_start, 'YYYY') || '-Q' || TO_CHAR(month_start, 'Q') kwartal,
       customer_segment, age_group, category, segment_rank,
       customers, order_count, units, net_sales, net_per_customer,
       month_share_pct, weekend_share_pct,
       CASE WHEN prev_month = ADD_MONTHS(month_start, -1)
            THEN net_sales - prev_net END mom_change,
       CASE WHEN last_year_month = ADD_MONTHS(month_start, -12)
            THEN ROUND(100 * (net_sales - last_year_net) / NULLIF(last_year_net, 0), 2) END yoy_change_pct
FROM measures
WHERE month_start >= ADD_MONTHS(TRUNC(DATE '2026-10-01', 'MM'), -12) AND segment_rank <= 10
ORDER BY month_start, customer_segment, segment_rank;
