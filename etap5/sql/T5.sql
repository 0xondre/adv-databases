UPDATE customer c
SET c.customer_segment = x.new_segment,
    c.updated_at = CAST(TIMESTAMP '2026-10-01 00:00:00' AS TIMESTAMP)
FROM (
  WITH spend AS (
    SELECT o.customer_id,
           SUM(CASE WHEN o.ordered_at < ADD_MONTHS(TRUNC(DATE '2026-10-01', 'MM'), -6)
                    THEN l.line_net_amount ELSE 0 END) spend_h1,
           SUM(CASE WHEN o.ordered_at >= ADD_MONTHS(TRUNC(DATE '2026-10-01', 'MM'), -6)
                    THEN l.line_net_amount ELSE 0 END) spend_h2
    FROM customer_order o JOIN order_line l ON l.order_id = o.order_id
    WHERE o.order_status = 'COMPLETED'
      AND o.ordered_at >= ADD_MONTHS(TRUNC(DATE '2026-10-01', 'MM'), -12)
      AND o.ordered_at < TRUNC(DATE '2026-10-01', 'MM')
    GROUP BY o.customer_id
  ), last_purchase AS (
    SELECT customer_id, MAX(ordered_at) last_order_at
    FROM customer_order WHERE order_status = 'COMPLETED' GROUP BY customer_id
  ), balance AS (
    SELECT customer_id, SUM(points_delta) points_balance
    FROM loyalty_event GROUP BY customer_id
  ), base AS (
    SELECT c.customer_id, c.customer_segment, c.region_code,
           NVL(s.spend_h1,0) spend_h1, NVL(s.spend_h2,0) spend_h2, NVL(b.points_balance,0) points_balance,
           lp.last_order_at
    FROM customer c
    LEFT JOIN spend s ON s.customer_id = c.customer_id
    LEFT JOIN balance b ON b.customer_id = c.customer_id
    LEFT JOIN last_purchase lp ON lp.customer_id = c.customer_id
    WHERE c.account_status = 'ACTIVE'
  ), scored AS (
    SELECT b.*,
           PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY spend_h1) OVER (PARTITION BY region_code) p95_h1,
           PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY spend_h2) OVER (PARTITION BY region_code) p95_h2
    FROM base b
  )
  SELECT customer_id,
         CASE WHEN (spend_h1 >= p95_h1 AND spend_h2 >= p95_h2 AND spend_h2 > 0)
                   OR points_balance > 3000 THEN 'VIP'
              WHEN customer_segment = 'VIP' AND
                   (last_order_at IS NULL OR last_order_at < ADD_MONTHS(DATE '2026-10-01', -6))
                   THEN 'STANDARD'
              ELSE customer_segment END new_segment
  FROM scored
) x
WHERE c.customer_id = x.customer_id
  AND c.customer_segment <> x.new_segment;
