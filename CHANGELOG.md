# Changelog

## January 2, 2027

- **`sm-bigquery-analyst` 3.10, `sm-dashboard-builder` 2.12.** CAC is now the number on
  your dashboards, `customer_acquisition_cost_summary`. The older
  `customer_acquisition_cost` leaves out orders refunded in full later, so it can read
  higher. The agent uses it only for a split the dashboard number does not have.

## January 1, 2027

- **`sm-bigquery-analyst` 3.9.** Notes that `obt_shipments` also covers ShipHero
  parcels (`source_system = 'shiphero'`) for stores without Shopify orders, without
  carrier transit or delivery times.

## December 31, 2026

- **`sm-bigquery-analyst` 3.8, `sm-dashboard-builder` 2.11.** Ask for a report every
  Monday, or an email when a metric drops, and the agent sets it up in SourceMedium
  instead of sending you to the app. Only you are emailed until someone adds others. For
  an AI briefing, it fills in the form and you create it. Works once your connection lists
  the new tools.

## December 30, 2026

- **`sm-data-validation` 0.5.** Explains the difference from Shopify when a shopper adds
  money on a Loop exchange: SourceMedium counts it on the original purchase.
- **`sm-bigquery-analyst` 3.7, `sm-dashboard-builder` 2.10.** Say why a total broken down by
  an order's details can add up to less than the number on your dashboards: sales reported
  without an order have no such details. A few orders also count on another day.
- **`sm-bigquery-analyst` 3.5, `sm-dashboard-builder` 2.8.** `aov` and `mer` now mean the
  number on your dashboards. Orders, revenue, discounts, refunds, and AOV can be broken down
  by an order's details, such as country or discount code, and still match them.

## December 29, 2026

- **`sm-bigquery-analyst` 3.4.** Ask for a change to several metrics at once, such as
  orders and net revenue without subscription orders. The agent shows the numbers before
  and after, tells you which other metrics would move, and gives you one link for an
  Admin to publish.

## December 28, 2026

- **`sm-dashboard-builder` 2.7.** Connect an app on Cloudflare Workers without a key. A new
  script finds the Worker and opens SourceMedium, and someone on the team chooses
  **Allow**. The guide for adding charts to an app you already have now also covers
  copying a whole report from SourceMedium's template.
- **`sm-bigquery-analyst` 3.3, `sm-dashboard-builder` 2.6.** Edit a private
  Reporting App draft in chat when your connection allows writes and offers
  `read_app` and `submit_changes`. Check the saved version before sharing it.
- **`sm-dashboard-builder` 2.5.** Add charts to an app you already have. The new guide
  covers who may see them, how to turn a `query_metrics` result into a query your server
  can repeat, and how the server signs in, with or without a key.

## December 25, 2026

- **`sm-dashboard-builder` 2.4.** Continue a checked draft in another coding agent
  and see follow-up edits in the private editor before review.

## December 24, 2026

- **`sm-dashboard-builder` 2.3.** Review template changes on a private draft, keep
  earlier decisions and wait for approval before publishing.

- **`sm-bigquery-analyst` 3.2, `sm-dashboard-builder` 2.2.** CAC is now one
  `query_metrics` call, `customer_acquisition_cost`, and so is any other metric
  that spans tables. The skills split a metric into parts only when the call is
  refused. With `publish_app`, an agent can publish a dashboard change, on your
  explicit instruction and once you have enabled team publishing for it. Cohort
  LTV reads every published sales channel, not only two.
- **TikTok GMV Max, in those two and `sm-data-validation` 0.4.** The skills no
  longer leave all GMV Max spend out of CPC, CTR, and CPM. Only spend with no
  reported clicks or impressions, such as LIVE GMV Max, stays out.

## December 23, 2026

- **`sm-bigquery-analyst` 3.1, `sm-dashboard-builder` 2.1, `sm-pipeline-builder` 2.2.**
  Documented `average_order_value_net_summary` versus `average_order_value_net`,
  added guidance for `draft_metric_definition`, `draft_id`,
  `get_app`, and `get_git_access`, and updated `assets/load_source.py` to handle
  a missing dataset cleanly during `--dry-run`.
- **`sm-pipeline-builder` 2.1.** The example loader now stops on an empty
  replacement report even with `ALLOW_EMPTY` enabled. It keeps existing rows
  until you can verify the source.

## December 22, 2026: MCP first

The skills now read through the SourceMedium MCP by default and use direct
BigQuery for building, and for the few reads the MCP does not cover. They are also
much shorter: facts the live catalog and docs own are no longer copied here.

**If you use CAC, MER, or new-customer SQL from an earlier version, replace it.**
Those examples typed out three sales channels. SourceMedium now counts Walmart,
Target, eBay, Etsy, and other marketplaces too, so the old SQL can report too few
new customers and a CAC that is too high.

