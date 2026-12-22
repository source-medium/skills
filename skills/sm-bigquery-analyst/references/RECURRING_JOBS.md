# Recurring Reports and Refreshes

Use this when an agent will read SourceMedium data on a schedule: a morning
brief, a weekly business review, a pacing check.

A scheduled job has nobody watching. It should run the same reads every time,
notice when the data is not ready, and say so instead of reporting a wrong
number.

## First, does it need an agent?

| The job | Better as |
|---|---|
| Shows the same charts each day | A dashboard (`sm-dashboard-builder`) |
| Sends the standard metrics to a team | A SourceMedium Insights report, set up in the workspace |
| Only moves or reshapes rows | A scheduled query (`sm-pipeline-builder`) |
| Reads numbers and explains them, or acts on them | An agent. Keep reading |

## Settle the reads once

Work the report out with the person first. Then save the exact calls in the
job's own instructions: metric names, dates as a rule (`last: {"count": 7, "unit":
"day"}` in `query_metrics`, `CURRENT_DATE('<store_timezone>')` in SQL), store filter,
grain, and any SQL word for word. Do not let the job work dates out from its own clock,
which is often UTC. A scheduled run executes
those. It does not search the catalog again and choose new tables,
which is how two mornings end up with two definitions.

## Check that the data has arrived

Ask before the first real read:

```sql
-- When each table the job reads was last published
SELECT
  requested_model_name AS table_name,
  FORMAT_TIMESTAMP('%F %T UTC', MAX(created_at)) AS last_published
FROM `<project>.<sm_metadata>.obt_data_movement_job_logs_v1`
WHERE requested_model_name IN ('obt_orders', 'rpt_ad_performance_daily')
  AND status = 'success'
  AND NOT dry_run
GROUP BY table_name
```

Each table should have published since the reporting day ended in the store's
time zone. If one has not, wait and check again, a set number of times. Then
either report through the last complete day and say which day that is, or stop
and say what is missing. `get_account_health` says whether a connection is broken
and who fixes it. For the brand's own tables, check their newest business date.

## Read once, not in pieces

- Ask for the whole answer in one aggregated query: several measures, one row
  per day and channel. Splitting a period into windows, or a metric into calls,
  multiplies the time and the chances to fail.
- Independent queries may run side by side. Shopify and Meta calls may not: run
  those one at a time.
- If a query is slow, use `start_query`. Give each query its own
  `idempotency_key`, and store the `task_id` so a restart reads the result
  instead of paying again. `workflow_id` (the same UUID for this job forever) and
  `run_id` (a new one each run) tie the calls together in the usage history.
- Retry once after a rate limit or a lost connection. Do not retry a denied,
  invalid, or too expensive query. It fails the same way.

## Recent days change

- Report finished days. Today is partial.
- Refunds land on the original order, and ad platforms restate recent days. A
  job that stores history should replace the last 30 days each run rather than
  add yesterday to the end.
- Write a refresh to a temporary place, check it, then swap it in. If a run
  fails, leave the last good version up with its date.

## Report

Lead with the numbers and the comparison asked for, and give the date the data
runs through. Name anything missing. If nothing changed enough to matter, a short
report is the right one.

## When the SQL stops changing

If the job runs the same heavy query every day, save that query as a table with
`sm-pipeline-builder` and have the job read the small table. The run gets faster,
the number is the same for everyone, and the team's other agents can use it too.

## Where it runs, and as whom

Ask what they already use: scheduled tasks in their AI tool, their code host, or a
scheduler they run. Suggest one and say why. The choice is theirs. Then run it there
once: a connection that works in this session may not exist in that one.

An agent that runs under a person's SourceMedium connection sees what that
person sees and stops when their sign-in does. Use a person who will stay, and
have the job report a failed sign-in as a failure. A server with nobody to sign
in uses a read-only warehouse key (`references/DIRECT_BIGQUERY.md`).
