-- Run in SQLcl/SQL*Plus as LOYALTY; report all counts and expected violations = 0.
SELECT 'CUSTOMER' table_name, COUNT(*) rows_count FROM customer
UNION ALL SELECT 'STORE', COUNT(*) FROM store
UNION ALL SELECT 'PRODUCT', COUNT(*) FROM product
UNION ALL SELECT 'CAMPAIGN', COUNT(*) FROM campaign
UNION ALL SELECT 'CUSTOMER_ORDER', COUNT(*) FROM customer_order
UNION ALL SELECT 'ORDER_LINE', COUNT(*) FROM order_line
UNION ALL SELECT 'LOYALTY_EVENT', COUNT(*) FROM loyalty_event;

SELECT COUNT(*) customers_count, COUNT(email) customers_with_email,
       COUNT(DISTINCT email) distinct_emails
FROM customer;

SELECT MIN(ordered_at) first_order_at, MAX(ordered_at) last_order_at
FROM customer_order;

SELECT MAX(event_at) last_event_at FROM loyalty_event;

SELECT GREATEST((SELECT MAX(updated_at) FROM customer),
                (SELECT MAX(updated_at) FROM store),
                (SELECT MAX(updated_at) FROM product),
                (SELECT MAX(updated_at) FROM campaign),
                (SELECT MAX(updated_at) FROM customer_order),
                (SELECT MAX(updated_at) FROM order_line)) last_updated_at
FROM dual;

SELECT segment_type, segment_name, ROUND(bytes/1024/1024,2) mb
FROM user_segments
WHERE segment_name IN ('CUSTOMER','STORE','PRODUCT','CAMPAIGN','CUSTOMER_ORDER','ORDER_LINE','LOYALTY_EVENT')
   OR segment_type LIKE 'INDEX%'
ORDER BY segment_type,segment_name;

SELECT order_channel, order_status, COUNT(*) orders_count,
       ROUND(AVG(net_amount),2) avg_net_pln
FROM customer_order GROUP BY order_channel, order_status
ORDER BY order_channel, order_status;

SELECT TO_CHAR(ordered_at,'YYYY-MM') month, COUNT(*) orders_count,
       ROUND(SUM(CASE WHEN order_status='COMPLETED' THEN net_amount ELSE 0 END),2) completed_net_pln
FROM customer_order GROUP BY TO_CHAR(ordered_at,'YYYY-MM') ORDER BY month;

SELECT COUNT(*) orders_count, ROUND(AVG(line_count),2) avg_lines,
       SUM(CASE WHEN line_count>=3 THEN 1 ELSE 0 END) orders_3plus
FROM (SELECT order_id, COUNT(*) line_count FROM order_line GROUP BY order_id);

SELECT p.collection_name, p.category, SUM(l.quantity) units
FROM customer_order o JOIN order_line l ON l.order_id=o.order_id
JOIN product p ON p.product_id=l.product_id
WHERE o.order_status='COMPLETED'
GROUP BY p.collection_name,p.category
ORDER BY units DESC FETCH FIRST 20 ROWS ONLY;

SELECT event_type, source, COUNT(*) events_count,
       MIN(points_delta) min_delta, MAX(points_delta) max_delta
FROM loyalty_event GROUP BY event_type, source ORDER BY event_type, source;

SELECT (SELECT COUNT(*) FROM customer_order) orders_count,
       (SELECT COUNT(*) FROM loyalty_event) events_count,
       ROUND((SELECT COUNT(*) FROM loyalty_event) /
             NULLIF((SELECT COUNT(*) FROM customer_order), 0), 3) events_per_order
FROM dual;

SELECT COUNT(*) bad_order_earnings FROM (
  SELECT l.order_id, SUM(l.points_earned) expected_points,
         NVL(MAX(e.actual_points),0) actual_points, NVL(MAX(e.event_count),0) event_count
  FROM order_line l LEFT JOIN (
    SELECT order_id, SUM(points_delta) actual_points, COUNT(*) event_count
    FROM loyalty_event WHERE event_type='EARN' AND source='ORDER'
    GROUP BY order_id
  ) e ON e.order_id=l.order_id
  GROUP BY l.order_id
  HAVING SUM(l.points_earned)<>NVL(MAX(e.actual_points),0)
      OR NVL(MAX(e.event_count),0)>1
);

