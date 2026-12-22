# Query Patterns

SQL for questions `query_metrics` cannot answer. Try that tool first: it already
handles revenue, orders, AOV, new customers, spend, and platform ROAS, by any
column of their table.

Replace `<project>` and the `<sm_*>` datasets with the resolved names. Where a
query says `<filter:some_metric>`, paste that metric's current filter: from the
`sql` that `query_metrics` returned, or from `filter_condition` in
`dim_semantic_metric_catalog`. The filter is left out on purpose, because
SourceMedium changes it. Package QA fills each one from the live catalog and runs
every query here.

Every range ends on the store's yesterday, as `last` does in `query_metrics`.
`<store_timezone>` is `store_timezone` in `get_data_context`. A bare `CURRENT_DATE()` is
the UTC date, which is already tomorrow on a US evening.

## CAC and MER without the MCP

With the MCP, use `query_metrics` (`SKILL.md`, section 3). With direct access, this
gives MER on the order-date basis. `marketing_efficiency_ratio_summary` dates refunds
differently, so the two will not match exactly:

```sql
WITH orders AS (
  SELECT
    SUM(IF(is_order_sm_valid, order_net_revenue, 0)) AS net_revenue,
    COUNTIF(<filter:new_customer_order_count>) AS new_customer_orders
  FROM `<project>.<sm_transformed_v2>.obt_orders`
  WHERE DATE(order_processed_at_local_datetime) BETWEEN DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 30 DAY)
    AND DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
),
spend AS (
  SELECT SUM(ad_spend) AS ad_spend
  FROM `<project>.<sm_transformed_v2>.rpt_ad_performance_daily`
  WHERE date BETWEEN DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 30 DAY)
    AND DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
)
SELECT
  net_revenue,
  ad_spend,
  new_customer_orders,
  SAFE_DIVIDE(net_revenue, ad_spend) AS mer,
  SAFE_DIVIDE(ad_spend, new_customer_orders) AS cac
FROM orders
CROSS JOIN spend
```

For a daily series, group each side by its date, then join on the date with a
`FULL OUTER JOIN`, so days with spend and no orders stay in.

## Drill from a metric: what new customers buy first

`query_metrics` counts new-customer orders but cannot split them by product. This
starts from the same orders, then joins the lines.

```sql
WITH first_orders AS (
  SELECT sm_order_key
  FROM `<project>.<sm_transformed_v2>.obt_orders`
  WHERE <filter:new_customer_order_count>
    AND DATE(order_processed_at_local_datetime) BETWEEN DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 30 DAY)
    AND DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
)
SELECT
  ol.product_title,
  COUNT(DISTINCT ol.sm_order_key) AS first_orders_with_product,
  (SELECT COUNT(*) FROM first_orders) AS all_first_orders,
  SUM(ol.order_line_net_revenue) AS net_revenue
FROM `<project>.<sm_transformed_v2>.obt_order_lines` AS ol
JOIN first_orders USING (sm_order_key)
WHERE DATE(ol.order_processed_at_local_datetime) BETWEEN DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 30 DAY)
    AND DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
  AND ol.order_line_id IS NOT NULL
GROUP BY ol.product_title
ORDER BY first_orders_with_product DESC
LIMIT 50
```

`all_first_orders` must equal `new_customer_order_count` for the same dates. An
order holding two products counts once under each, so the product rows add up to
more than that.

## Product margins

```sql
SELECT
  product_title,
  sku,
  SUM(order_line_quantity) AS units,
  SUM(order_line_net_revenue) AS net_revenue,
  SUM(order_line_gross_profit) AS gross_profit,
  SAFE_DIVIDE(SUM(order_line_gross_profit), SUM(order_line_net_revenue)) AS gross_margin,
  COUNTIF(order_line_product_cost IS NULL) AS lines_without_cost
FROM `<project>.<sm_transformed_v2>.obt_order_lines`
WHERE is_order_sm_valid = TRUE
  AND order_line_id IS NOT NULL
  AND DATE(order_processed_at_local_datetime) BETWEEN DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 30 DAY)
    AND DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
GROUP BY product_title, sku
ORDER BY net_revenue DESC
LIMIT 50
```

Lines without a cost make the margin look better than it is. Report how many
there are.

## Cohort LTV

Each query settles all four things in `ANALYSIS_SEMANTICS.md`.

```sql
-- Six-month LTV by acquisition month, all channels and stores
SELECT
  cohort_month,
  SUM(cohort_size) AS customers,
  SAFE_DIVIDE(SUM(cumulative_order_net_revenue), SUM(cohort_size)) AS ltv_net_6m
FROM `<project>.<sm_transformed_v2>.rpt_cohort_ltv_by_first_valid_purchase_attribute_no_product_filters`
WHERE sm_order_line_type = 'all_orders'
  AND acquisition_order_filter_dimension = 'no_filters'
  AND months_since_first_order = 6
  AND cohort_month BETWEEN DATE_SUB(DATE_TRUNC(CURRENT_DATE('<store_timezone>'), MONTH), INTERVAL 24 MONTH)
                       AND DATE_SUB(DATE_TRUNC(CURRENT_DATE('<store_timezone>'), MONTH), INTERVAL 7 MONTH)
GROUP BY cohort_month
ORDER BY cohort_month
```

