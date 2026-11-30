WITH calendar_days AS (
  SELECT ADD_MONTHS(TRUNC(DATE '2026-10-01', 'MM'), -24) - 364 + LEVEL - 1 sales_day
  FROM dual
  CONNECT BY LEVEL <= TRUNC(DATE '2026-10-01', 'MM') - ADD_MONTHS(TRUNC(DATE '2026-10-01', 'MM'), -24) + 364
), sales AS (
  SELECT o.store_id, TRUNC(o.ordered_at) sales_day, SUM(o.net_amount) net_sales
  FROM customer_order o
  WHERE o.order_channel = 'STORE' AND o.order_status = 'COMPLETED'
    AND o.ordered_at >= ADD_MONTHS(TRUNC(DATE '2026-10-01', 'MM'), -24) - 364
    AND o.ordered_at < TRUNC(DATE '2026-10-01', 'MM')
  GROUP BY o.store_id, TRUNC(o.ordered_at)
), shop_days AS (
  SELECT s.store_id, s.region_code, s.store_format, s.opened_on, d.sales_day,
         NVL(x.net_sales, 0) net_sales
  FROM store s CROSS JOIN calendar_days d
  LEFT JOIN sales x ON x.store_id = s.store_id AND x.sales_day = d.sales_day
  WHERE s.is_active = 'Y'
), measures AS (
  SELECT sd.*,
         LAG(net_sales, 364) OVER (PARTITION BY store_id ORDER BY sales_day) last_year_sales,
         PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY net_sales)
           OVER (PARTITION BY region_code, sales_day) region_p90
  FROM shop_days sd
), record_days AS (
  SELECT m.*,
         CASE WHEN net_sales > region_p90 AND net_sales > last_year_sales AND net_sales > 0
              THEN 1 ELSE 0 END is_record
  FROM measures m
  WHERE sales_day >= ADD_MONTHS(TRUNC(DATE '2026-10-01', 'MM'), -24)
    AND sales_day >= opened_on
), weekday_records AS (
  SELECT region_code, store_format, sales_day - TRUNC(sales_day, 'IW') weekday_no,
         ROW_NUMBER() OVER (PARTITION BY region_code, store_format
                            ORDER BY SUM(is_record) DESC, sales_day - TRUNC(sales_day, 'IW')) rn
  FROM record_days
  GROUP BY region_code, store_format, sales_day - TRUNC(sales_day, 'IW')
), month_records AS (
  SELECT region_code, store_format, TRUNC(sales_day, 'MM') month_start, SUM(is_record) records,
         ROW_NUMBER() OVER (PARTITION BY region_code, store_format
                            ORDER BY SUM(is_record) DESC, TRUNC(sales_day, 'MM')) rn
  FROM record_days
  GROUP BY region_code, store_format, TRUNC(sales_day, 'MM')
), summary AS (
  SELECT region_code, store_format,
         COUNT(DISTINCT store_id) stores, COUNT(*) store_days, SUM(is_record) record_days,
         ROUND(100 * SUM(is_record) / COUNT(*), 2) record_rate_pct,
         ROUND(100 * SUM(CASE WHEN EXTRACT(MONTH FROM sales_day) IN (11, 12) THEN is_record ELSE 0 END)
               / NULLIF(SUM(is_record), 0), 2) nov_dec_record_share_pct,
         ROUND(AVG(MONTHS_BETWEEN(sales_day, opened_on)) / 12, 1) avg_store_age_years
  FROM record_days
  GROUP BY region_code, store_format
), ranked AS (
  SELECT s.*,
         ROUND(AVG(record_rate_pct) OVER (PARTITION BY store_format), 2) format_avg_rate_pct,
         RANK() OVER (PARTITION BY store_format ORDER BY record_rate_pct DESC) format_rank
  FROM summary s
)
SELECT r.store_format, r.format_rank, r.region_code, r.stores, r.store_days, r.record_days,
       r.record_rate_pct, r.format_avg_rate_pct, r.nov_dec_record_share_pct, r.avg_store_age_years,
       TO_CHAR(TRUNC(DATE '2026-10-01', 'IW') + w.weekday_no, 'FMDay', 'NLS_DATE_LANGUAGE=POLISH') top_weekday,
       TO_CHAR(m.month_start, 'YYYY-MM') top_month, m.records top_month_records
FROM ranked r
JOIN weekday_records w ON w.region_code = r.region_code AND w.store_format = r.store_format AND w.rn = 1
JOIN month_records m ON m.region_code = r.region_code AND m.store_format = r.store_format AND m.rn = 1
WHERE r.record_rate_pct > r.format_avg_rate_pct
ORDER BY r.store_format, r.format_rank, r.region_code;
