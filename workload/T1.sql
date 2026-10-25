-- Miesięczny ranking aktywnych klientów kupujących bestsellery.
WITH order_stats AS (
  SELECT o.order_id, o.customer_id, TRUNC(o.ordered_at, 'MM') month_start,
         COUNT(*) line_count, SUM(l.quantity) units,
         AVG(SUM(l.quantity)) OVER (PARTITION BY o.customer_id) avg_customer_units
  FROM customer_order o JOIN order_line l ON l.order_id = o.order_id
  WHERE o.order_status = 'COMPLETED'
    AND o.ordered_at >= ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -12)
    AND o.ordered_at < TRUNC(SYSDATE, 'MM')
  GROUP BY o.order_id, o.customer_id, TRUNC(o.ordered_at, 'MM')
), product_sales AS (
  SELECT TRUNC(o.ordered_at, 'MM') month_start, l.product_id,
         SUM(l.quantity) units_sold
  FROM customer_order o JOIN order_line l ON l.order_id = o.order_id
  WHERE o.order_status = 'COMPLETED'
    AND o.ordered_at >= ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -12)
    AND o.ordered_at < TRUNC(SYSDATE, 'MM')
  GROUP BY TRUNC(o.ordered_at, 'MM'), l.product_id
), top_products AS (
  SELECT month_start, product_id,
         ROW_NUMBER() OVER (PARTITION BY month_start ORDER BY units_sold DESC, product_id) product_rank
  FROM product_sales
), customer_month AS (
  SELECT s.month_start, s.customer_id, c.customer_segment, c.region_code,
         COUNT(DISTINCT s.order_id) order_count,
         SUM(l.quantity) units, SUM(l.line_net_amount) net_spend
  FROM order_stats s
  JOIN customer c ON c.customer_id = s.customer_id AND c.account_status = 'ACTIVE'
  JOIN order_line l ON l.order_id = s.order_id
  JOIN product p ON p.product_id = l.product_id
  JOIN top_products tp ON tp.month_start = s.month_start
                      AND tp.product_id = p.product_id AND tp.product_rank <= 10
  WHERE s.line_count >= 3 AND s.units > s.avg_customer_units
  GROUP BY s.month_start, s.customer_id, c.customer_segment, c.region_code
), ranked AS (
  SELECT m.*,
         DENSE_RANK() OVER (PARTITION BY month_start, customer_segment, region_code
                            ORDER BY net_spend DESC) region_rank,
         LAG(net_spend) OVER (PARTITION BY customer_id ORDER BY month_start) previous_spend,
         LAG(month_start) OVER (PARTITION BY customer_id ORDER BY month_start) previous_month,
         SUM(net_spend) OVER (PARTITION BY customer_id ORDER BY month_start) running_spend,
         ROW_NUMBER() OVER (PARTITION BY month_start, customer_segment
                            ORDER BY net_spend DESC, customer_id) segment_rank
  FROM customer_month m
)
SELECT month_start, customer_segment, region_code, customer_id,
       order_count, units, net_spend, region_rank,
       CASE WHEN previous_month = ADD_MONTHS(month_start, -1)
            THEN net_spend - previous_spend END month_change,
       running_spend, segment_rank
FROM ranked WHERE segment_rank <= 20
ORDER BY month_start, customer_segment, segment_rank;
