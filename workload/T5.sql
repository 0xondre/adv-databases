-- Kwartalne przeliczenie segmentów; benchmark wycofuje MERGE.
MERGE INTO customer c
USING (
  WITH spend AS (
    SELECT o.customer_id, SUM(l.line_net_amount) spend_12m
    FROM customer_order o JOIN order_line l ON l.order_id = o.order_id
    WHERE o.order_status = 'COMPLETED'
      AND o.ordered_at >= ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -12)
      AND o.ordered_at < TRUNC(SYSDATE, 'MM')
    GROUP BY o.customer_id
  ), last_purchase AS (
    SELECT customer_id, MAX(ordered_at) last_order_at
    FROM customer_order WHERE order_status = 'COMPLETED' GROUP BY customer_id
  ), balance AS (
    SELECT customer_id, SUM(points_delta) points_balance
    FROM loyalty_event GROUP BY customer_id
  ), base AS (
    SELECT c.customer_id, c.customer_segment,
           NVL(s.spend_12m,0) spend_12m, NVL(b.points_balance,0) points_balance,
           lp.last_order_at
    FROM customer c
    LEFT JOIN spend s ON s.customer_id = c.customer_id
    LEFT JOIN balance b ON b.customer_id = c.customer_id
    LEFT JOIN last_purchase lp ON lp.customer_id = c.customer_id
    WHERE c.account_status = 'ACTIVE'
  ), scored AS (
    SELECT b.*,
           PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY spend_12m) OVER () p95_spend
    FROM base b
  )
  SELECT customer_id,
         CASE WHEN spend_12m >= p95_spend OR points_balance > 3000 THEN 'VIP'
              WHEN customer_segment = 'VIP' AND
                   (last_order_at IS NULL OR last_order_at < ADD_MONTHS(SYSDATE, -6))
                   THEN 'STANDARD'
              ELSE customer_segment END new_segment
  FROM scored
) x
ON (c.customer_id = x.customer_id)
WHEN MATCHED THEN UPDATE SET
  c.customer_segment = x.new_segment,
  c.updated_at = CAST(SYSTIMESTAMP AS TIMESTAMP)
WHERE c.customer_segment <> x.new_segment;
