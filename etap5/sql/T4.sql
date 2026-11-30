INSERT INTO loyalty_event
  (event_id, customer_id, order_id, event_at, event_type, points_delta,
   source, description, expires_at)
WITH candidates AS (
  SELECT o.order_id, o.customer_id, o.ordered_at, c.campaign_id, c.budget,
         SUM(l.points_earned) *
           CASE WHEN c.target_segment = u.customer_segment THEN 2 ELSE 1 END bonus_points
  FROM customer_order o
  JOIN customer u ON u.customer_id = o.customer_id
  JOIN campaign c ON c.campaign_id = o.campaign_id
  JOIN order_line l ON l.order_id = o.order_id
  WHERE c.campaign_type = 'BONUS_POINTS'
    AND u.account_status = 'ACTIVE'
    AND o.order_status = 'COMPLETED'
    AND o.ordered_at >= c.starts_at AND o.ordered_at < c.ends_at
    AND c.ends_at >= ADD_MONTHS(TRUNC(DATE '2026-10-01', 'MM'), -24)
    AND c.ends_at < TRUNC(DATE '2026-10-01', 'MM')
    AND NOT EXISTS (
      SELECT 1 FROM loyalty_event e
      WHERE e.order_id = o.order_id AND e.event_type = 'EARN' AND e.source = 'CAMPAIGN'
    )
  GROUP BY o.order_id, o.customer_id, o.ordered_at, c.campaign_id, c.budget,
           c.target_segment, u.customer_segment
  HAVING SUM(l.points_earned) > 0
), already_granted AS (
  SELECT o.campaign_id, SUM(e.points_delta) points
  FROM loyalty_event e JOIN customer_order o ON o.order_id = e.order_id
  WHERE e.event_type = 'EARN' AND e.source = 'CAMPAIGN'
  GROUP BY o.campaign_id
), budgeted AS (
  SELECT x.*, NVL(g.points, 0)
           + SUM(x.bonus_points) OVER (PARTITION BY x.campaign_id ORDER BY x.ordered_at, x.order_id
                                       ROWS UNBOUNDED PRECEDING) cumulative_points
  FROM candidates x
  LEFT JOIN already_granted g ON g.campaign_id = x.campaign_id
)
SELECT (SELECT NVL(MAX(event_id),0) FROM loyalty_event)
         + ROW_NUMBER() OVER (ORDER BY order_id),
       customer_id, order_id, CAST(TIMESTAMP '2026-10-01 00:00:00' AS TIMESTAMP),
       'EARN', bonus_points,
       'CAMPAIGN', 'Bonus za zakonczona kampanie',
       CAST(ADD_MONTHS(DATE '2026-10-01', 12) AS TIMESTAMP)
FROM budgeted
WHERE budget IS NULL OR cumulative_points * 0.10 <= budget;
