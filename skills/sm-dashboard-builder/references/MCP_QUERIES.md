# The MCP Call for Each Chart

How to get a dashboard's numbers from the SourceMedium MCP: which call answers which
chart, and how to read what comes back. Run each call here before you build anything.

The metric names below are examples that work today. The catalog is the authority, so
look each one up first.

## Contents

- [Read the workspace once](#read-the-workspace-once)
- [Find the metric](#find-the-metric)
- [Calls by chart](#calls-by-chart)
- [Filters](#filters)
- [Read the result](#read-the-result)
- [What you can add up](#what-you-can-add-up)
- [Charts with no metric](#charts-with-no-metric)
- [When a call is refused](#when-a-call-is-refused)

## Read the workspace once

Call `get_data_context` first, and keep these:

| Field | Use it for |
|---|---|
| `warehouse.stores[].warehouse_store_id` | The value for a store or brand filter. Never show it: label stores with `store` |
| `store_currency_code` | The currency on every money chart. If stores differ, chart them apart. Never add two currencies |
| `store_timezone` | "Today" in any SQL you write |
| `context.human` | The team's own notes, such as which metric they mean by a word |
| `project_id`, `allowed_datasets` | Table names in SQL |

## Find the metric

Search once for the whole dashboard, with up to eight terms:

`search_data_catalog` with `query: ["net revenue", "ad spend", "new customers"]`

Read three things on each metric:

- **`description`**: what it counts. Two metrics with similar names often differ here, for
  example by refund date or sales channel.
- **`underlying_model`**: its table. One call can combine metrics on different tables, for
  the same dates. A `group_by` or filter column must then be on every one of them, and mean
  the same thing: `source_system` is the store's platform on orders and the ad platform on
  ads.
- **`preferred_metric`**, when present: use that name.

For breakdowns, describe the table once with `tables` and `columns` to get exact column
names. Do not guess one.

## Calls by chart

All are `query_metrics`. `last` sets the dates each time the call runs, so the same call
works in a page that reloads.

### Headline numbers

```json
{"metrics": ["order_net_revenue_summary", "order_count_summary", "average_order_value_net_summary"],
 "last": {"count": 30, "unit": "day"}, "grain": "total"}
```

One row, three numbers matching SourceMedium dashboards, Insights reports, and the iPhone
app (refunds counted on the day processed). The same names without `_summary` count valid
orders by order date, so they will not match those screens. Do not build
a headline by adding up the trend chart's rows: see [What you can add up](#what-you-can-add-up).

### A headline and its change

**The last full week or month, against the one before.** Ask for two. Each row is right on
its own, for any metric. Work out the change on the page (this example uses `obt_orders`
metrics so `returning_customers` shares one call; use `*_summary` metrics when matching
executive summary dashboards):

```json
{"metrics": ["order_net_revenue", "average_order_value_net", "returning_customers"],
 "last": {"count": 2, "unit": "week"}, "grain": "week"}
```

**Anything else.** The catalog has ready-made comparisons for the common metrics. Search it
for `mom`, `yoy`, `mtd`, or `trailing` before you calculate one.

Month to date, against the same days last month and last year:

```json
{"metrics": ["order_net_revenue", "revenue_mom_growth_rate", "revenue_yoy_growth_rate"],
 "last": {"count": 1, "unit": "month", "include_current": true}, "grain": "month"}
```

Last 30 days, against the 30 before. A trailing metric has a value for each day, so ask for
one day:

```json
{"metrics": ["trailing_30d_revenue", "trailing_30d_vs_prior_30d_revenue"],
 "last": {"count": 1, "unit": "day"}, "grain": "day"}
```

With a `group_by`, these two list only the groups active in the current period. A channel that
sold last month but not yet this month has no row. If that matters, use two calls instead.

For other metrics or lengths, make two `total` calls. The first uses `last`. The second uses
`start_date` and `end_date`, worked out from the first result: the same number of days,
ending the day before its `start_date`. On a page that reloads, work them out on every load.

### A trend

```json
{"metrics": ["order_net_revenue", "order_count"],
 "last": {"count": 12, "unit": "week"}, "grain": "week"}
```

Match `unit` to `grain`, so every point is a whole period. Weeks start on Monday. For the
period in progress, add `"include_current": true`, and draw the last point as unfinished.

### A breakdown

```json
{"metrics": ["order_net_revenue_summary", "order_count_summary", "average_order_value_net_summary"],
 "last": {"count": 30, "unit": "day"}, "grain": "total", "group_by": ["sm_channel"]}
```

The same three also take the details of an order, such as country or discount code. Use the
`obt_orders` column:

```json
{"metrics": ["order_net_revenue_summary", "order_count_summary", "average_order_value_net_summary"],
 "last": {"count": 30, "unit": "day"}, "grain": "total", "group_by": ["order_shipping_country"]}
```

Sales reported without an order have no such detail, so these rows can add up to less than
the headline. A few orders also count on another day. If the call is refused, use
`order_net_revenue`, `order_count`, and `average_order_value_net`, and say on the page that
they count orders by order date.

- Rows arrive in name order, not by size. Sort them on the page.
- Rates are already right for each row. To fold small rows into "Other", add up the parts
  (revenue and orders), then divide.
- For a breakdown over time, use `week` or `month` with the same `group_by`. Keep it to a
  few groups.

### Ads by platform or campaign

```json
{"metrics": ["total_ad_spend", "platform_return_on_ad_spend", "cost_per_click", "click_through_rate"],
 "last": {"count": 30, "unit": "day"}, "grain": "total",
 "group_by": ["source_system", "ad_campaign_id", "ad_campaign_name"]}
```

The ad platform is `source_system`. On this table, `sm_channel` is the sales channel the ads
sell through, so Meta, Google, and TikTok share one value. This ROAS uses revenue the platform
claims. Label it that way.

### MER

```json
{"metrics": ["marketing_efficiency_ratio_summary", "order_net_revenue_summary", "total_ad_spend_summary"],
 "last": {"count": 12, "unit": "week"}, "grain": "week"}
```

These count a refund on the day it was processed. `order_net_revenue` counts it on the
order's date, so the two do not match. Use one of them across the dashboard, and say which.

### CAC

```json
{"metrics": ["customer_acquisition_cost_summary", "total_ad_spend_summary", "new_customer_order_count_summary"],
 "last": {"count": 12, "unit": "week"}, "grain": "week"}
```

CAC is the other two divided, so the three agree on the page. Spend in a period with no new
customers has no CAC: leave a gap. Only if a split is refused, try
`customer_acquisition_cost`. It leaves out orders refunded in full later, so do not show it
beside these.

### Today, by the hour

```json
{"metrics": ["order_gross_revenue_after_discounts_summary", "order_count_summary", "total_ad_spend_summary"],
 "last": {"count": 1, "unit": "day", "include_current": true}, "grain": "hour"}
```

Only some metrics have live data. Net revenue does not, because refunds are not live. Each
row's `live_not_ready` says what is still arriving. Hours exist only for days that have not
settled, usually just today, so there are no earlier hours to compare with. Show today as
"so far", and never against a full day.

## Filters

```json
{"metrics": ["order_net_revenue"], "last": {"count": 30, "unit": "day"}, "grain": "day",
 "filters": [{"column": "sm_store_id", "op": "in", "value": ["<sm_store_id>"]}]}
```

- One store: its `warehouse_store_id`. One brand: every `warehouse_store_id` with that
  brand, using `in`.
- Filters match exact values. Take them from a result, not from memory.
- When someone changes a filter on the page, make the call again with it. Filtering rows
  already on the page gives the wrong rate or customer count.
- The metric's own filters always apply, so do not repeat them.

## Read the result

- Rows are in `data.rows` of the structured result. The text beside it can be cut short.
- Money and counts arrive as text, such as `"221.01"`. Convert every number before you sort,
  add, or chart it.
- **Percentages come in two scales.** A rate such as `click_through_rate` is a fraction:
  `0.021` is 2.1%. A growth rate such as `revenue_mom_growth_rate` is already a percentage:
  `-5.4` is -5.4%. If the metric's `expression` ends in `* 100`, do not multiply again.
- Label the chart with the `start_date` and `end_date` in the result. When the newest dates
  have not settled, the result covers earlier ones and says so in `warnings`.
- A day with no activity has no row. Inside the dates the data covers, draw a sum or a count
  as zero and a rate as a gap. If there are no rows at all, find out why before you show
  anything: check the filter, then `get_account_health`.
- `null` means unknown. Never draw it as zero.
- `truncated: true` means rows are missing. Drop a `group_by` or use a coarser grain.
- `data.sql` is the query to show under the chart.

## What you can add up

Look at the metric's `expression` in the result:

| Expression | Can you add rows together? |
|---|---|
| `SUM(...)` or `COUNT(...)` | Yes |
| `COUNT(DISTINCT ...)`, such as `returning_customers` | No. Someone who bought on two days is counted twice |
| `SAFE_DIVIDE(...)`, such as AOV, ROAS, or a rate | No. Do not add or average it |

In SourceMedium's demo data, adding up 30 daily `returning_customers` values overstates the
month by 14%. To show a different period or total, call again at that grain.

## Charts with no metric

Use `run_bigquery_sql` when the catalog has no metric, which today includes product reports,
or when a chart needs the brand's own tables. Describe the tables first. Then write one
`SELECT` that does the ranking and the date range itself:

```sql
SELECT
  product_title,
  SUM(order_line_net_revenue) AS net_revenue,
  SUM(order_line_net_quantity) AS units
FROM `<project>.<sm_transformed_v2>.obt_order_lines`
WHERE is_order_sm_valid = TRUE
  AND DATE(order_processed_at_local_datetime) BETWEEN DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 30 DAY)
    AND DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
GROUP BY product_title
ORDER BY net_revenue DESC
LIMIT 20
```

- Return the rows the chart draws. Do not pull orders and add them up on the page.
- Put several series in one query rather than one query each.
- A TIMESTAMP arrives as epoch seconds. Return a DATE or formatted text.
- Check its total against the closest `query_metrics` total for the same dates, and explain
  any difference.
- A teammate limited to some brands cannot run SQL. Their charts need metrics.

`DASHBOARD_SQL.md` has more tile queries, including cohorts, and what to validate.

## When a call is refused

| The message says | Do |
|---|---|
| Its tables cannot be combined, or a column is not on one of them | Drop the `group_by` or filter that one table lacks, or use `day` grain instead of `hour`. If it still refuses, make one call for each table with the same dates, then divide |
| It is a running total | Use `day` grain and read the last row |
| It has no Live counterpart | Use `day` grain, or a metric that has one |
| Unknown metric | Search the catalog. Do not write your own version of a metric it has |
| `QUERY_SCOPE_DENIED` | This person may not run SQL here. Use a metric, or say so on the chart |
| `QUERY_TOO_EXPENSIVE`, `QUERY_TIMEOUT` | Shorten the dates or aggregate more |
