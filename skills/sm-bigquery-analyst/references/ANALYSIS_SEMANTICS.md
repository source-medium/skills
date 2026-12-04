# Analysis Semantics

Use this when choosing tables, resolving what a metric means, or explaining why a
SourceMedium result differs from another tool. Tables and columns are in
`SCHEMA.md`; SQL is in `QUERY_PATTERNS.md`.

## Table Selection

- Start with `obt_*` tables: business-ready, with common joins already done.
- Use `rpt_*` tables when the question matches their grain (daily executive KPIs,
  ad performance, cohort LTV, messaging, funnel). Do not rebuild a report metric
  from raw rows unless the user needs a different grain or a reconciliation.
- Use `dim_*` and `fct_*` tables (mostly dedicated-warehouse only) for lower-grain
  debugging and joins the OBTs do not expose.
- Use `<sm_experimental>` only for multi-touch attribution and purchase journeys.
- Use the live Shopify and Meta MCP tools only for current provider state or a
  field the warehouse lacks. Their numbers follow the provider's definitions,
  not SourceMedium's (`MCP.md`).

## Metric Resolution

SourceMedium's numbers are defined in `<sm_metadata>.dim_semantic_metric_catalog`.
Resolve a named metric there before computing it; if the SourceMedium MCP is
connected, `query_metrics` compiles the definition for you.

When `query_metrics` refuses a metric, compute it with SQL from the catalog row
and say why in the notes. It compiles one table per call, so it refuses every
cross-table ratio (`underlying_model` is `Multiple models`: CAC, MER, and the
new-customer MER and conversion rate); rebuild those as below, or as in
`QUERY_PATTERNS.md`. It also refuses formulas it cannot parse and filters it
cannot resolve.

Reading the catalog:

- `preferred_metric_name` resolves aliases: `aov` is `average_order_value_net`,
  `mer` is `marketing_efficiency_ratio`, `cac` and `cpa` point to
  `customer_acquisition_cost`, `roas` is `return_on_ad_spend`, `ctr` is
  `click_through_rate`. Read the alias row too: today the `cpa` row itself
  divides spend by `new_customers` (distinct customers) while
  `customer_acquisition_cost` divides by `new_customer_order_count`, so name the
  one you used.
- `metric_type` is `simple`, `ratio`, `derived`, or `cumulative`.
- `calculation` is documentation, **not runnable SQL**. A simple metric reads like
  `COUNT(sm_order_key) WHERE [filter applied]`; the actual filter is in
  `filter_condition`, written in the customer tables' own column names and
  values (`sm_valid_order_sequence = '1st_order'`), so it runs against
  `underlying_model` as written. A ratio reads `metric_a / metric_b` in
  metric names, not columns. A `CUMULATIVE_*` prefix is a marker.
- `underlying_model` and `semantic_model_name` name the table (`obt_orders`,
  `obt_customers`, `rpt_ad_performance_daily`, `obt_funnel_event_history`,
  `dim_product_variants`, `rpt_executive_summary_daily`,
  `rpt_media_mix_channel_daily`). `Multiple models` means a cross-table ratio.
- `metric_time_expression` is the date the metric is reported on.

Rebuilding a metric in SQL:

1. **Simple**: the aggregate in `calculation`, on `underlying_model`, with
   `filter_condition` in the `WHERE`,
   dated by `metric_time_expression`.
2. **Ratio or derived**: resolve each metric in `dependent_metrics` the same way,
   each with its own filter and table. Aggregate each side to the reporting grain,
   join on that grain (usually date), then divide:
   `SAFE_DIVIDE(SUM(numerator), SUM(denominator))`.
3. **Never average a row-level ratio.** The mean of per-row ratios is a different,
   incorrect number. This applies to AOV, ROAS, MER, CAC, rates, and cohort LTV.
4. If `has_filter` is true but `filter_condition` is NULL, the filter could not be
   published; build each side from its dependents and say so.

State the catalog metric name, and its filter, in the receipt notes.

## Common Definitions

Confirm against the catalog; these are the definitions it carries today.

| User says | Definition |
|-----------|------------|
| revenue | `order_net_revenue` on valid orders, unless gross or total is asked for |
| orders | `COUNT(sm_order_key)` on valid orders |
| AOV | `SUM(order_net_revenue) / COUNT(sm_order_key)`, valid orders |
| new customers | `COUNT(DISTINCT sm_customer_key)` where valid, `sm_valid_order_sequence = '1st_order'`, and `sm_channel IN ('online_dtc', 'amazon', 'tiktok_shop')` |
| ad spend | `SUM(ad_spend)` on `rpt_ad_performance_daily`, dated by `date` |
| MER / ROAS | `order_net_revenue` (orders) / `total_ad_spend` (ads), each aggregated separately, then divided |
| CAC | `total_ad_spend` / `new_customer_order_count` (first valid orders in those three channels). The catalog's `cpa` row divides by `new_customers` instead |
| platform ROAS | `SUM(ad_platform_reported_revenue) / SUM(ad_spend)`: what the ad platform claims, not order revenue |
| demand revenue | `order_net_revenue_before_refunds`: gross revenue minus discounts, before refunds |
| sales-report revenue (sales on the order date, refunds on the day processed) | The `rpt_executive_summary_daily` metrics `order_gross_revenue_summary`, `order_discounts_summary`, `order_gross_revenue_after_discounts_summary`, `order_refunds_summary`, `order_net_revenue_summary` |