**If you saved finance or payroll data as a table in your warehouse project, check it.**
Earlier versions suggested a dataset limited to the same people. Everyone in your
workspace can read every dataset there except `sm_restricted`, so use a view instead. It
still checks each reader.

- **Claude Code plugin.** `/plugin install sourcemedium --marketplace
  source-medium/skills` adds all four skills and the SourceMedium connection.
- **`sm-bigquery-analyst` 3.0.** Offers to connect the MCP when it is missing.
  Answers by anchoring on `query_metrics`, then drilling with SQL that must add up
  to it. CAC comes from two metric calls and a division, MER and blended ROAS from
  one, with the refund date each one uses. Example SQL now ends on the store's own
  yesterday, not the UTC date.
  Covers `start_query`, CSV downloads, results by hour, AI instructions, and raw
  tables. New guides for recurring reports and for direct BigQuery. The schema and
  troubleshooting files are gone: the catalog and docs cover them.
- **`sm-pipeline-builder` 2.0.** Now the one skill that writes, with a short path
  for the common job: prove a query, save it as a view or scheduled table, test
  it, and teach it to the team's agents. Refreshes wait for SourceMedium's data,
  check the new build before replacing the last good table, and email when they fail.
  Loading an outside source starts with where it will run, and lets you choose. A working
  loader replaces the written spec and its validator.
- **`sm-dashboard-builder` 2.0.** Now about the data behind a dashboard. A new guide gives the
  exact MCP call for each kind of chart, from headline numbers and comparisons to ads, MER,
  CAC, and today by the hour. It also says how to read the result: what cannot be added up,
  which percentages are already multiplied, and what a missing row means. A second guide
  covers any page that keeps reading SourceMedium: dates that move with `query_metrics`' new
  `last` input, whose access viewers read with, and a ready prompt for when the agent cannot
  build there itself. HTML is now for one-time snapshots.
- **License.** The skills are now under Apache 2.0.
- **`sm-data-validation` 0.3.** Works installed on its own, and is a quarter shorter.
  Errors that cancel out in the total are now `explained`, never `reconciled`, and
  orders found on one side only now count toward the difference in the raw-table SQL.
  Stores with currency conversion compare original amounts. Workspace Admins can
  download the SourceMedium side as one CSV.

## Before December 22, 2026

### Platform update, December 2026

All four skills follow the SourceMedium MCP and warehouse as of 2026-12-04.
Shared across them:

- A warehouse result through the MCP holds up to 5,000 rows and about 150 KB
  (was 500 rows and 256 KiB). A truncated `run_bigquery_sql` result pages with
  `next_cursor`, followed only when every row is needed.
- Eight fixed, read-only Shopify tools (`get_shopify_store`,
  `list_shopify_products`, `list_shopify_product_variants`,
  `list_shopify_collections`, `list_shopify_inventory_levels`,
  `list_shopify_orders`, `get_shopify_order`, `run_shopifyql_report`) replace
  `shopify_admin_graphql`. Their numbers follow Shopify's definitions, not
  SourceMedium's.
- Your own Google account reaches the warehouse on every plan, through
  workspace membership: read-only on your workspace's datasets in the shared
  project on Foundation, your dedicated project on Pro and Enterprise. Joins to
  your own warehouse tables and bespoke pipelines still need Pro.
- Teammates an Admin limits to selected brands, and store-scoped agency
  grants, get `QUERY_SCOPE_DENIED` from `run_bigquery_sql`; `query_metrics`
  still answers for their stores. Finance and payroll raw tables live in
  `sm_restricted`, for Admins and the teammates they allow.
- Looker Studio is called by its current name, Data Studio. No em dashes.

### `sm-bigquery-analyst` 2.1

- Lists every MCP tool, says when the live Shopify and Meta tools fit, and adds
  `references/MCP.md`: each tool, calling order, limits and paging, catalog
  coverage, organization notes, access scope, and error codes.
- Covers `context.human` organization notes, `queryable: false` tables,
  `request_id`, and what `get_account_health` reports. Selected raw tables are
  readable by name through the MCP on every paid plan.
- Documents the scripts on the shared layout (`--project sourcemedium-bi`,
  `--tenant`).
- Schema and semantics: `dim_stores`, `obt_reviews`, `rpt_ad_creative_assets`,
  purchase order lines, shipments, fulfillment and support backlogs, and return
  inspections; `is_order_sm_valid` edge cases and Amazon pending orders; refund
  dates and a refund rate that counts full refunds; how exchanges book;
  reporting versus order currency; `rpt_executive_summary_daily` channels and
  refund dates; Demand revenue and the `*_summary` sales-report metrics.
- New evals for live Shopify routing, ShopifyQL versus `query_metrics`,
  `next_cursor`, `QUERY_SCOPE_DENIED`, conflicting notes, refund dates, and
  inventory totals.

