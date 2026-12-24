---
name: sm-pipeline-builder
description: >
  Use this skill to build something lasting in BigQuery next to SourceMedium's
  data: save a proven query as a view or table, schedule a query, write dbt or
  Dataform models, join the brand's own tables into a reusable mart, load an
  outside source SourceMedium does not connect, backfill or repair a
  brand-owned table, or publish those tables to another system. It is the only
  SourceMedium skill that writes, always to datasets the brand owns. It first
  checks whether SourceMedium already covers the need (a metric, a report table,
  a connector, a raw table, or Destinations). Needs Pro or Enterprise, and an
  Editor or Admin role. Do not use it for questions or one-off analysis (use
  sm-bigquery-analyst), dashboards (use sm-dashboard-builder), or problems in
  SourceMedium's own connectors and tables (contact SourceMedium support).
license: Apache-2.0
metadata:
  author: sourcemedium
  version: "2.2"
  short-description: "Turn proven queries into views, tables, and pipelines."
  requirements: "SourceMedium Pro or Enterprise with an Editor or Admin role, gcloud and bq signed in with the person's own Google account, and the SourceMedium MCP server for discovery and checks. A script that loads outside data also needs somewhere of the brand's own to run, and a Read and write key from an Admin."
---

# SourceMedium Pipeline Builder

Help someone make a result permanent: a definition everyone shares, a table a
dashboard can rely on, a source SourceMedium does not cover. Building is the one
job that needs direct BigQuery. The SourceMedium MCP reads. This skill writes.

## 1. Check it needs building

| If the need is | Then |
|---|---|
| A SourceMedium metric, or a table that already exists | Use it. Search the catalog with `search_data_catalog` first |
| A different calculation for a SourceMedium metric, or a new workspace metric | Draft it with `draft_metric_definition` so dashboards, Insights, and `query_metrics` share one definition once an Admin publishes it. Preview it with `draft_id` in `query_metrics` |
| A shared rule, such as "wholesale never counts" | Save an AI instruction. A sentence is easier to keep right than a table. It guides agents and does not change a SourceMedium metric |
| Raw records from a source SourceMedium connects | Select the table under **Warehouse → Raw data**. An Admin or Editor's agent can add it with `add_raw_tables` |
| SourceMedium's own tables in a project the brand owns | **Warehouse → Destinations** |
| The same heavy query in several places, a join to the brand's own data, or a model other things depend on | Build on top: section 3 |
| Data from a source SourceMedium does not connect | Load it: section 4 |

Saving an instruction or adding a raw table changes a setting the whole team shares, so
show the change and get a yes first.
`save_ai_instruction` **replaces the whole text**: read the current one, merge the
new rule in, and show the full result. Choosing the first raw table from a source can
pause collection of its other tables: check `search_data_catalog` with `raw_source`,
and name them before asking.

## 2. Check they can build

- **Plan**: `get_data_context` names the project. `sourcemedium-bi` means
  Foundation, where nobody can create anything. Say so, and stop at the options
  above.
- **Role**: building needs Editor or Admin. A Viewer asks an Admin.
- **Sign-in**: `gcloud auth list` shows the workspace email.
- **Where**: a dataset the brand owns, in the warehouse project and region (US).
  Use an existing one, or agree a name. Never start it with `sm_`, `smdelivery_`,
  or `_`: those belong to SourceMedium, and agents will not see it.

## 3. Build on top of warehouse data

Read `references/BUILD_ON_TOP.md`. In short:

1. **Prove** the query, through the MCP when it can run it. It ties to a
   `query_metrics` total, or to a figure the person trusts.
2. **Pick the lightest form**: a view, then a scheduled table, then a dbt project.
   Dataform needs setup by SourceMedium first.
3. **Show it before creating it**: the statement, the target, the bytes, and
   what it replaces. Create it after a yes.
4. **Test it**: the key is unique, and the total still ties.
5. **Schedule it behind a freshness check**, not only a clock, and turn on failure emails.
6. **Teach it**: describe the columns, and save an AI instruction so every
   teammate's agent finds and uses it correctly.

## 4. Load outside data

Read `references/LOAD_OUTSIDE_DATA.md`. In short:

1. **Settle where it runs, first.** The data lands in BigQuery, but the code cannot run in the
   SourceMedium warehouse project: Cloud Run and similar services are off there. Ask what they
   already run jobs on. Show the options that fit, say which you would pick and why, and let
   them choose:
   - BigQuery itself, for Google Sheets and files in cloud storage
   - a loading tool they pay for
   - a scheduled job in their code host
   - a scheduler or cloud they already run
2. **Get it access.** An Admin creates a **Read and write** key in **Dashboards**. It goes
   straight into that place's secret store, never into chat.
3. **Look at the source** with a few real requests: IDs, late changes, paging, limits.
4. **Load it raw.** `assets/load_source.py` is a working loader. Change its settings and one
   function.
5. **One month first.** Match it with the source's own totals, then load the rest.
6. **Give it real columns** in a view, then build on it with section 3.
7. **Make sure someone hears** when it fails, and when it stops running.

## Rules for everything this skill writes

1. **Only write to the brand's own datasets.** Never to a dataset SourceMedium
   manages (`sm_*`, `<tenant>_sm_*`, `smdelivery_*`, `_*`), or to one Destinations
   delivers. SourceMedium replaces those tables, and additions vanish.
2. **Confirm the target.** Name the project and dataset from the resolved
   context before the first write. If they differ from what was agreed, stop.
3. **Ask before replacing or deleting.** `CREATE OR REPLACE`, `TRUNCATE`,
   `WRITE_TRUNCATE`, `bq load --replace`, `DELETE`, and `DROP` all destroy what
   was there. Say what is lost and how to get it back.
4. **Look before you replace.** List what already exists at the target. If this
   skill did not create it, find its owner.
5. **Keep definitions traceable.** A SourceMedium metric keeps its name only
   while it matches SourceMedium's. Anything else gets its own name.
6. **Cap the cost.** Dry-run first, set a maximum on bytes billed, and prove one
   small window before a long one.
7. **Protect finance and payroll.** `sm_restricted` is limited to people an Admin
   allows, but the whole team can read every other dataset. Build on it with a view, which
   still checks each reader. Never copy it into a table there.
8. **Keep secrets and personal data out.** Refer to secrets by name. Copy
   personal columns only when the purpose needs them.
9. **Report only what you checked.** A successful job is not proof the rows are
   right. Read the table back.

## Return

What was created and where, the statement or code, where it runs and on what schedule, who
hears if it fails, the checks and their results, the AI instruction saved, and how to undo it.

## References

- `references/BUILD_ON_TOP.md`: views, scheduled tables, dbt and Dataform,
  freshness, tests, and definitions that change.
- `references/LOAD_OUTSIDE_DATA.md`: where a load can run, access, the loader, history,
  checks, and sending data out.
- `references/SM_INTEGRATION.md`: SourceMedium's datasets, native options,
  Destinations, restricted data, join keys, and freshness.