```sql
-- LTV curve by first-order source, finished cohorts only
SELECT
  acquisition_order_filter_dimension_value AS source_medium,
  months_since_first_order,
  SUM(cohort_size) AS customers,
  SAFE_DIVIDE(SUM(cumulative_order_net_revenue), SUM(cohort_size)) AS ltv_net
FROM `<project>.<sm_transformed_v2>.rpt_cohort_ltv_by_first_valid_purchase_attribute_no_product_filters`
WHERE sm_order_line_type = 'all_orders'
  AND acquisition_order_filter_dimension = 'source/medium'
  AND months_since_first_order <= 6
  AND cohort_month BETWEEN DATE_SUB(DATE_TRUNC(CURRENT_DATE('<store_timezone>'), MONTH), INTERVAL 18 MONTH)
                       AND DATE_SUB(DATE_TRUNC(CURRENT_DATE('<store_timezone>'), MONTH), INTERVAL 7 MONTH)
GROUP BY source_medium, months_since_first_order
ORDER BY customers DESC, months_since_first_order
LIMIT 500
```

## Refund rate with full refunds

Adds back the fully refunded orders that `is_order_sm_valid` leaves out, on the
channels that count. It takes those to be the channels with a valid order in the same
90 days, so it misses a channel whose every order was refunded. Check the list when a
channel is new or small.

```sql
WITH recent AS (
  SELECT
    order_processed_at_local_datetime, is_order_sm_valid, sm_channel,
    order_payment_status, order_cancelled_at, order_gross_revenue, order_refunds
  FROM `<project>.<sm_transformed_v2>.obt_orders`
  WHERE DATE(order_processed_at_local_datetime) BETWEEN DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 90 DAY)
    AND DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
)
SELECT
  DATE_TRUNC(DATE(order_processed_at_local_datetime), WEEK(MONDAY)) AS week_start,
  SUM(order_gross_revenue) AS gross_revenue,
  ABS(SUM(order_refunds)) AS refunds,
  SAFE_DIVIDE(ABS(SUM(order_refunds)), SUM(order_gross_revenue)) AS refund_rate
FROM recent
WHERE is_order_sm_valid
  OR (
    order_payment_status = 'refunded'
    AND order_cancelled_at IS NULL
    AND sm_channel IN (SELECT sm_channel FROM recent WHERE is_order_sm_valid)
  )
GROUP BY week_start
ORDER BY week_start DESC
```

Recent weeks are still low, because their refunds have not arrived yet.

## Why net revenue differs from gross

```sql
SELECT
  SUM(order_gross_revenue) AS gross_revenue,
  SUM(order_discounts) AS discounts,
  SUM(order_refunds) AS refunds,
  SUM(order_net_revenue) AS net_revenue,
  SUM(order_net_revenue) - SUM(order_gross_revenue + order_discounts + order_refunds) AS unexplained,
  SUM(order_total_revenue) AS total_revenue
FROM `<project>.<sm_transformed_v2>.obt_orders`
WHERE is_order_sm_valid = TRUE
  AND DATE(order_processed_at_local_datetime) BETWEEN DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 30 DAY)
    AND DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
```

`unexplained` is zero, give or take rounding.

## Why an order landed in a channel

```sql
SELECT
  sm_channel,
  sm_default_channel,
  sm_sub_channel,
  sm_order_sales_channel,
  source_system_sales_channel,
  source_system,
  COUNTIF(is_order_sm_valid) AS valid_orders,
  COUNT(*) AS orders
FROM `<project>.<sm_transformed_v2>.obt_orders`
WHERE DATE(order_processed_at_local_datetime) BETWEEN DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 30 DAY)
    AND DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
GROUP BY ALL
ORDER BY orders DESC
LIMIT 100
```

Then read a few orders from the surprising row, with `sm_utm_source_medium`,
`order_discount_codes_csv`, and tags.

## Finding things without the MCP

`scripts/sm_bq_discover.py` runs these. Use them as they are when the script
cannot run.

```sql
-- Tables with data, and how recent it is
SELECT
  table_name,
  ANY_VALUE(table_description) AS description,
  MAX(table_last_data_date) AS last_data_date
FROM `<project>.<sm_metadata>.dim_data_dictionary`
WHERE ENDS_WITH(dataset_name, 'sm_transformed_v2')
GROUP BY table_name
HAVING LOGICAL_OR(table_has_data)
ORDER BY table_name

-- What a metric means, filter included
SELECT metric_name, preferred_metric_name, underlying_model, calculation,
  filter_condition, metric_time_expression, dependent_metrics
FROM `<project>.<sm_metadata>.dim_semantic_metric_catalog`
WHERE metric_name IN ('cac', 'mer', 'new_customers', 'order_net_revenue')
```