`rpt_executive_summary_daily` carries revenue and spend side by side and is a
convenient rollup, but its revenue need not reconcile exactly to `obt_orders`:

- It keeps every delivered channel as its own rows, including `excluded`,
  `draft_orders`, `exchanged`, and the `*_via_shopify` channels. An unfiltered
  sum includes them all, so choose the channels.
- Its `order_refunds` are the refunds processed that day, and its
  `order_net_revenue` puts sales on the order date and refunds on the refund
  date. `obt_orders` puts every refund on its order's date.
- Its `order_discounts` leave out shipping discounts, which
  `order_net_shipping_revenue` already nets. That includes Amazon rows.

Use the catalog definition when the number must match SourceMedium reporting.

## Revenue, Refunds, and Valid Orders

- Start order analysis from `is_order_sm_valid = TRUE`; without it totals will
  not match any SourceMedium surface. It is false for orders with a missing,
  voided, cancelled, uncollectible, draft, or fully **refunded** payment status,
  orders cancelled for fraud or a declined payment (even if still marked paid),
  or excluded zero-value sales, and for every order whose `sm_channel` is not
  `online_dtc`, `amazon`, `tiktok_shop`, `retail`, or `wholesale`. So
  valid-order totals leave out fully refunded orders, and the other channels
  return nothing once the flag is applied.
- Some orders stay valid that a reader may expect to drop: unpaid or
  payment-due orders, partially refunded orders, Shopify orders cancelled
  without a change of payment status, and refunded Amazon orders, whose payment
  status stays `paid`.
- Amazon's most recent orders appear before they settle, with
  `is_pending = TRUE`. Once its items arrive, a pending order counts as valid on
  estimated revenue. A cancelled order, an order whose items have not arrived,
  and an order whose currency Amazon has not reported yet stay invalid.
- `order_gross_revenue`: line price times quantity, excluding gift cards.
- `order_discounts` and `order_refunds` are stored as **negative** numbers (or 0).
- `order_net_revenue_before_refunds = order_gross_revenue + order_discounts`.
- `order_net_revenue = order_gross_revenue + order_discounts + order_refunds`.
  The default for revenue, profitability, and LTV.
- `order_total_revenue = order_net_revenue` + net shipping + net taxes + net
  shipping taxes. Duties are separate (`order_net_duties`) and not included.
- Present refunds as positive amounts with `ABS(SUM(order_refunds))`; keep the
  raw sign when reconciling net revenue.

### Refund Dates and Refund Rates

- The refund fields on `obt_orders` sit on the order's row, whenever the refund
  happened. Grouped by order date, each refund counts on the day its order was
  placed, so last month's figures keep changing as refunds arrive.
- To count refunds on the day they were processed, as Shopify's sales reports
  do, use `fct_refunds_processed` (one row per refund line, dated by
  `refunded_at_local_datetime`) or `rpt_executive_summary_daily`.
- Because fully refunded orders are not valid, a refund rate on valid orders
  counts partial refunds only. To include full refunds, add the orders with
  `order_payment_status = 'refunded'`, no `order_cancelled_at`, and a valid
  `sm_channel` (`QUERY_PATTERNS.md`). Say which rate you report.
- On Shopify, an exchange that moves no money books as refunding nothing when
  the order refunded no money at all and no other refund on it pays out more
  than the items it lists: the item's revenue and tax stay on the order. A
  return paid as an app's own store credit books the same way. If the money
  comes back in a separate refund on the same order, the refunds together book
  the item, its tax, and its shipping as refunded, even when no payment was
  collected. A kept return fee makes `order_refunds` smaller by the amount
  kept.

### Currency

- The reporting currency is the store's currency (`dim_stores.store_currency_code`).
  When reporting-currency conversion is on, standard money fields such as
  `order_net_revenue` hold converted values; `is_order_currency_canonicalized`
  says whether a row's do, and `order_converted_currency_code` names the
  currency. `order_currency_code` stays the currency the order was placed in.
- Label a money figure with the reporting currency only when it was converted.
  Reconcile against the source with the `order_original_*` fields.
