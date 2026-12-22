# The Brand's Own Tables

How to use a table SourceMedium does not define, alone or joined to
SourceMedium's. Joining in the warehouse needs Pro or Enterprise. On Foundation,
read each side separately, combine the results outside, and say so.

## Learn the table first

Find it with `search_data_catalog` by part of its name, then describe it. Then
answer these before writing the real query, with small bounded reads:

1. **What is one row?** Compare `COUNT(*)` with `COUNT(DISTINCT <key>)`.
2. **Is it a history, a snapshot, or a log of every sync?** A daily snapshot must
   not be summed across days. A synced copy can hold every version of a record:
   keep the newest, and drop soft-deleted ones.
3. **How far does it reach, and how fresh is it?** Use its business date.
4. **What are the real values?** Exports often pad or recase them, so an exact
   match on `Open` returns nothing. Trim, then list.
5. **Which columns are personal data?** Do not return them.

```sql
SELECT
  COUNT(*) AS row_count,
  COUNT(DISTINCT <join_key>) AS distinct_keys,
  COUNTIF(<join_key> IS NULL) AS null_keys
FROM `<your_project>.<your_dataset>.<your_table>`
```

Write down what you learn where the next agent will read it. If the person is an
Admin or Editor, offer to save it as the table's AI instruction (`MCP.md`). It
then reaches every teammate's agent. Otherwise keep a `sourcemedium_custom_data.md`
in their project. A useful note fits in a few lines:

```
One row per SKU per day (a snapshot: use one date, never sum across days).
Join to SourceMedium on LOWER(TRIM(sku)). Loaded nightly from the warehouse
system, complete from 2025-03. Owner: operations. status is padded: TRIM it.
```

## Join keys

`sm_order_key` and `sm_customer_key` are SourceMedium's own hashes. No other
system has them.

| The brand's data has | Join on |
|---|---|
| Orders from the store platform | `sm_store_id`, `source_system`, and `order_id` together. `order_id` alone can match another platform's order |
| Customers from the store platform | `sm_store_id`, `source_system`, and `customer_id`. Guests have none |
| Only an email | `obt_customers.customer_email_hashed`, which is `TO_BASE64(SHA256(LOWER(TRIM(email))))`: base64, not hex |
| Products | `LOWER(TRIM(sku))` on both sides |
| Daily figures | The date, against the store-local order date |

## Join without inflating revenue

Reduce the brand's side to one row per key first. Then prove it: the SourceMedium
total after the join must equal the total before it.

```sql
WITH theirs AS (
  SELECT <store_col>, <source_system_col>, <order_id_col>, SUM(<metric>) AS custom_metric
  FROM `<your_project>.<your_dataset>.<your_table>`
  GROUP BY <store_col>, <source_system_col>, <order_id_col>
)
SELECT
  DATE(o.order_processed_at_local_datetime) AS order_date,
  SUM(o.order_net_revenue) AS net_revenue,
  SUM(t.custom_metric) AS custom_metric,
  COUNTIF(t.<order_id_col> IS NULL) AS orders_without_a_match
FROM `<project>.<sm_transformed_v2>.obt_orders` AS o
LEFT JOIN theirs AS t
  ON o.sm_store_id = t.<store_col>
 AND o.source_system = t.<source_system_col>
 AND o.order_id = t.<order_id_col>
WHERE o.is_order_sm_valid = TRUE
  AND DATE(o.order_processed_at_local_datetime) BETWEEN DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 30 DAY)
    AND DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
GROUP BY order_date
ORDER BY order_date DESC
```

Use a `LEFT JOIN` from SourceMedium's side and report the misses. An inner join
drops them without a word.

## Keep the names apart

SourceMedium's metrics keep SourceMedium's names. A number that uses the brand's
own table, or its own rule, gets its own name and a sentence saying how it
differs. SourceMedium's figures leave out drafts, cancellations, and full refunds.
The brand's table may not, so expect a gap and explain it.
