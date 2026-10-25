-- Naliczenie brakujących bonusów; benchmark wycofuje INSERT przez ROLLBACK.
INSERT INTO loyalty_event
  (event_id, customer_id, order_id, event_at, event_type, points_delta,
   source, description, expires_at)
SELECT (SELECT NVL(MAX(event_id),0) FROM loyalty_event)
         + ROW_NUMBER() OVER (ORDER BY o.order_id),
       o.customer_id, o.order_id, CAST(SYSTIMESTAMP AS TIMESTAMP),
       'EARN', SUM(l.points_earned) *
         CASE WHEN c.target_segment = u.customer_segment THEN 2 ELSE 1 END,
       'CAMPAIGN', 'Bonus za zakonczona kampanie',
       CAST(ADD_MONTHS(SYSDATE, 12) AS TIMESTAMP)
FROM customer_order o
JOIN customer u ON u.customer_id = o.customer_id
JOIN campaign c ON c.campaign_id = o.campaign_id
JOIN order_line l ON l.order_id = o.order_id
WHERE c.campaign_type = 'BONUS_POINTS'
  AND u.account_status = 'ACTIVE'
  AND o.order_status = 'COMPLETED'
  AND o.ordered_at >= c.starts_at AND o.ordered_at < c.ends_at
  AND c.ends_at >= ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -24)
  AND c.ends_at < TRUNC(SYSDATE, 'MM')
  AND NOT EXISTS (
    SELECT 1 FROM loyalty_event e
    WHERE e.order_id = o.order_id AND e.event_type = 'EARN' AND e.source = 'CAMPAIGN'
  )
GROUP BY o.order_id, o.customer_id, c.target_segment, u.customer_segment
HAVING SUM(l.points_earned) > 0;
