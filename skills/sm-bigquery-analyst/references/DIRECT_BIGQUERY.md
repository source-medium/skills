# Direct BigQuery

Use this when the MCP cannot do the job (`SKILL.md`, section 2), or when the
person would rather not connect it. Direct access is the person's own Google
account querying the warehouse with `gcloud` and `bq`.

Without the MCP you also lose its safety net: SourceMedium's metric compiler,
the team's notes, and per-brand limits. Read metric definitions from the catalog
table yourself, and keep a bytes cap on every query.

## Set up

1. Install the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install).
   It includes `bq`.
2. Sign in with the Google account that matches the person's SourceMedium
   workspace email: `gcloud auth login`. Client libraries and notebooks also
   need `gcloud auth application-default login`.
3. Run the doctor from this skill's directory. It checks each step and prints
   the dataset names to use:

```bash
python scripts/sm_bq_doctor.py --project <project>
```

`get_data_context` gives the project id. Without the MCP, it is
`sourcemedium-bi` on Foundation, and on Pro the project shown under
**Warehouse** in the workspace. Never infer it from the brand's name.

## Names on each plan

| | Pro and Enterprise | Foundation |
|---|---|---|
| Project | The brand's own project | `sourcemedium-bi`, shared |
| Datasets | `sm_transformed_v2`, `sm_metadata`, `sm_experimental`, `sm_views`, `sm_utils`, `sm_sources`, `sm_restricted` | The same names behind a tenant prefix, such as `<tenant>_sm_transformed_v2`. `sm_utils` has no prefix |
| The person can | Read. Editors and Admins also build in datasets of their own | Read only, for every role |
| The brand's own tables | In the same project | None. Combine results outside the warehouse, and say so |

Examples in these skills write `` `<project>.<sm_transformed_v2>.obt_orders` ``.
Replace both parts with the resolved names. On Foundation, pass
`--project sourcemedium-bi`, and add `--tenant <tenant>` if the doctor cannot
tell which datasets are theirs.

`sm_metadata` is the map:

- `dim_data_dictionary`: tables, columns, descriptions, freshness, and observed
  values. It has one row per column and store, so group it to get tables.
- `dim_semantic_metric_catalog`: every metric's definition.
- `obt_data_movement_job_logs_v1`: when each table last published.

## The scripts

Each uses the person's own sign-in, caps the bytes billed, and says when a
result is cut off. If the agent cannot run them, do the same checks with `bq`.

```bash
# What exists, and what a metric means
python scripts/sm_bq_discover.py --project <project> --tables
python scripts/sm_bq_discover.py --project <project> --metrics --metric-search revenue

# Real values before writing a filter
python scripts/sm_bq_discover.py --project <project> \
  --categorical "<sm_transformed_v2>.obt_orders.sm_channel" \
  --days 90 --date-column order_processed_at_local_datetime

# One SELECT: dry run first, then run under the cap
python scripts/sm_bq_query.py --project <project> --dry-run --sql "<sql>"
python scripts/sm_bq_query.py --project <project> --sql "<sql>" --format csv --max-rows 50000
```

`sm_bq_query.py` prints rows to stdout and a receipt to stderr. It exits 3 for
SQL that is not a plain SELECT, 4 when the dry run fails, 5 over the bytes cap,
6 when the query fails, and 7 when there were more rows than `--max-rows`. An
exit 7 result is partial.

The default cap is 1 GiB. Raise `--maximum-bytes-billed` only after filtering the
partition field and dropping unused columns, and tell the person the new size.

## When a job has nobody to sign in

A person's sign-in stops working when they leave or their session ends. For a
server or a scheduler, an Editor or Admin creates a read-only key in the
workspace under **Dashboards → Run it yourself**, on any plan. Keep it in the
scheduler's secret store. Never paste it into a prompt, a repository, or a
script. On Pro and Enterprise an Admin can instead add an existing service
account under **Team → Outside access**.

## When access fails

Direct access comes from membership in the SourceMedium workspace. The brand's
own Google Cloud admin cannot grant it.

| What happened | Check |
|---|---|
| `bigquery.jobs.create` denied | `gcloud auth list` shows the workspace email. On Foundation the job must run in `sourcemedium-bi`. A new member waits a few minutes after accepting the invitation |
| Dataset not found, or `tables.getData` denied | The dataset name is the resolved one, prefix included. A dataset you did not resolve is not theirs |
| Table not found | It may be a Pro table on Foundation. The catalog's `queryable` flag says so |
| `sm_restricted` denied | Finance and payroll tables need an Admin, or an Admin's grant under Team → Data access |
| Agency access | Agencies use the MCP. They get no direct access |

If none of that fits, use `assets/BIGQUERY_ACCESS_REQUEST_TEMPLATE.md` to ask for
the right thing, with the doctor's output and the exact error.

## A copy in the brand's own project

On Pro and Enterprise an Admin can have SourceMedium copy its tables to a
BigQuery project the brand owns, under **Warehouse → Destinations**. Dataset and
table names stay the same, so only the project changes. Copies arrive after the
original updates, and the MCP keeps reading the original.
