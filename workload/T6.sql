-- Usunięcie jednej partii 100 kwalifikujących się zamówień i ich pozycji.
-- Benchmark wycofuje obie instrukcje przez ROLLBACK.
DELETE FROM order_line l
WHERE l.order_id IN (
  SELECT order_id FROM (
    SELECT o.order_id
    FROM customer_order o JOIN customer c ON c.customer_id = o.customer_id
    WHERE o.order_status = 'CANCELLED'
      AND c.account_status = 'CLOSED'
      AND o.ordered_at < SYSDATE - 90
      AND NOT EXISTS (SELECT 1 FROM loyalty_event e WHERE e.order_id = o.order_id)
    ORDER BY o.order_id FETCH FIRST 100 ROWS ONLY
  )
);

DELETE FROM customer_order o
WHERE o.order_id IN (
  SELECT order_id FROM (
    SELECT x.order_id
    FROM customer_order x JOIN customer c ON c.customer_id = x.customer_id
    WHERE x.order_status = 'CANCELLED'
      AND c.account_status = 'CLOSED'
      AND x.ordered_at < SYSDATE - 90
      AND NOT EXISTS (SELECT 1 FROM loyalty_event e WHERE e.order_id = x.order_id)
    ORDER BY x.order_id FETCH FIRST 100 ROWS ONLY
  )
);
