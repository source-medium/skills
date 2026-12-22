# Integrating with SourceMedium Data

Everything this skill builds lives next to SourceMedium-managed data, not inside it.
This file is the boundary contract: what SourceMedium already provides, what
you may read, what you must not write, and which join keys and flags keep
your tables consistent with ours.

## 1. Check for a native path first

- **SourceMedium may already connect the source.** Check
  [All available integrations](https://docs.sourcemedium.com/data-inputs/platform-integration-instructions/all-available-integrations).
  In the workspace, **Connect data source** lists every source that can be
  connected now; sources that are not available yet sit under **Request an
  integration**. Native connectors include, for example, GoodDay, Pipe17,
  Two Boxes, Northbeam (through its Data Export API), Tatari, Postscript,
  Vibe, Judge.me and Impact Radius. A **Raw data only** connector lands
  extracted tables for custom warehouse work, without prebuilt dashboards or
  AI metrics.
- **Pick the raw tables instead of extracting them.** Under **Warehouse →
  Raw data**, available on every paid plan, choose the source tables
  SourceMedium delivers. On Pro they land in `sm_sources` (finance and
  payroll tables in `sm_restricted`). The table limit, shown on the page, is
  20 unless SourceMedium has raised it. Each raw table is copied in full on
  every refresh, so the number is limited. Tables refresh after SourceMedium's reporting
  builds, at least twice a day, every day, and SourceMedium replaces each
  one on refresh, so build on them in your own datasets.
  [Raw data guide](https://docs.sourcemedium.com/data-activation/managed-data-warehouse/raw-data)
- **Build only the gap.** A bespoke extract is for a source SourceMedium does
  not list, or for fields, grain or account scope its tables lack. A
  customer can also ask SourceMedium for a custom integration with the
  request checklist on the integrations page.
- **SourceMedium's own tables in the customer's BigQuery are Destinations,
  not a pipeline.** See section 3.

## 2. The boundary

- **Read** from SourceMedium datasets. **Write** only to your own. Never
  create, modify, or delete tables in a SourceMedium dataset; they are built
  and published by SourceMedium jobs, and your writes will be overwritten or
  break their contracts.
- Bespoke pipelines need a dedicated warehouse (SourceMedium Pro or
  Enterprise): your own Google identities read SourceMedium's datasets and
  write to datasets you own:
  - SourceMedium's datasets are `sm_transformed_v2`, `sm_metadata`,
    `sm_views`, `sm_experimental`, `sm_utils`, `sm_sources`, and
    `sm_restricted` (finance and payroll, section 4), in the tenant's own
    project.
  - Your tables go in new datasets in that project (SourceMedium workspace
    editors and admins can create them), or in another project you own in the
    same region (US).
  - Foundation plans live in SourceMedium's shared project
    (`sourcemedium-bi`, `<tenant>_sm_*` datasets), where every role has
    query-only access and no one can create datasets, so there is no
    pipeline to build there.

- `sm_experimental` tables can change schema without a deprecation window.
  Ask your SourceMedium team before building a pipeline on them, and pin the
  columns you read with a check that fails loudly when they move.
- Resolve dataset names from the live warehouse per project, never from
  memory: the SourceMedium MCP's `get_data_context` lists them, and so does the
  `sm-bigquery-analyst` doctor script. Pass them to the pipeline as parameters.
- Before the first write, list what already exists with
  `INFORMATION_SCHEMA.SCHEMATA` and `INFORMATION_SCHEMA.TABLES` and confirm the
  destination is yours. On a dedicated warehouse,
  `<sm_metadata>.dim_tenant_custom_objects` adds which objects were used in the
  last 180 days and whether each is `sm_owned` or `tenant_owned`; it is a usage
  inventory, so an unused dataset will not appear in it.
- Name your datasets so no one has to guess which is which (`loyalty_raw`,
  not `sm_loyalty`). Never start a dataset name with `sm_`, `smdelivery_`, or
  `_`: SourceMedium treats those as its own, and the SourceMedium MCP will not
  expose them to the customer's AI tools. Customer datasets with ordinary names
  on a dedicated warehouse are reachable through the MCP's `run_bigquery_sql`
  for direct workspace members, within each member's data access: a member
  limited to selected brands cannot run custom SQL, and section 4 covers
  finance and payroll.
- If the `sm-bigquery-analyst` skill is installed, use it for warehouse
  discovery and access verification.

## 3. Pipelines beside Destinations copies

On Pro and Enterprise, a workspace Admin can open **Warehouse →
Destinations** to have SourceMedium copy every standard table it delivers
into a Google Cloud project the customer owns, with the same dataset and
table names. The SourceMedium warehouse stays as it is. Setup is one grant,
**BigQuery User** on the project, for a delivery account SourceMedium
creates for the workspace. If the tab is missing, the customer asks
SourceMedium support to turn it on.
[Destinations guide](https://docs.sourcemedium.com/data-activation/managed-data-warehouse/destinations)

- **What arrives:** `sm_transformed_v2`, `sm_metadata`, `sm_sources` (the
  selected raw tables) and `sm_views`, plus `sm_restricted` only if an Admin
  chooses to copy finance and payroll data. `sm_experimental` and
  SourceMedium's delivery log are not copied.
- **SourceMedium owns the delivered datasets.** Each copy makes a delivered
  table match SourceMedium's, schema changes included, without approval: a
  removed or retyped column, a new required column, and a partitioning or
  clustering change all apply with the next copy. Anything added to a
  delivered table (columns, row access policies, column policy tags, table
  permissions) is removed by the next copy. An existing table or view with a
  delivery name stops that table's copy.
- **So a pipeline in that project:**
  - writes only to its own datasets, never into a delivered one, and its
    runtime identity needs read on the delivered datasets, not write;
  - keeps transformations, access policies and custom tables in separate
    datasets, created in the destination's location so queries can join them;
  - reads delivered tables through views it can update when SourceMedium
    changes a schema.
- **Copies lag the SourceMedium warehouse.** Each table is copied again after
  it changes there. A paused or failing destination can keep earlier data
  indefinitely, and a partitioning or clustering change recreates the table,
  which can be absent or empty until the replacement succeeds. Treat a
  missing or empty delivered table as a failed input, not zero rows, and
  check its status on the Destinations page.
- A pipeline that only copies SourceMedium's tables into the customer's
  project duplicates Destinations. Recommend Destinations instead, and build
  only what it does not cover.

## 4. Finance and payroll data (`sm_restricted`)

- QuickBooks Online, Wave, Bill.com, Brex, Rippling and Gusto are finance and
  payroll connectors. Their raw tables land in `sm_restricted` on Pro, not
  `sm_sources` (on Foundation, in the workspace's restricted dataset in the
  shared project). Admins can always read them. Other teammates can read
  them only when an Admin allows **Finance and payroll data** for them
  (**Team**, then **Data access** on the teammate's row). The setting covers
  their own BigQuery access and their AI agents.
  [Member data access](https://docs.sourcemedium.com/ai-analyst/member-data-access)
- In a Destinations project, `sm_restricted` is copied only when an Admin
  turns it on. There, anyone with project-wide BigQuery read can read it, and
  each copy removes table-level access, so protection belongs on the
  dataset, not its tables.
- **Build on it with views, not tables.** Everyone in the workspace can read every
  other dataset in the warehouse project, and so can its keys. A table made from
  `sm_restricted` would show finance and payroll data to all of them. A view does
  not: BigQuery checks each reader against `sm_restricted`, and refuses anyone who
  is not allowed.
- If it must be a table, put it in a Google Cloud project the brand controls, with
  only the same people able to read it.
- **No warehouse key can read `sm_restricted`**, and neither can an account under
  **Team → Outside access**. A scheduled query runs as the person who made it, so an
  allowed person makes it.
- Say beside the code why it reads this data. Sending it out of the warehouse needs
  the same yes as personal data.
- Teammates who are not allowed finance and payroll data keep everything else
  their brand choice gives them, including custom tables and notes: only
  `sm_restricted` stays out of their reach. A partner agency's agents never
  read finance or payroll data, raw connector tables, or customer datasets.

## 5. Join keys and validity

- Join orders on the source platform's ids: `sm_store_id`, `source_system`,
  and `order_id` (`order_name` and `order_number` sit alongside it on
  `obt_orders`). `order_id` is unique only within a store and source system,
  so a join on `order_id` alone can match another platform's order.
- **`sm_order_key` is SourceMedium's own surrogate**: a hash of those three
  columns. It is the table's primary key and what you group by inside the
  warehouse, but your source system never saw it, so it is not the join key
  from outside. Use it only for tables derived from SourceMedium's.
- Customers: `sm_store_id`, `source_system`, `customer_id`. Guest checkouts
  have no `customer_id`. For email matching, `obt_customers.customer_email_hashed`
  is `TO_BASE64(SHA256(LOWER(TRIM(email))))`: base64, not hex.
- Confirm exact column names with `INFORMATION_SCHEMA.COLUMNS` before
  encoding any of them.
- Confirm the key's cardinality on your side first: joining a fan-out table
  to order revenue silently multiplies it. Pre-aggregate your side unless the
  join key is provably 1:1.
- For order analyses, filter `is_order_sm_valid = TRUE`; without it your
  totals will not reconcile to any SourceMedium surface. It also drops fully
  refunded orders and channels that do not count, which matters when your side
  carries those orders. The
  [definition](https://docs.sourcemedium.com/help-center/core-concepts/data-definitions/is-order-sm-valid)
  has the current channels. Do not copy the list into a model.
- Use `order_net_revenue` for revenue unless the metric contract says
  otherwise, and prefer `*_local_datetime` columns for date logic so your
  day boundaries match SourceMedium reporting.

## 6. Metrics stay canonical

- SourceMedium metrics are the source of truth unless the brand
  explicitly defines a custom metric from customer-owned data, and then the
  custom metric gets a different name, never a shadowed one.
- Resolve metric names through `dim_semantic_metric_catalog` rather than
  guessing columns. Its `calculation` column is documentation, not runnable
  SQL: apply the metric's `filter_condition` (written in the customer tables'
  column names), rebuild ratios from
  `dependent_metrics`, and aggregate each side before dividing.
- Enumerated values (channel, platform, status) are discovered with
  `SELECT DISTINCT` first, then matched exactly. Never encode a guessed
  category string into a join or filter.

## 7. Freshness expectations

- SourceMedium tables refresh on SourceMedium's schedule, not yours. Gate on
  evidence, never on the clock:
  - `<sm_metadata>.obt_data_movement_job_logs_v1` records each publish attempt
    per table (`requested_model_name`, `status`, `dry_run`, `rows_written`,
    `created_at`). For each SourceMedium table you depend on, require its
    latest row with `status = 'success'` and `dry_run = FALSE` to fall inside
    your expected window. There is no single "publish complete" row, and a
    no-op refresh is still logged as a success.
  - `table_last_data_date` in `dim_data_dictionary` says how recent the data
    itself is.
- A pipeline that reads Destinations copies gates on the copied tables
  themselves (their newest business date and when they last changed),
  because a copy lands after SourceMedium's publish and can stall while the
  destination is paused or failing (section 3).
- If your pipeline must run before SourceMedium's daily publish, build
  against yesterday's closed data explicitly and say so. Depending on
  same-day SourceMedium partitions is depending on a schedule you don't own.
- Your pipeline's own freshness checks (`LOAD_OUTSIDE_DATA.md`)
  cover your tables; SourceMedium freshness is an input fact, not your
  failure. When a join produces short totals, check SourceMedium's freshness
  before debugging your extract.
