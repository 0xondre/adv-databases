-- Dni rekordowej sprzedaży w aktywnych sklepach.
WITH calendar_days AS (
  SELECT ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -24) + LEVEL - 1 sales_day
  FROM dual
  CONNECT BY LEVEL <= TRUNC(SYSDATE, 'MM') - ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -24)
), sales AS (
  SELECT o.store_id, TRUNC(o.ordered_at) sales_day, SUM(o.net_amount) net_sales
  FROM customer_order o
  WHERE o.order_channel = 'STORE' AND o.order_status = 'COMPLETED'
    AND o.ordered_at >= ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -24)
    AND o.ordered_at < TRUNC(SYSDATE, 'MM')
  GROUP BY o.store_id, TRUNC(o.ordered_at)
), shop_days AS (
  SELECT s.store_id, s.region_code, s.floor_area_m2, d.sales_day,
         NVL(x.net_sales, 0) net_sales
  FROM store s CROSS JOIN calendar_days d
  LEFT JOIN sales x ON x.store_id = s.store_id AND x.sales_day = d.sales_day
  WHERE s.is_active = 'Y'
), measures AS (
  SELECT sd.*,
         AVG(net_sales) OVER (PARTITION BY store_id ORDER BY sales_day
                             ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) avg_7d,
         AVG(net_sales) OVER (PARTITION BY store_id ORDER BY sales_day
                             ROWS BETWEEN 29 PRECEDING AND CURRENT ROW) avg_30d,
         PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY net_sales)
           OVER (PARTITION BY region_code, sales_day) region_p90
  FROM shop_days sd
), record_days AS (
  SELECT m.*, CASE WHEN net_sales > region_p90 AND net_sales > 0 THEN 1 ELSE 0 END is_record
  FROM measures m
), islands AS (
  SELECT store_id, sales_day - ROW_NUMBER() OVER (PARTITION BY store_id ORDER BY sales_day) grp
  FROM record_days WHERE is_record = 1
), longest_streak AS (
  SELECT store_id, MAX(streak_len) max_streak
  FROM (SELECT store_id, grp, COUNT(*) streak_len FROM islands GROUP BY store_id, grp)
  GROUP BY store_id
), category_sales AS (
  SELECT r.store_id, p.category, SUM(l.line_net_amount) category_net
  FROM record_days r
  JOIN customer_order o ON o.store_id = r.store_id
                       AND TRUNC(o.ordered_at) = r.sales_day
                       AND o.order_status = 'COMPLETED'
  JOIN order_line l ON l.order_id = o.order_id
  JOIN product p ON p.product_id = l.product_id
  WHERE r.is_record = 1
  GROUP BY r.store_id, p.category
), top_category AS (
  SELECT store_id, category,
         ROW_NUMBER() OVER (PARTITION BY store_id ORDER BY category_net DESC, category) rn
  FROM category_sales
), summary AS (
  SELECT r.store_id, r.region_code, COUNT(*) observed_days,
         SUM(r.is_record) record_days,
         MAX(r.avg_7d) peak_avg_7d, MAX(r.avg_30d) peak_avg_30d,
         ROUND(SUM(r.net_sales) / NULLIF(MAX(r.floor_area_m2), 0), 2) turnover_per_m2,
         NVL(MAX(ls.max_streak), 0) longest_record_streak,
         MAX(CASE WHEN tc.rn = 1 THEN tc.category END) top_category
  FROM record_days r
  LEFT JOIN longest_streak ls ON ls.store_id = r.store_id
  LEFT JOIN top_category tc ON tc.store_id = r.store_id AND tc.rn = 1
  GROUP BY r.store_id, r.region_code
), ranked AS (
  SELECT s.*, ROW_NUMBER() OVER (PARTITION BY region_code
                                  ORDER BY record_days DESC, turnover_per_m2 DESC, store_id) region_rank
  FROM summary s
)
SELECT * FROM ranked WHERE region_rank <= 3
ORDER BY region_code, region_rank;