SELECT campaign_type, COUNT(*) campaigns,
       MIN(starts_at) earliest_start, MAX(ends_at) latest_end
FROM campaign GROUP BY campaign_type;

SELECT COUNT(*) eligible_bonus_orders
FROM customer_order o JOIN campaign c ON c.campaign_id=o.campaign_id
JOIN customer u ON u.customer_id=o.customer_id
WHERE c.campaign_type='BONUS_POINTS'
  AND o.order_status='COMPLETED' AND u.account_status='ACTIVE'
  AND o.ordered_at>=c.starts_at AND o.ordered_at<c.ends_at
  AND c.ends_at>=ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -24)
  AND c.ends_at<TRUNC(SYSDATE, 'MM')
  AND NOT EXISTS (SELECT 1 FROM loyalty_event e WHERE e.order_id=o.order_id
                  AND e.event_type='EARN' AND e.source='CAMPAIGN');

SELECT COUNT(*) eligible_delete_orders
FROM customer_order o JOIN customer c ON c.customer_id=o.customer_id
WHERE o.order_status='CANCELLED' AND c.account_status='CLOSED'
  AND o.ordered_at<SYSDATE - 90
  AND NOT EXISTS (SELECT 1 FROM loyalty_event e WHERE e.order_id=o.order_id);

SELECT COUNT(*) high_balance_customers FROM
  (SELECT customer_id FROM loyalty_event GROUP BY customer_id HAVING SUM(points_delta)>3000);

SELECT COUNT(*) eligible_t1_orders FROM customer_order o
WHERE o.order_status='COMPLETED'
  AND o.ordered_at>=ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -12)
  AND o.ordered_at<TRUNC(SYSDATE, 'MM')
  AND (SELECT COUNT(*) FROM order_line l WHERE l.order_id=o.order_id)>=3;

SELECT COUNT(DISTINCT o.store_id) stores_with_t2_sales,
       COUNT(DISTINCT o.store_id || ':' || TO_CHAR(o.ordered_at,'YYYY-MM-DD')) store_days
FROM customer_order o JOIN store s ON s.store_id=o.store_id
WHERE s.is_active='Y' AND o.order_channel='STORE' AND o.order_status='COMPLETED'
  AND o.ordered_at>=ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -24)
  AND o.ordered_at<TRUNC(SYSDATE, 'MM');

SELECT COUNT(DISTINCT c.campaign_id) campaigns_with_t3_participants,
       COUNT(DISTINCT o.customer_id) participating_customers
FROM campaign c JOIN customer_order o ON o.campaign_id=c.campaign_id
WHERE c.starts_at>=ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -24)
  AND c.starts_at<TRUNC(SYSDATE, 'MM')
  AND o.order_status='COMPLETED';

SELECT
  (SELECT COUNT(*) FROM customer_order WHERE net_amount<>gross_amount-discount_amount) bad_order_amounts,
  (SELECT COUNT(*) FROM order_line WHERE line_net_amount<>quantity*unit_price-discount_amount) bad_line_amounts,
  (SELECT COUNT(*) FROM customer_order o JOIN customer c ON c.customer_id=o.customer_id
     WHERE o.ordered_at<c.registered_at) orders_before_registration,
  (SELECT COUNT(*) FROM customer_order o JOIN campaign c ON c.campaign_id=o.campaign_id
     WHERE o.ordered_at<c.starts_at OR o.ordered_at>=c.ends_at) orders_outside_campaign,
  (SELECT COUNT(*) FROM loyalty_event e JOIN customer_order o ON o.order_id=e.order_id
     WHERE e.customer_id<>o.customer_id) wrong_event_owner
FROM dual;

SELECT COUNT(*) bad_reconciliations FROM customer_order o JOIN
  (SELECT order_id, SUM(quantity*unit_price) gross,
          SUM(discount_amount) discount, SUM(line_net_amount) net
   FROM order_line GROUP BY order_id) l ON l.order_id=o.order_id
WHERE o.gross_amount<>l.gross OR o.discount_amount<>l.discount OR o.net_amount<>l.net;
