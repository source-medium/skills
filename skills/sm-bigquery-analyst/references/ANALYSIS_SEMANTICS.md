# What the Numbers Mean

The parts of SourceMedium's data that give a wrong answer when you assume. The
catalog owns the definitions: `query_metrics` applies them, and
`search_data_catalog` or `search_docs` states them. This file explains how to
read them and which tables behave in ways a column name does not show.

## Contents

- [Which table](#which-table)
- [Reading the metric catalog](#reading-the-metric-catalog)
- [Revenue and valid orders](#revenue-and-valid-orders)
- [Refunds](#refunds)
- [Currency](#currency)
- [New customers and guests](#new-customers-and-guests)
- [Stores and channels](#stores-and-channels)
- [Advertising](#advertising)
- [Cohort LTV](#cohort-ltv)
- [Subscriptions](#subscriptions)
- [Inventory, fulfillment, support, and reviews](#inventory-fulfillment-support-and-reviews)

## Which table

| Question | Start with |
|---|---|
| Orders, revenue, new or repeat, channel | `obt_orders` |
| Products, SKUs, margins, mixed carts | `obt_order_lines` |
| Customers | `obt_customers`, one row per customer per store and platform |
| Daily company totals next to spend | `rpt_executive_summary_daily` |
| Ads | `rpt_ad_performance_daily` |
| Retention and LTV by cohort | `rpt_cohort_ltv_by_first_valid_purchase_attribute_no_product_filters` |
| Email, SMS, and push | `rpt_outbound_message_performance_daily` |
| Funnel and sessions | `obt_funnel_event_history`, or the hourly rollup beside it |
| Multi-touch attribution, only when asked | `obt_purchase_journeys_with_mta_models` in the experimental dataset. Its columns depend on the models turned on |

`obt_*` tables have the common joins done. `rpt_*` tables are already at a
reporting grain: do not rebuild one from raw rows without a reason. Most `dim_*`
and `fct_*` tables, and the subscription and media-mix tables, exist only on Pro.
Describe a table before relying on it.

## Reading the metric catalog

- An alias resolves through its preferred metric: `aov` to
  `average_order_value_net_summary`, `mer` to `marketing_efficiency_ratio_summary`.
  Two similar names can still differ. A name ending in `_summary` (on
  `rpt_executive_summary_daily`) is the number shown on SourceMedium dashboards,
  Insights reports, and the iPhone app, counting refunds on the day processed.
  The same name without it, such as `average_order_value_net` (on `obt_orders`),
  counts valid orders by order date. Use the `_summary` one unless the person asks
  for the other, and say which one you used.
- To split reported orders, revenue, discounts, refunds, or AOV by an order detail,
  such as country or discount code, give `query_metrics` the `obt_orders` column in
  `group_by` or `filters`. Sales reported without an order have no such detail, so the
  parts can add up to less than the total. A few orders also count on another day.
- `cpa` and `cac` resolve to `customer_acquisition_cost_summary`, which divides
  spend by new customers' orders. It is not a platform's own cost per conversion.
- `calculation` is documentation, not SQL. Its `[filter applied]` is in
  `filter_condition`, written with real column names.
- `metric_time_expression` is the date the metric reports on.
- Percentages come in two scales. A rate such as `click_through_rate` is a
  fraction: `0.021` is 2.1%. A growth rate such as `revenue_mom_growth_rate` is
  already a percentage. An expression ending in `* 100` tells you which.
- A metric that counts distinct people, such as `returning_customers`, cannot be
  added up across days. Someone who bought twice is counted twice.
- `Multiple models` means the two sides live on different tables. `query_metrics`
  combines them in one call. Do not group that call by `source_system`: it is the
  store's platform on orders and the ad platform on spend. In your own SQL, total
  each side on its own table for the same dates, then divide the totals.
- A `..._summary` metric is not always its namesake. Compare the filters before
  using one for the other. Its net revenue also counts a refund on the day it was
  processed, where order metrics count it on the order's day. Say which you used.
- Without the MCP, read `calculation`, `filter_condition`, and
  `metric_time_expression` from `dim_semantic_metric_catalog` each time. Do not
  keep a copy: SourceMedium changes filters, for example when a new marketplace
  starts to count.

## Revenue and valid orders

- `is_order_sm_valid` is false when payment is missing, voided, cancelled,
  uncollectible, or still a draft, when an order was **fully refunded** or
  cancelled for fraud or a declined payment, and on channels that do not count.
  The
  [definition](https://docs.sourcemedium.com/help-center/core-concepts/data-definitions/is-order-sm-valid)
  has the current list.
- Some orders stay valid that a reader may expect to drop: unpaid orders,
  partial refunds, Shopify orders cancelled with no payment change, and refunded
  Amazon orders, whose status stays `paid`.
- Amazon's newest orders carry estimates until they settle (`is_pending`).
- `order_discounts` and `order_refunds` are negative or zero. Net revenue is
  gross plus discounts plus refunds. Show refunds as a positive amount.
- `order_total_revenue` adds net shipping and taxes. Duties are separate.
- `rpt_executive_summary_daily` will not match `obt_orders` exactly. It keeps
  channels that do not count as their own rows, dates refunds on the day they
  were processed, and leaves shipping discounts out of `order_discounts`. Use its
  `*_summary` metrics when the number must match a sales report.

## Refunds

- On `obt_orders`, a refund sits on the day the **order** was placed, so last
  month keeps changing. To count refunds on the day they were **processed**, as
  Shopify's sales report does, use `fct_refunds_processed` or
  `rpt_executive_summary_daily`.
- A refund rate on valid orders counts partial refunds only on Shopify, because
  fully refunded orders are not valid. `QUERY_PATTERNS.md` has the version that
  includes them. Say which one you report.
- An even exchange, or a return paid as an app's own store credit, books as
  refunding nothing.
  [Refund logic](https://docs.sourcemedium.com/help-center/core-concepts/data-definitions/refund-logic)
  covers the cases.

## Currency

- Standard money columns are in the store's reporting currency once conversion
  is on. `is_order_currency_canonicalized` says whether a row was converted.
  `order_currency_code` stays the currency the customer paid in.
- Never add amounts across currencies. Some ad platforms stay in the account's
  own currency, so a spend total across platforms can mix them.
- Costs typed into settings stay in the currency they were typed in.

## New customers and guests

- New means `sm_valid_order_sequence = '1st_order'`. `order_sequence` counts
  invalid orders too, and gives a different answer.
- The new-customer metrics also limit the channels. Take that filter from the
  metric.
- Customers are counted per store and platform. The same person on Shopify and
  Amazon is two.
- Guest checkouts have no `customer_id` and share one `sm_customer_key` per store
  and platform. A distinct count sees them as one person, and nearly all their
  orders read as repeat. Check the size with `COUNTIF(customer_id IS NULL)`, and
  say so when it matters.

## Stores and channels

- Several stores can share the same tables. Leaving out `sm_store_id` combines
  them. Name stores from `get_data_context`, never by id.
- Each brand has its own subset of channels, and SourceMedium adds new ones. Read
  the values that exist. The
  [channel guide](https://docs.sourcemedium.com/data-transformations/order-segmentation/sales-channel)
  says what each means and which count as valid.
- When a channel looks wrong, look at what decided it before changing anything:
  `sm_default_channel`, the source platform's own channel, tags, discount codes,
  and `sm_utm_source_medium`. `QUERY_PATTERNS.md` has the query.
- Most category columns are stored lowercase with underscores (`online_dtc`). A
  few tables, such as `rpt_outbound_message_performance_daily`, keep the display
  form (`Online DTC`). UTMs, campaign names, and product names keep their source
  spelling.

## Advertising

- `rpt_ad_performance_daily` has more than one row per ad and day. Always sum it.
- The ad platform is `source_system`. On this table, `sm_channel` is the sales
  channel the ads sell through, so Meta, Google, and TikTok share one value.
- `ad_platform_reported_revenue` is what the ad platform claims. It is not order
  revenue. Blended ROAS and MER use order revenue.
- Some spend has no clicks or impressions reported, such as TikTok LIVE GMV Max
  and Shopify Shop Campaigns. The catalog's CPC and CPM leave it out. In your own SQL,
  divide only the spend on rows where `ad_impressions` or `ad_clicks` is not
  NULL. Do not drop all of GMV Max: Product GMV Max reports both.

## Cohort LTV

Every cohort appears many times in this table: once per line type, per
acquisition dimension and value, per channel, and per store. Every query must
settle all four.

1. `sm_order_line_type`: exactly one, usually `all_orders`.
2. `acquisition_order_filter_dimension`: exactly one. `no_filters` is the whole
   cohort. To compare sources, use `source/medium` and group by
   `acquisition_order_filter_dimension_value`.
3. `sm_channel`: filter to one, or sum across them. There is no total row.
4. `sm_store_id`: filter to one, or sum.

Then:

- **LTV is `SUM(cumulative_order_net_revenue) / SUM(cohort_size)`** at one
  `months_since_first_order`. An average of per-row LTVs is wrong.
- `cohort_size` repeats down a cohort's months. Sum it across channels and
  stores at one month, never across months.
- `months_since_first_order` starts at 0. The newest months are partial, so for
  an N-month LTV keep cohorts at least N + 1 full months old.
- With no horizon given, use six months and say so. Show the cohort size, and do
  not rank tiny cohorts.
- `cost_per_acquisition` is the blended figure for the cohort's month and
  channel. It is the same for every source, so it cannot compare them.
- Two columns are spelled in ways you would not guess:
  `cumulative_order_gross_profit` and `cumulative_ordered_quantiy`.

For a window this table lacks, build cohorts from `obt_orders`: valid orders,
`sm_valid_order_index = 1` as the start, and guests left out.

## Subscriptions

`obt_orders` answers order-level questions (`is_subscription_order`,
`subscription_order_sequence`). `obt_order_lines` answers product-level ones,
mixed carts included. Subscriber and churn tables are on Pro.

## Inventory, fulfillment, support, and reviews

- `obt_inventory_positions` is stock now, not history. The same units can appear
  under Shopify, Amazon, and an ERP, so never add across `source_system`. For
  Shopify totals, filter `is_inventory_default_total_eligible = TRUE`. If that
  leaves no rows, use `is_inventory_quantity_eligible = TRUE`. A negative quantity
  is oversold.
- `obt_purchase_order_lines` holds an order once per system. Filter one
  `source_system`, and group by `currency_code` before adding costs. Its `sku`
  keeps source casing: join on `LOWER(TRIM(sku))`.
- `rpt_shopify_order_fulfillment` and `rpt_fulfillment_backlog_daily` cover only
  stores whose orders all come through SourceMedium's own Shopify connection.
  `obt_shipments` follows the same rule for Shopify stores, and also lists
  ShipHero parcels (`source_system = 'shiphero'`) for stores without Shopify
  orders (without carrier transit or delivery times). No rows means not covered,
  not that nothing is late.
- The backlog tables count a queue once a day, on a UTC date. Zero is a clear
  queue. A missing day was never counted.
- `obt_return_inspections` is the warehouse's view of a return, and `fct_returns`
  is the customer's. Leave out archived lines from the first.
- `obt_reviews` includes unpublished and pending reviews. Filter
  `is_review_published` to match the storefront.