- Never add amounts across currencies. Advertising sources outside
  SourceMedium's conversion list stay in their account currency, so a total
  across channels or ad platforms can mix currencies.
- Costs entered through configuration (product, shipping, and fulfillment
  costs, processing fees) stay in the currency they were entered in, so profit
  is in the reporting currency only if those costs were entered in it.

## New vs Repeat Customers

- New customer orders: `sm_valid_order_sequence = '1st_order'`. Repeat:
  `'repeat_order'`. Both are NULL on invalid orders.
- Do not use `order_sequence` for this: it counts invalid orders too, so a
  customer whose first order was cancelled is classified differently.
- The catalog's new-customer metrics also restrict to `online_dtc`, `amazon`, and
  `tiktok_shop`.
- Customer identity is per store and source system. Guest checkouts (no
  `customer_id`) collapse into one `sm_customer_key` per store and source, so a
  distinct-customer count counts all guests as one customer, and almost every
  guest order is a `repeat_order` (only the guest key's first order is
  `1st_order`). New-customer revenue and counts therefore leave out nearly all
  guest checkouts. Say so when guest volume is material
  (`COUNTIF(customer_id IS NULL)`).

## Store and Channel Scope

- `sm_store_id` scopes to one store; a tenant can have several in the same
  tables. Discover the values; leaving the filter off combines stores.
- `sm_channel` values, as published: `online_dtc`, `amazon`, `amazon_via_shopify`,
  `tiktok_shop`, `tiktok_shop_via_shopify`, `retail`, `wholesale`, `mirakl`,
  `partners_/_affiliates`, `draft_orders`, `exchanged`, `excluded`. Each tenant
  has a subset; list them before filtering. Only `online_dtc`, `amazon`,
  `tiktok_shop`, `retail`, and `wholesale` can hold valid orders, so analyze the
  others without the valid-order flag and say so.
- How a channel is assigned, first match wins: an `sm-exclude-order` tag gives
  `excluded`; native TikTok orders give `tiktok_shop`; Shopify orders sold
  through TikTok (for a store that also has a native TikTok feed) give
  `tiktok_shop_via_shopify`; Amazon's non-Amazon sales channel gives `wholesale`;
  marketplace and retail defaults (`amazon`, `amazon_via_shopify`, `tiktok_shop`,
  `mirakl`, `retail`) are kept; otherwise the tenant's channel-mapping
  configuration applies, falling back to `sm_default_channel`.
- `sm_default_channel` is the channel before configuration overrides.
  `sm_sub_channel` is a finer breakdown from the same configuration.
  `sm_order_sales_channel` and `source_system_sales_channel` are the source
  platform's own sales-channel fields.
- When channel results look wrong, inspect those inputs, plus
  `sm_utm_source_medium`, tags, and discount codes, before overriding anything.

## Subscriptions

- `obt_orders` for order-level subscription trends: `sm_order_type`,
  `is_subscription_order`, `subscription_order_sequence`,
  `subscription_order_index`.
- `obt_order_lines` for product-level subscription work, mixed carts, bundles,
  add-ons: `order_line_type`, `is_order_line_subscription`, `subscription_id`.
- The subscription and subscriber tables are on the dedicated warehouse only;
  the shared warehouse has `subscription_master`.

## Marketing and Attribution

- Ad performance: `rpt_ad_performance_daily`, always aggregated (it is not unique
  per ad and day). Group by `source_system`, `sm_channel`, campaign, ad group,
  or ad fields.
- TikTok GMV Max rows (`ad_campaign_type = 'gmv_max'`) carry spend with NULL
  clicks and impressions. Exclude them from TikTok CPC, CTR, and CPM, and say so.
- Before deep attribution work, check health: UTM coverage, fallback signals,
  direct or unattributed share, click ids, landing pages, referrers, freshness.

## Cohort LTV

`rpt_cohort_ltv_by_first_valid_purchase_attribute_no_product_filters` is the
cohort table. Its rows multiply along four axes, and every query must pin or
sum each one:

1. `sm_order_line_type`: exactly one of `all_orders`, `one_time_orders_only`,
   `subscription_orders_only`.
2. `acquisition_order_filter_dimension`: exactly one of `no_filters` (the whole
   cohort), `source/medium`, `campaign`, `discount_code`, `sub_channel`,
   `zero_party_attribution`, `order_type_(sub_vs._one_time)`. Group by
   `acquisition_order_filter_dimension_value` to segment within it.
3. `sm_channel`: the table publishes `online_dtc` and `amazon` separately, with
   no all-channel row. Filter to one channel and say so, or sum across them.
4. `sm_store_id`: filter or sum, as for any multi-store question.

Then:

- **LTV = `SAFE_DIVIDE(SUM(cumulative_order_net_revenue), SUM(cohort_size))`**
  at the reporting grain. Never `AVG(cumulative / cohort_size)`: that averages
  channels and segments unweighted and has understated real cohorts by 11% to 15%.
