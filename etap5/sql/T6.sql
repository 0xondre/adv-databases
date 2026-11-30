DELETE FROM customer_order o
WHERE o.customer_id IN (
  SELECT x.customer_id
  FROM customer c
  JOIN customer_order x ON x.customer_id = c.customer_id
  LEFT JOIN (SELECT DISTINCT order_id FROM loyalty_event WHERE order_id IS NOT NULL) e
    ON e.order_id = x.order_id
  WHERE c.account_status = 'CLOSED'
  GROUP BY x.customer_id
  HAVING MAX(CASE WHEN x.order_status <> 'CANCELLED' OR x.ordered_at >= DATE '2026-10-01' - 90
                    OR e.order_id IS NOT NULL THEN 1 ELSE 0 END) = 0
);
