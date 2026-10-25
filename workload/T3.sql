-- Efekt kampanii względem równie długiego okresu przed nią.
WITH selected_campaigns AS (
  SELECT * FROM campaign
  WHERE starts_at >= ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -24)
    AND starts_at < TRUNC(SYSDATE, 'MM')
), participants AS (
  SELECT DISTINCT c.campaign_id, o.customer_id
  FROM selected_campaigns c JOIN customer_order o ON o.campaign_id = c.campaign_id
  WHERE o.order_status = 'COMPLETED'
    AND o.ordered_at >= c.starts_at AND o.ordered_at < c.ends_at
), campaign_size AS (
  SELECT campaign_id, COUNT(*) participant_count
  FROM participants GROUP BY campaign_id
), campaign_median AS (
  SELECT c.campaign_id, c.campaign_type, s.participant_count,
         MEDIAN(s.participant_count) OVER (PARTITION BY c.campaign_type) type_median
  FROM selected_campaigns c JOIN campaign_size s ON s.campaign_id = c.campaign_id
), customer_period AS (
  SELECT c.campaign_id, c.campaign_type, c.budget, p.customer_id,
         CASE WHEN c.target_segment IS NOT NULL AND c.target_segment = u.customer_segment
              THEN 'TARGET' ELSE 'OTHER' END audience,
         SUM(CASE WHEN o.ordered_at < c.starts_at THEN NVL(l.line_net_amount,0) ELSE 0 END) pre_net,
         SUM(CASE WHEN o.ordered_at >= c.starts_at THEN NVL(l.line_net_amount,0) ELSE 0 END) during_net,
         SUM(CASE WHEN o.ordered_at < c.starts_at THEN NVL(l.quantity,0) ELSE 0 END) pre_units,
         SUM(CASE WHEN o.ordered_at >= c.starts_at THEN NVL(l.quantity,0) ELSE 0 END) during_units,
         SUM(CASE WHEN o.ordered_at >= c.starts_at THEN NVL(l.discount_amount,0) ELSE 0 END) during_discount,
         SUM(CASE WHEN o.ordered_at >= c.starts_at THEN NVL(l.quantity*l.unit_price,0) ELSE 0 END) during_gross
  FROM selected_campaigns c JOIN participants p ON p.campaign_id = c.campaign_id
  JOIN customer u ON u.customer_id = p.customer_id
  LEFT JOIN customer_order o ON o.customer_id = p.customer_id
                            AND o.order_status = 'COMPLETED'
                            AND o.ordered_at >= c.starts_at - (c.ends_at - c.starts_at)
                            AND o.ordered_at < c.ends_at
  LEFT JOIN order_line l ON l.order_id = o.order_id
  GROUP BY c.campaign_id, c.campaign_type, c.budget, p.customer_id,
           CASE WHEN c.target_segment IS NOT NULL AND c.target_segment = u.customer_segment
                THEN 'TARGET' ELSE 'OTHER' END
), audience_summary AS (
  SELECT cp.campaign_id, cp.campaign_type, cp.audience, COUNT(*) customers,
         ROUND(AVG(cp.pre_net),2) avg_pre_net,
         ROUND(AVG(cp.during_net),2) avg_during_net,
         ROUND(AVG(cp.pre_units),2) avg_pre_units,
         ROUND(AVG(cp.during_units),2) avg_during_units,
         ROUND(100*(AVG(cp.during_net)-AVG(cp.pre_net))/NULLIF(AVG(cp.pre_net),0),2) uplift_pct,
         ROUND(100*SUM(cp.during_discount)/NULLIF(SUM(cp.during_gross),0),2) discount_share_pct,
         ROUND(SUM(cp.during_discount)/NULLIF(MAX(cp.budget),0),4) discount_budget_ratio
  FROM customer_period cp GROUP BY cp.campaign_id, cp.campaign_type, cp.audience
), campaign_overall AS (
  SELECT campaign_id, AVG(pre_net) avg_pre_net, AVG(during_net) avg_during_net
  FROM customer_period GROUP BY campaign_id
), ranked_campaigns AS (
  SELECT m.campaign_id, m.campaign_type, m.participant_count, m.type_median,
         ROW_NUMBER() OVER (PARTITION BY m.campaign_type
                            ORDER BY (x.avg_during_net-x.avg_pre_net)/NULLIF(x.avg_pre_net,0)
                                     DESC NULLS LAST, m.campaign_id) type_rank
  FROM campaign_median m JOIN campaign_overall x ON x.campaign_id = m.campaign_id
  WHERE m.participant_count >= m.type_median
)
SELECT r.campaign_type, r.campaign_id, r.participant_count, r.type_median, r.type_rank,
       a.audience, a.customers, a.avg_pre_net, a.avg_during_net,
       a.avg_pre_units, a.avg_during_units, a.uplift_pct,
       a.discount_share_pct, a.discount_budget_ratio
FROM ranked_campaigns r JOIN audience_summary a ON a.campaign_id = r.campaign_id
WHERE r.type_rank <= 10
ORDER BY r.campaign_type, r.type_rank, a.audience;
