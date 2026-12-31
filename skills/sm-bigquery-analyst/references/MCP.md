# Working Through the SourceMedium MCP

What to know beyond the tools' own descriptions. The connection's tool list is
the authority on what it can do.
[MCP tool reference](https://docs.sourcemedium.com/ai-analyst/mcp-tools) covers
each tool, [limits](https://docs.sourcemedium.com/ai-analyst/connect-an-ai-assistant#limits)
gives the current numbers, and
[troubleshooting](https://docs.sourcemedium.com/ai-analyst/mcp-troubleshooting)
covers each error. `search_docs` searches all of them.

A session keeps the tool list it started with. If a tool named here is missing,
start a new session before working around it.

## Contents

- [Warehouse or live provider](#warehouse-or-live-provider)
- [Dates](#dates)
- [Slow queries and files](#slow-queries-and-files)
- [Today and by the hour](#today-and-by-the-hour)
- [The brand's own tables](#the-brands-own-tables)
- [Changes to the workspace](#changes-to-the-workspace)
- [Who can read what](#who-can-read-what)
- [Refusals worth a decision](#refusals-worth-a-decision)

## Warehouse or live provider

| Question | Use |
|---|---|
| A SourceMedium metric, or anything that must match a SourceMedium dashboard | `query_metrics`, then SQL |
| Stock by location, a price, a tag, or one order's tracking, as of now | The Shopify tools |
| The figure Shopify's own report shows | `run_shopifyql_report` |
| A Meta campaign's live settings or insights | `meta_ads_query` |

Shopify and Meta count by their own definitions. Label those numbers as theirs,
and explain the definition before comparing them with SourceMedium's. To settle
a difference order by order, use `sm-data-validation`.

ShopifyQL is throttled by Shopify. Run one report at a time, and wait when it
asks you to. Parallel calls fail each other.

## Dates

For a range that ends now, give `query_metrics` `last` instead of `start_date` and
`end_date`: `{"count": 30, "unit": "day"}`, or `week` or `month`. SourceMedium dates it in
the store's time zone and ends with the last complete period. `"include_current": true`
adds today, or the week or month so far. Quote the `start_date` and `end_date` in the
result: when the newest dates have not settled, it covers the latest settled ones and says
so in `warnings`. Two metrics can settle on different days, so before dividing one call
by another, check that their dates match.

To compare with the period before:

- **A full week or month**: ask for two in one call, `"last": {"count": 2, "unit": "week"}`
  with `"grain": "week"`. Each row is right on its own.
- **Month to date, or a trailing 30 days**: search the catalog for a ready-made metric
  (`mom`, `yoy`, `mtd`, `trailing`).
- **Any other length**: two calls at `"grain": "total"`. The second uses `start_date` and
  `end_date`, for the same number of days, ending the day before the first one starts.

Do not add up daily rows to get either side. Rates and customer counts come out wrong.

## Slow queries and files

`run_bigquery_sql` waits for rows and suits ordinary questions. Use
`start_query` for a query that times out, or when the person wants a file:

- Send a new UUID as `idempotency_key` for each query. Reuse a key only to retry
  the identical SQL when no `task_id` came back. The same key always returns the
  same job, so a corrected query needs a new one.
- With a `task_id`, call `get_query_result`. Wait `poll_after_seconds` between
  checks, and stop at a final status. Do not send the SQL again: the result is
  reusable for an hour and is not billed twice.
- `delivery: "download"` returns a CSV link, for direct workspace Admins. If a
  result is already back, `get_query_result` can offer the file without another
  run. Anyone else gets a large file from direct BigQuery (`DIRECT_BIGQUERY.md`).
- `cancel_query` stops a query nobody needs any more.

More rows inline: follow `next_cursor`, only when every row is needed. A query
the reader will summarize anyway should be aggregated instead.

A connection from before `start_query` takes the same `execution` and `delivery`
options on `run_bigquery_sql`.

TIMESTAMP values come back as epoch seconds. Format them in SQL when a person
will read them: `FORMAT_TIMESTAMP('%F %T', created_at, '<time zone>')`.

## Today and by the hour

`query_metrics` answers today, and `grain: "hour"`, from Live data where the
store has it. A metric's catalog entry lists the grains it supports. These
values are provisional, today is partial until it ends, and `live_not_ready`
says what is still arriving. NULL there means unknown, not zero. Hours exist
only for days that have not settled, usually just today, so an earlier day has
none to compare with. Call today "so far", and never set it against a full day.

## The brand's own tables

On Pro and Enterprise, a direct workspace member's agent reads the brand's own
datasets in the dedicated project. A new dataset is reachable within about 15
minutes. Selected raw tables are readable on every paid plan once delivered.

- Find a table by part of its name with `search_data_catalog`. It is listed
  under `coverage.uncatalogued`, which only means SourceMedium has no definition
  for it.
- Describe it as `dataset.table` before writing SQL.
- When one of these tables answers better than SourceMedium's, use it and say
  so. `usage.query_jobs_180d` hints at which copy the team really uses.
- A date-sharded family appears as `prefix_*`. Query it with a bounded
  `_TABLE_SUFFIX` range.
- `queryable: false` means documented but not delivered here. Never query it.

`references/CUSTOM_DATA.md` covers joining these tables safely.

## Changes to the workspace

A few tools change shared settings or draft workspace changes. Use them only
when the person asks, show what will change, and get a yes first. Most need a
direct Admin or Editor with access to the whole workspace.

- **`draft_metric_definition`** drafts a change to how the team calculates a
  metric, or a new `workspace_*` metric. Any direct member with access to every
  brand can ask for one. No number changes until an Admin publishes it.
  - Run `query_metrics` for the metric first. `catalog_filters` shows what it
    leaves out today.
  - Draft orders and net revenue together when a filter applies to both.
    Otherwise average order value compares two different sets of orders.
  - Where a metric has a `_summary` name, draft that one. Reports show it.
  - Run `query_metrics` for the same dates with and without the `draft_id`.
  - Tell the person both numbers, what else would move (`next_step` lists it),
    and the review link. You cannot publish it for them.
- **`save_ai_instruction`** stores guidance every teammate's agent then reads:
  one for the workspace, one for each table. It **replaces the whole text**. Read
  the current one first (`get_data_context` or a table description), merge the
  new rule into it, and show the full result. Good instructions state a fact an
  agent cannot see: what a row is, what to exclude, which table wins, which
  metric the team means by a word. Leave out secrets, and leave out numbers that
  will age. It guides agents. It does not change what `query_metrics` or a dashboard
  counts, so say that too.
- **`add_raw_tables`** selects source tables for delivery. Check
  `search_data_catalog` with `raw_source` first. Choosing the first table from a
  source can pause collection of its other tables, so name them before asking.
- **`create_scheduled_report`** and **`create_metric_alert`** email only the person who
  asked, so a clear request is enough. **`prepare_briefing`** returns a link, and a
  person creates it. **`update_insight`** changes one that nobody else receives. See
  `references/RECURRING_JOBS.md` for which to choose.
- **`prepare_invitation`** returns a link. A person sends the invitation.
- **`get_app`** finds the hosted Reporting App and checks private drafts. Prefer
  **`get_git_access`** with a trusted terminal. In chat, a connection that allows
  writes can use **`read_app`** to inspect the draft and **`submit_changes`** to
  save related edits together against that revision. Show the person any approval
  link and wait. Stop if the draft moved. Check the saved commit and each changed
  report with `get_app` before sharing the preview and review links. A person can
  publish from the review link. Use **`publish_app`** only for an explicit publish
  or undo request after the person enables team publishing for this client.

`navigate_workspace` finds the link to any workspace page. `get_mcp_usage` and
`get_workspace_activity` show past calls and setting changes.

## Who can read what

| Person | Custom SQL | Raw tables | Finance and payroll tables |
|---|---|---|---|
| Admin | Yes | Yes | Yes |
| Teammate with all brands | Yes | Yes | If an Admin allows it |
| Teammate with selected brands | No | No | No |
| Agency partner | Yes, SourceMedium tables only | No | No |
| Agency partner limited to some stores | No | No | No |

People without custom SQL still get metrics, the catalog, and live Shopify and
Meta for their stores. Answer with `query_metrics`, and say what it cannot
cover. Admins change this under Team → Data access.

## Refusals worth a decision

| Result | Do |
|---|---|
| `query_metrics` cannot combine the tables | Drop a `group_by` or filter column that one table lacks, or use `day` grain instead of `hour`. If it still refuses, call it for each side and divide, as `SKILL.md`, section 3, describes |
| `QUERY_SCOPE_DENIED` | Check the table is one the catalog lists, then the person's access above. Do not look for a way around it |
| `QUERY_TOO_EXPENSIVE` | Filter the partition field, select fewer columns, or aggregate. Direct BigQuery only if the read is needed in full |
| `QUERY_TIMEOUT` | Narrow it, or send it once with `start_query`. The same call times out again |
| `RATE_LIMITED`, `PROVIDER_RATE_LIMITED` | Wait the time given. Retry once, not in parallel |
| `SOURCE_UNAVAILABLE`, `REAUTH_REQUIRED` | The person connects or reconnects the source. Warehouse questions still work |