### `sm-dashboard-builder` 1.2

- Covers a live dashboard saved in Claude or ChatGPT, which refreshes through
  each viewer's own SourceMedium connection: charts use `query_metrics`
  whenever it can answer, so teammates limited to selected brands still get
  data; queries aggregate to the chart's grain; truncated charts are labeled;
  and the page never saves warehouse rows or a `next_cursor`. Claude's live
  sharing is flagged, because its viewers are not limited to what they could
  see themselves.
- Metabase and other BI tools that take a service account key connect with an
  app credential from Dashboards on Foundation or Pro.
- Metabase handoffs check SourceMedium's foundation dashboards first, and
  describe Metabase Dashboards (hosted for every active workspace, no API
  access for agents, asleep after two days unused) and your own Metabase with
  the public template.
- Adds fulfillment and support backlog tiles, the refund date basis of
  `rpt_executive_summary_daily` and `obt_orders`, and comparisons for a period
  still in progress.

### `sm-pipeline-builder` 1.2

- Checks for a native path before building: a source SourceMedium already
  connects is connected in the workspace and its tables picked under
  Warehouse > Raw data, and a customer who only wants SourceMedium's tables in
  their own BigQuery is sent to Warehouse > Destinations (Pro and Enterprise).
- Pipelines beside Destinations copies never write into the delivered `sm_*`
  datasets: SourceMedium replaces those tables, applies schema changes without
  approval and removes anything added. Custom tables go in separate datasets
  and read delivered tables through views; a missing or empty delivered table
  is a failed input.
- Finance and payroll tables in `sm_restricted` stay with Admins and the
  teammates they allow: a pipeline reads them only with a stated reason and
  writes derived tables only to a dataset restricted to the same readers.
- New evals for Destinations, native connectors, delivered datasets and
  restricted data.

### `sm-data-validation` 0.2

- Reads Shopify through the SourceMedium MCP on every plan, now the first
  acquisition vector: `run_shopifyql_report` runs the sales-by-order query on
  Shopify Analytics, paged with `LIMIT` and `OFFSET` and checked against the
  sales-by-day total. It needs the store's `read_reports` permission, which a
  store connected before November 2026 gains by reconnecting Shopify.
  `get_shopify_order` and `list_shopify_orders` explain residual orders. A
  refused Shopify tool is reported, with the other vectors offered.
- The SourceMedium extract follows `next_cursor` instead of pulling one day
  per page. Raw Shopify tables are a vector on every paid plan.
- The cause ladder follows SourceMedium's current definitions: refund dates
  (`fct_refunds_processed`, `rpt_executive_summary_daily`), exchanges that
  moved no money, kept refund amounts, split refunds, the `is_order_sm_valid`
  rules including cancelled orders that stay valid, `excluded` rows in the
  Executive Summary, reporting-currency labels, and Amazon discounts.

### `sm-bigquery-analyst`

- Discovery guidance follows the tools the connection lists: SourceMedium's
  catalog 2.0 describes tables with `search_data_catalog` and its `tables`
  argument, and a connection on the earlier catalog keeps `describe_table`
  and `describe_tables`.

### `sm-data-validation` 0.1

- Reconciles a SourceMedium number against the source platform's own
  records, order by order. Shopify is the fully specified source: three
  acquisition vectors (a raw table in a dedicated warehouse, an
  agent-driven browser export, a human-supplied CSV), Shopify Analytics
  semantics and ShopifyQL queries, and a cause ladder.
- Works on every plan: the SourceMedium side is pulled through the
  SourceMedium MCP, one day per `run_bigquery_sql` page with every page
  checked for truncation. Direct warehouse access (Pro) can run the same
  extract through `sm_bq_query.py`. Examples use lane-neutral names.
- A deterministic comparator matches orders by platform id, totals Shopify
  by each row's own day (the figure Shopify shows), pads the window one day
  each side, re-buckets days by store timezone, and attributes the whole
  net delta to named classes that sum to the headline. Refunds across the
  window edge are their own class; a refund one side has and the other
  lacks is timing only when SourceMedium carries it after the export ends,
  and is residual otherwise. Rows with no day are reported, not counted.
  The operator's quoted figures are compared with what the inputs
  reproduce.
- Fixtures cover a clean pair, a planted pair (timezone edge, invalid
  order, draft and POS channels, refund timing, missing order), an
  Orders-page export, and an edge pair (refund direction, refunds across
  both window edges, an undated row).

### Accuracy pass against the current platform

