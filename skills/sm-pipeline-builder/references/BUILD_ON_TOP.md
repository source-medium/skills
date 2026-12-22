# Build on Top of Warehouse Data

Turn a query that keeps being rerun into something the whole team can use.

## Contents

- [Prove the query](#prove-the-query)
- [Pick the lightest form](#pick-the-lightest-form)
- [A view](#a-view)
- [A scheduled table](#a-scheduled-table)
- [dbt or Dataform](#dbt-or-dataform)
- [Test it](#test-it)
- [When SourceMedium's definition changes](#when-sourcemediums-definition-changes)
- [Teach it to every agent](#teach-it-to-every-agent)
- [Keep it tidy](#keep-it-tidy)

## Prove the query

Do this before writing any DDL. Run it through the MCP when the MCP can reach every
table and finish the query. Use a capped `bq` query for another project's tables or a
larger read, and still take the comparison total from `query_metrics`.

- Settle four things with the person: what one row is, which columns make it
  unique, which date it reports on, and who will use it.
- Run it for a finished period. Compare its total with `query_metrics`, or with
  a number the person already trusts. Explain any gap.
- For a SourceMedium metric, copy the expression and filter from the `sql` that
  `query_metrics` returned. Do not rewrite them from memory.

Keep SourceMedium's dimensions (`sm_store_id`, `sm_channel`, the store-local date)
in the result. Someone will need to split by them, and tests need them to tie out.

## Pick the lightest form

| Form | Choose it when | Cost |
|---|---|---|
| View | The query is quick, or used now and then. This is the default | Runs the query on every read. Always current |
| Table on a schedule | It is slow, large, or read many times a day, or the past must not change | As fresh as its last run |
| dbt or Dataform | Several models depend on each other, or the team reviews changes in Git | A project to look after |
| BigQuery ML or a procedure | The result needs a model or several steps | A script to look after |

Start with a view. Move to a table when someone feels the wait.

## A view

```sql
CREATE VIEW `<project>.<your_dataset>.sku_sales_daily` (
  order_date OPTIONS (description = 'Store-local order date'),
  sm_store_id,
  sm_channel,
  sku,
  units OPTIONS (description = 'Units ordered, before refunds'),
  net_revenue OPTIONS (description = 'order_line_net_revenue on valid orders')
)
OPTIONS (description = 'One row per day, store, channel, and SKU. Valid orders only.')
AS
SELECT
  DATE(order_processed_at_local_datetime) AS order_date,
  sm_store_id,
  sm_channel,
  LOWER(TRIM(sku)) AS sku,
  SUM(order_line_quantity) AS units,
  SUM(order_line_net_revenue) AS net_revenue
FROM `<project>.<sm_transformed_v2>.obt_order_lines`
WHERE is_order_sm_valid = TRUE
  AND order_line_id IS NOT NULL
GROUP BY ALL
```

`CREATE VIEW` fails if the name is taken, which is what you want the first time.
Use `CREATE OR REPLACE` only for a view you made.

Dry-run the statement, then create it:

```bash
bq query --project_id=<project> --use_legacy_sql=false --dry_run < sku_sales_daily.sql
bq query --project_id=<project> --use_legacy_sql=false < sku_sales_daily.sql
```

## A scheduled table

Save the refresh as one script. It stops with a clear message, and leaves the last
good table in place, when SourceMedium's tables are not ready or the new build is
missing recent days:

```sql
DECLARE sources ARRAY<STRING> DEFAULT ['obt_order_lines'];

-- 1. Every source table was published lately.
ASSERT (
  SELECT COUNT(DISTINCT requested_model_name)
  FROM `<project>.<sm_metadata>.obt_data_movement_job_logs_v1`
  WHERE requested_model_name IN UNNEST(sources)
    AND status = 'success'
    AND NOT dry_run
    AND created_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 12 HOUR)
) = ARRAY_LENGTH(sources) AS 'SourceMedium has not published every source table in the last 12 hours';

-- 2. Build to one side.
CREATE TEMP TABLE next_build AS
SELECT
  DATE(order_processed_at_local_datetime) AS order_date,
  sm_store_id,
  sm_channel,
  LOWER(TRIM(sku)) AS sku,
  SUM(order_line_quantity) AS units,
  SUM(order_line_net_revenue) AS net_revenue
FROM `<project>.<sm_transformed_v2>.obt_order_lines`
WHERE is_order_sm_valid = TRUE
  AND order_line_id IS NOT NULL
GROUP BY ALL;

-- 3. Check it. An empty build fails here too.
ASSERT (SELECT MAX(order_date) FROM next_build) >= DATE_SUB(CURRENT_DATE('<store_timezone>'), INTERVAL 1 DAY)
  AS 'The new build has no rows for yesterday';

-- 4. Replace the table.
CREATE OR REPLACE TABLE `<project>.<your_dataset>.sku_sales_daily`
PARTITION BY order_date
CLUSTER BY sm_store_id, sku
OPTIONS (description = 'One row per day, store, channel, and SKU. Valid orders only. Rebuilt daily.')
AS SELECT * FROM next_build;
```

- **List every SourceMedium table the query reads** in `sources`.
- **Pick the window** from how often those tables really publish: read a few days of
  `created_at` first. SourceMedium publishes on its own timetable, so a fixed hour
  alone will sometimes read yesterday's tables.
- **Check what a good build looks like for this table.** A brand with quiet days needs
  a looser date than yesterday. Add the total or row count you agreed on.
- **In a Destinations project** that log does not exist. Replace step 1 with a check
  on the copied tables' own newest date (`SM_INTEGRATION.md`, section 7).
- **Rebuild the whole table** while that is cheap. Refunds and ad platforms
  change past days, so a rebuild stays right without any extra logic. When it
  gets expensive, delete and insert the same trailing window of days instead, as long as
  the longest a past day keeps changing.
- **Partition** by the date people filter on. **Cluster** by the next columns
  they filter on.
- **Descriptions** survive a rebuild only if the statement sets them. Column
  descriptions need the column list, with types, as in the view.

Run it once by hand. Then schedule the same file:

```bash
bq mk --transfer_config --project_id=<project> --location=US \
  --data_source=scheduled_query --display_name="sku_sales_daily" \
  --schedule="every day 13:07" \
  --params="$(python3 -c 'import json,sys; print(json.dumps({"query": sys.stdin.read()}))' < sku_sales_daily.sql)"
```

Schedule times are UTC. Avoid the exact hour, which can start a run twice. Leave out a
destination table: the statement names its own.

- **It runs as whoever created it**, and stops when that person leaves. For
  something the team depends on, an Admin can create a **Read and write** key
  under **Dashboards → Run it yourself → Other tools**, for a scheduler the
  brand runs.
- **Turn on failure emails** in the same step. They are off by default, and without them a
  stale table looks fine. `bq mk` prints the config's name, and cannot set this itself:

  ```bash
  curl -sS -X PATCH "https://bigquerydatatransfer.googleapis.com/v1/<config name>?updateMask=emailPreferences" \
    -H "Authorization: Bearer $(gcloud auth print-access-token)" -H "x-goog-user-project: <project>" \
    -H "Content-Type: application/json" -d '{"emailPreferences": {"enableFailureEmail": true}}'
  ```

  Only the person who owns the schedule gets them, so agree on who that is.
- **Check the first scheduled run**, not only the manual one:
  `bq ls --transfer_run --run_attempt=LATEST <config name>`.

## dbt or Dataform

A dbt project runs wherever the brand runs jobs, with a **Read and write** key.
Editors and Admins can write Dataform workflows in the warehouse project, but running one
needs a service account that only SourceMedium can set up there. Ask SourceMedium support
before choosing Dataform. Either way:

- Declare SourceMedium's tables as **sources**, and never as models. Give them a
  freshness test.
- Write to the brand's own datasets. Check the target schema, because a default
  profile can point anywhere.
- Keep one staging model for each SourceMedium table, listing the columns used. A
  changed column then breaks in one obvious place.
- Test each model's key for uniqueness and nulls, plus one total that ties to
  SourceMedium.

## Test it

Run these before telling anyone it exists. Keep them with the SQL.

```sql
-- One row per key: returns nothing when right
SELECT order_date, sm_store_id, sm_channel, sku, COUNT(*) AS copies
FROM `<project>.<your_dataset>.sku_sales_daily`
GROUP BY ALL
HAVING copies > 1
LIMIT 20
```

Then read it through the MCP, as a teammate's agent will. A new dataset takes
about 15 minutes to appear. A table in another project is outside the MCP: read it
with `bq`, and tell the person their agents will not see it. Sum a finished month and compare it with the total you
proved at the start.

## When SourceMedium's definition changes

A view that copies a metric's filter keeps the old rule when SourceMedium updates
it. This happens: a new marketplace starts to count as a sales channel, and every
hard-coded list of channels is suddenly short.

- Prefer flags to lists. `is_order_sm_valid` follows SourceMedium's definition. A
  typed list of channels does not.
- If a filter must be copied, note the metric's name beside it in the SQL.
- Tie the table to `query_metrics` for a finished month, on a schedule. When it
  drifts, compare the metric's current `filter_condition` with the copy.

## Teach it to every agent

An agent finds the new table by name, and knows only what its columns say. Close
that gap in the same session, with the person's approval:

1. Describe the columns whose names do not explain them.
2. Save an AI instruction on the table with `save_ai_instruction`: what a row is,
   when to use it instead of the SourceMedium table, how it differs from a
   SourceMedium metric, how often it refreshes, and who owns it. Saving **replaces
   the whole text**: read the table's current instruction first, merge, and show the
   full result before saving.
3. Ask a fresh question that should use the table, and see whether the agent
   picks it.

```
One row per day, store, channel, and SKU, valid orders only. Use this for SKU
sales by day instead of obt_order_lines. net_revenue matches SourceMedium's order
line net revenue. Rebuilt daily after SourceMedium publishes. Owner: merchandising.
```

## Keep it tidy

- Keep every statement in the brand's repository. The warehouse is where it runs,
  not where it is stored.
- One dataset per purpose, with plain names (`merchandising`, not `temp2`).
- Before replacing or dropping something, check who reads it: the catalog's
  `usage.query_jobs_180d`, then the people.
- Dropped by mistake? BigQuery can restore a table for a few days with
  [time travel](https://cloud.google.com/bigquery/docs/time-travel). A dropped
  view needs its SQL.