- `cohort_size` is constant down a cohort's offsets. Sum it across channels,
  stores, and segments at one offset; never sum it across offsets, and never
  take its MAX, MIN, or AVG.
- `months_since_first_order` is 0-indexed: 0 is the acquisition month.
- `cohort_month` is the store-local month of the customer's first valid order in
  that channel.
- The newest offsets are partial. For an N-month LTV, keep cohorts with
  `cohort_month <= DATE_SUB(DATE_TRUNC(CURRENT_DATE(), MONTH), INTERVAL N + 1 MONTH)`.
- Default to a 6-month horizon when the user names none, and say so.
- Flag cohorts below a stated minimum size (SourceMedium's own assistant uses 10
  customers) instead of ranking them.
- Summarizing across cohorts: pool them, `SUM(cumulative_order_net_revenue) /
  SUM(cohort_size)` over every cohort at one offset (customer-weighted). Only if
  the user wants each cohort to count equally, compute each cohort's LTV first
  and then average those, and say so.
- `cost_per_acquisition` is per store, cohort month, and channel, repeated across
  every dimension value; it cannot be attributed to a source/medium. Take
  cohort CAC from the `no_filters` rows, weighted by `cohort_size`.
- `cumulative_order_gross_profit` (not `cumulative_gross_profit`) is the profit
  column; the quantity column is spelled `cumulative_ordered_quantiy`.

For a custom window the table does not offer, build cohorts from `obt_orders`:
valid orders, `sm_valid_order_index = 1` as the anchor, `customer_id IS NOT NULL`
to exclude guests. Expect small differences from the cohort table, which assigns
one cohort per customer per channel.

## Inventory, Operations, and Reviews

- `obt_inventory_positions` is current state, not a movement ledger. Never sum
  across `source_system`: Amazon, GoodDay, and Pipe17 rows always have
  `is_inventory_default_total_eligible = FALSE`, so they do not double-count
  against Shopify. For Shopify totals start with
  `is_inventory_default_total_eligible = TRUE`; if that drops every Shopify row
  (SourceMedium cannot tell which locations are physical on some connections),
  use `is_inventory_quantity_eligible = TRUE`. For GoodDay, Pipe17, or Amazon
  inventory, filter that `source_system`. `inventory_quantity_available` is the
  field for most questions; a negative value is oversold or backordered.
- `obt_purchase_order_lines`: a purchase order kept in both GoodDay and Pipe17
  appears once per system, so filter one `source_system` before summing
  `ordered_units`, `received_units`, `open_units`, or `extended_landed_cost`.
  `landed_cost_per_unit` is NULL when any input is missing, which includes
  every Pipe17 line. Costs are in `currency_code`; group by it before summing.
  Its `sku` keeps the source's casing, so join `obt_inventory_positions` on
  `LOWER(TRIM(po.sku)) = inv.sku` and `sm_store_id`.
- `rpt_shopify_order_fulfillment`, `rpt_fulfillment_backlog_daily`, and
  `obt_shipments` cover only Shopify stores whose orders come entirely through
  SourceMedium's own Shopify connection. An empty result means the store is not
  covered, not that every order shipped. A NULL `fulfillable_quantity` is
  unknown, not zero. In `obt_shipments`, filter `is_order_sm_valid = TRUE` to
  match order metrics, and leave a buffer before comparing recent weeks: their
  slower parcels have not delivered yet.
- `rpt_fulfillment_backlog_daily` and `rpt_support_backlog_daily` count a queue
  once a day. Zero is a clear queue. A missing day means no count was taken,
  and past days cannot be counted after the fact.
- `obt_return_inspections` is the warehouse's side of returns (Two Boxes); the
  customer-facing return requests, refunds, and exchanges are in `fct_returns`.
  Filter `is_line_item_archived = FALSE`.
- `obt_reviews`: `is_review_published` is true for published reviews, false for
  unpublished ones, and NULL for pending ones. Filter on it to count the reviews
  shown on the storefront, as the average review rating metric does.
  `reviewer_latest_product_order_key` is evidence of a purchase, not
  necessarily the order the review is about.

## Data Health Before Conclusions

Run a diagnostic before answering a surprising result:

- Table freshness and availability from `dim_data_dictionary`.
- Store ids and the selected store scope.
- Categorical value distributions before filters.
- Null rates and distinct counts for join keys and attribution fields.
- Date coverage, and the local datetime column used.
- The catalog definition and filter for every named metric.

If the SourceMedium MCP is connected, `get_account_health` reports each
connection's status, freshness, open incidents, and who fixes them (the
customer, the provider, or SourceMedium), in the customer's own vocabulary. It
covers data flow, not ad performance. A connected source is not proof that its
data has arrived; check both.
