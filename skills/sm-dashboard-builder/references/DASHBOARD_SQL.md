# Dashboard SQL

For charts no metric covers, and for BI tools that run their own SQL. For the
`query_metrics` call behind a chart, read `MCP_QUERIES.md`.

## Names and Route

- Take the project, datasets, and stores from `get_data_context`. Examples here
  write `` `<project>.<sm_transformed_v2>.obt_orders` ``. A manifest ready to
  share has no `<...>` left, and strict validation enforces that.
- `query_metrics` returns the compiled SQL with its rows. That SQL is the tile's
  receipt.
- A teammate limited to selected brands gets `QUERY_SCOPE_DENIED` from custom
  SQL. Build their tiles from catalog metrics.
- An inline result stops at 5,000 rows or about 150 KB. A chart that needs more is
  at the wrong grain.

## What to Write Down

For every chart, keep the question it answers, the metric or your own definition, and the
query. That is enough for a live page or a BI tool.

An HTML snapshot, or work handed to someone else, also needs each tile's grain, dates,
filters, row count, bytes, and the date the data was checked. Every MCP result has the
row count, and the bytes are in its `receipt`.
`assets/dashboard_manifest_template.json` and `assets/metric_contract_template.json` have
the exact fields.

## SourceMedium Table Selection

- Start with `obt_*` tables for business-ready analysis.
- Use `rpt_*` tables for pre-aggregated grains: daily executive summary (one row
  per store, channel, sub-channel, and date), daily ad performance (ad-level and
  not unique: always aggregate), cohort LTV, messaging, funnel.
- `dim_*`/`fct_*` tables are mostly dedicated-warehouse only; on the shared
  warehouse, use the `obt_*` table covering the same ground.
- Use `<sm_experimental>` only for MTA and purchase-journey analysis.
- Use customer-owned tables only after documenting grain, join keys, PII, owner,
  date coverage, and cardinality.

## Metric Defaults

Resolve every named metric in the catalog, and let `query_metrics` apply its
filter. For tile SQL that a BI tool runs on its own, start from the `sql` it
returned. Do not retype a definition from memory or from this file: SourceMedium
changes filters, for example when a new marketplace starts to count, and a typed
copy stays behind.

Three that surprise people:

- **Platform ROAS** uses revenue the ad platform claims. **Blended ROAS** and
  **MER** use order revenue.
- **Refund rate** in the catalog is negative, because refunds are stored
  negative. Show it as a positive number. On Shopify it leaves out fully refunded
  orders.
- **`cpa` and `customer_acquisition_cost`** divide by different counts. Name the
  one you show.

## BI-Safe Query Rules

- Use BigQuery Standard SQL and fully qualify every table.
- `WHERE is_order_sm_valid = TRUE` for order and order-line tiles.
- Prefer `*_local_datetime` date fields for reporting.
- Ratios: aggregate first, then divide, with `SAFE_DIVIDE`. Never average a
  per-row ratio, and never sum a ratio across chart rows: recompute it at the
  displayed grain.
- Bound dashboard queries by date; `LIMIT` exploratory outputs.
- Avoid `SELECT *`; choose fields intentionally.
- Pre-aggregate customer-owned tables before joining unless cardinality proves
  the join key is 1:1.
- Keep tile queries stable and readable; avoid clever SQL that hides metric
  definitions.

## Validation Queries

Freshness:

```sql
SELECT
  table_name,
  MAX(table_last_data_date) AS table_last_data_date,
  LOGICAL_OR(table_has_data) AS table_has_data,
  LOGICAL_OR(table_has_fresh_data_14d) AS table_has_fresh_data_14d
FROM `<project>.<sm_metadata>.dim_data_dictionary`
WHERE ENDS_WITH(dataset_name, 'sm_transformed_v2')
  AND table_name IN ('obt_orders', 'rpt_ad_performance_daily', 'rpt_executive_summary_daily')
GROUP BY table_name
ORDER BY table_name
```

Store scope:

```sql
SELECT sm_store_id, COUNT(*) AS orders
FROM `<project>.<sm_transformed_v2>.obt_orders`
WHERE is_order_sm_valid = TRUE
  AND DATE(order_processed_at_local_datetime) BETWEEN DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 90 DAY)
    AND DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
GROUP BY sm_store_id
ORDER BY orders DESC
```

Categorical values:

```sql
SELECT sm_channel, COUNT(*) AS orders
FROM `<project>.<sm_transformed_v2>.obt_orders`
WHERE is_order_sm_valid = TRUE
  AND DATE(order_processed_at_local_datetime) BETWEEN DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 90 DAY)
    AND DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
GROUP BY sm_channel
ORDER BY orders DESC
```

Revenue sanity (net = gross + discounts + refunds, all stored with their sign):

```sql
SELECT
  SUM(order_gross_revenue) AS gross_revenue,
  SUM(order_discounts) AS discounts,
  SUM(order_refunds) AS refunds,
  SUM(order_net_revenue) AS net_revenue,
  SUM(order_total_revenue) AS total_revenue
FROM `<project>.<sm_transformed_v2>.obt_orders`
WHERE is_order_sm_valid = TRUE
  AND DATE(order_processed_at_local_datetime) BETWEEN DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 30 DAY)
    AND DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
```

## Common Dashboard Tiles

Executive overview:

- Scorecards: net revenue, orders, AOV, new customers, ad spend, MER/CAC
- Trend: net revenue and orders over time
- Breakdown: revenue by `sm_channel` / `sm_sub_channel`
- Diagnostics: freshness, attribution coverage, valid order counts
- `rpt_executive_summary_daily` is a convenient daily rollup, but its revenue
  need not reconcile exactly to `obt_orders`. It counts refunds on the day they
  were processed, as Shopify's sales reports do; `obt_orders` counts them on
  the order's date, so its recent periods keep changing as refunds arrive. When
  a scorecard must match the catalog's `order_net_revenue`, compute it from
  `obt_orders`. The catalog's `*_summary` metrics, such as
  `order_net_revenue_summary`, follow `rpt_executive_summary_daily`. Say which
  date basis each tile uses.

Marketing:

- Scorecards: ad spend, platform ROAS, MER, CAC, new customer revenue
- Trend: spend and platform-reported revenue by platform
- Breakdown: campaign type, channel, platform
- Caveat: some spend has NULL clicks and impressions, such as TikTok LIVE GMV Max
  and Shopify Shop Campaigns. In CPC and CPM tiles, divide only the spend on rows where
  `ad_impressions` or `ad_clicks` is not NULL, as the catalog's own metrics do.
  Do not drop all of GMV Max: Product GMV Max reports both

Products:

- Scorecards: product revenue, units sold, gross profit
- Ranking: top products/SKUs by net revenue or units
- Diagnostics: missing SKU rate and product cost coverage

Fulfillment and support:

- `rpt_shopify_order_fulfillment`: one row per valid, uncancelled Shopify
  order with its fulfillment status and first shipment times. Rows exist only
  for stores whose orders come entirely through SourceMedium's own Shopify
  connection, so an empty result means the store is not covered.
- `rpt_fulfillment_backlog_daily` and `rpt_support_backlog_daily`: the open
  queue counted once a day (UTC) per store, and per help desk for support.
  A missing day means no count was taken, and history starts on the first day
  counted. Leave a daily total blank when any store in the range has no count
  that day, as SourceMedium's Metabase foundation does.

Retention/LTV (cohort table
`rpt_cohort_ltv_by_first_valid_purchase_attribute_no_product_filters`):

- Pin one `sm_order_line_type` and one `acquisition_order_filter_dimension`
  (`no_filters` for the whole cohort); each published sales channel has its own
  rows (`SELECT DISTINCT sm_channel` lists them), so filter `sm_channel` or sum
  across it.
- LTV is `SAFE_DIVIDE(SUM(cumulative_order_net_revenue), SUM(cohort_size))` at the
  displayed grain, never an average of per-row ratios.
- Show only mature offsets: for N months, `cohort_month` at least N + 1 months
  before the current month.
- Show cohort size next to every LTV, and flag cohorts under a stated minimum
  (10 customers is SourceMedium's own floor) instead of ranking them.
