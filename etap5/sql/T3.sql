WITH campaigns AS (
  SELECT c.campaign_id, c.campaign_type, c.channel, c.budget, c.target_segment,
         c.starts_at, c.ends_at,
         TRUNC(c.starts_at) start_day,
         TRUNC(c.ends_at) + CASE WHEN c.ends_at > TRUNC(c.ends_at) THEN 1 ELSE 0 END end_day,
         CASE WHEN EXTRACT(MONTH FROM c.starts_at) IN (3, 4, 5) THEN 'WIOSNA'
              WHEN EXTRACT(MONTH FROM c.starts_at) IN (6, 7, 8) THEN 'LATO'
              WHEN EXTRACT(MONTH FROM c.starts_at) IN (9, 10, 11) THEN 'JESIEN'
              ELSE 'ZIMA' END season
  FROM campaign c
  WHERE c.starts_at >= ADD_MONTHS(TRUNC(DATE '2026-10-01', 'MM'), -24)
    AND c.starts_at < TRUNC(DATE '2026-10-01', 'MM')
), periods AS (
  SELECT c.*, start_day - (end_day - start_day) pre_start_day
  FROM campaigns c
), participants AS (
  SELECT DISTINCT c.campaign_id, o.customer_id
  FROM periods c JOIN customer_order o ON o.campaign_id = c.campaign_id
  WHERE o.order_status = 'COMPLETED'
    AND o.ordered_at >= c.starts_at AND o.ordered_at < c.ends_at
), participant_sales AS (
  SELECT c.campaign_id, p.customer_id,
         CASE WHEN c.target_segment = u.customer_segment THEN 'TARGET' ELSE 'OTHER' END audience,
         SUM(CASE WHEN o.ordered_at < c.start_day THEN l.line_net_amount ELSE 0 END) pre_net,
         SUM(CASE WHEN o.ordered_at >= c.start_day THEN l.line_net_amount ELSE 0 END) during_net,
         SUM(CASE WHEN o.ordered_at < c.start_day THEN l.quantity ELSE 0 END) pre_units,
         SUM(CASE WHEN o.ordered_at >= c.start_day THEN l.quantity ELSE 0 END) during_units,
         SUM(CASE WHEN o.ordered_at >= c.start_day THEN l.discount_amount ELSE 0 END) during_discount,
         SUM(CASE WHEN o.ordered_at >= c.start_day THEN l.quantity * l.unit_price ELSE 0 END) during_gross
  FROM periods c
  JOIN participants p ON p.campaign_id = c.campaign_id
  JOIN customer u ON u.customer_id = p.customer_id
  JOIN customer_order o ON o.customer_id = p.customer_id
                       AND o.order_status = 'COMPLETED'
                       AND o.ordered_at >= c.pre_start_day
                       AND o.ordered_at < c.end_day
  JOIN order_line l ON l.order_id = o.order_id
  GROUP BY c.campaign_id, p.customer_id, c.target_segment, u.customer_segment
), group_audience AS (
  SELECT c.campaign_type, c.channel, c.season, s.audience, COUNT(*) customers,
         SUM(s.pre_net) pre_net, SUM(s.during_net) during_net,
         SUM(s.pre_units) pre_units, SUM(s.during_units) during_units,
         SUM(s.during_discount) during_discount, SUM(s.during_gross) during_gross
  FROM participant_sales s JOIN periods c ON c.campaign_id = s.campaign_id
  GROUP BY c.campaign_type, c.channel, c.season, s.audience
), campaign_groups AS (
  SELECT campaign_type, channel, season, COUNT(*) campaigns, SUM(budget) budget,
         ROUND(AVG(end_day - start_day), 1) avg_duration_days,
         LISTAGG(DISTINCT TO_CHAR(starts_at, 'YYYY-MM'), ', ')
           WITHIN GROUP (ORDER BY TO_CHAR(starts_at, 'YYYY-MM')) start_months
  FROM periods
  WHERE campaign_id IN (SELECT campaign_id FROM participants)
  GROUP BY campaign_type, channel, season
), ranked_groups AS (
  SELECT g.*,
         ROUND(100 * (t.during_net - t.pre_net) / NULLIF(t.pre_net, 0), 2) group_uplift_pct,
         RANK() OVER (PARTITION BY g.campaign_type
                      ORDER BY (t.during_net - t.pre_net) / NULLIF(t.pre_net, 0) DESC NULLS LAST) type_rank
  FROM campaign_groups g
  JOIN (SELECT campaign_type, channel, season, SUM(pre_net) pre_net, SUM(during_net) during_net
        FROM group_audience GROUP BY campaign_type, channel, season) t
    ON t.campaign_type = g.campaign_type AND t.channel = g.channel AND t.season = g.season
)
SELECT r.campaign_type, r.type_rank, r.channel, r.season, r.start_months, r.campaigns,
       r.avg_duration_days, r.group_uplift_pct,
       a.audience, a.customers,
       ROUND(a.pre_net / a.customers, 2) avg_pre_net,
       ROUND(a.during_net / a.customers, 2) avg_during_net,
       ROUND(a.pre_units / a.customers, 2) avg_pre_units,
       ROUND(a.during_units / a.customers, 2) avg_during_units,
       ROUND(100 * (a.during_net - a.pre_net) / NULLIF(a.pre_net, 0), 2) uplift_pct,
       ROUND(100 * a.during_discount / NULLIF(a.during_gross, 0), 2) discount_share_pct,
       ROUND(a.during_discount / NULLIF(r.budget, 0), 4) discount_budget_ratio
FROM ranked_groups r
JOIN group_audience a ON a.campaign_type = r.campaign_type
                     AND a.channel = r.channel AND a.season = r.season
ORDER BY r.campaign_type, r.type_rank, r.channel, r.season, a.audience;