- `sm-bigquery-analyst` 2.0:
  - States what each plan can do. The SourceMedium MCP works on every plan and
    is used first. Direct warehouse access (`bq` with the user's own Google
    account) is part of Pro: the scripts, in-warehouse joins to the customer's
    own tables, `sm_sources`, and results beyond the MCP's limits.
  - Examples use lane-neutral names (`<project>.<sm_transformed_v2>`), so the
    same SQL runs through the MCP on the shared warehouse (`sourcemedium-bi`,
    `<tenant>_sm_*`) and on a dedicated one. The doctor resolves and prints the
    real names for direct access.
  - Says what to do when `query_metrics` refuses a metric: it compiles one
    table per call, so cross-table ratios such as CAC and MER fall back to SQL.
  - Fixes cohort LTV: sum, then divide, across channels and segments. It was
    `AVG(cumulative / cohort_size)`, which understated real cohorts by 11% to 15%.
  - New customers use `sm_valid_order_sequence`, not `order_sequence`.
  - Metric catalog guidance: `calculation` is not SQL, so apply
    `filter_condition` and aggregate before dividing. Discovery now returns the
    filter columns.
  - Corrects grains (`rpt_ad_performance_daily` is ad-level and not unique;
    `rpt_executive_summary_daily` is per store, channel, sub-channel and date),
    channel values and assignment, `order_total_revenue` (duties excluded), and
    string normalization scope.
  - Removes `obt_events`, which never existed. Fixes the `order_date` column in
    the custom-data join example. Order join keys now include `source_system`.
  - Documents the tables available only on the dedicated warehouse, plus
    `sm_views`, `sm_utils`, `sm_sources` and the newer metadata tables.
  - The access guide reflects how access works: SourceMedium workspace
    membership, not an IAM request to the customer's own admin.
  - `sm_bq_query.py` no longer truncates results at 100 rows silently. It
    returns up to `--max-rows` and exits 7 with status `truncated` when there
    are more. SELECT-only is enforced from BigQuery's own statement type, and
    keywords inside string literals no longer cause false rejections. The
    receipt lists referenced tables, and byte estimates parse "upper bound"
    dry-runs.
  - `sm_bq_discover.py` caps every query's bytes and reports truncation.
  - Documents what `is_order_sm_valid` really excludes: fully refunded orders,
    and every channel other than online_dtc, amazon, tiktok_shop, retail and
    wholesale. Also documents that guest checkouts are almost all
    `repeat_order`, that catalog `filter_condition` uses the customer tables'
    column names (`sm_valid_order_sequence`), and that two report tables publish
    `sm_channel` unnormalized.
  - `sm_bq_query.py` no longer rejects valid SQL whose comments contain a quote.
- `sm-dashboard-builder` 1.1: works on every plan through the MCP; BI-tool
  handoffs are marked as needing direct warehouse access. `--strict` now refuses unresolved placeholders,
  non-date freshness checks, and tiles marked `fail`. LTV, new-customer and
  cross-table ratio defaults are corrected, and templates use lane-neutral names.
- `sm-pipeline-builder` 1.1: states that it needs direct warehouse access
  (Pro). The validator rejects shared-warehouse
  SourceMedium datasets (`<tenant>_sm_*`), `smdelivery_*`, and the
  `sourcemedium-bi` project as destinations. Integration guidance covers where
  customer tables may live, order joins on `sm_store_id` + `source_system` +
  `order_id`, and gating on SourceMedium's publish log.
- QA:
  - `qa_sm_bigquery_skill.py` drops `--live-execute`, `--metadata-dataset` and
    `--transformed-dataset`: `--project` now always runs the bounded live
    checks, and `--tenant` selects a shared-warehouse tenant.
  - `scripts/qa_sql_examples.py` dry-runs and executes every shipped SQL
    example against a live warehouse and fails on unknown placeholders.
  - `just qa-live` runs it on both warehouse layouts.

### Earlier

- Expanded `sm-bigquery-analyst` with stronger SourceMedium metadata discovery,
  custom dataset support, semantic metric guidance, QA tooling, eval metadata,
  and OpenAI/Codex skill metadata.
- Added `sm-dashboard-builder` for correctness-first BI dashboard creation from
  SourceMedium BigQuery data and operator-owned warehouse tables.
- Added dashboard manifest validation, strict publish checks, HTML rendering,
  metric contract templates, Metabase handoff templates, and example dashboard
  manifests.
- Added package-level install, update, and QA guidance.
- Added `sm-pipeline-builder` for spec-first bespoke data pipelines that land
  in customer-owned BigQuery datasets alongside SourceMedium data, or publish
  customer-owned tables out of BigQuery into a system the operator owns.
  Ships incremental-load, BigQuery, data-quality, operations, and integration
  references plus a readiness checklist. The spec validator enforces the hard
  rules a spec can break on paper: writes into `sm_*` datasets, credential
  values carried instead of secret names, primary keys not derivable from the
  declared grain, and `append_restate` streams with no window column to make
  the fetch and delete windows identical. Malformed specs exit 2 with a
  message rather than a traceback.
