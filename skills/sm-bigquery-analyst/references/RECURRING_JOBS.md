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
| Sends the same metrics every day, week, or month | A SourceMedium report: `create_scheduled_report` |
| Speaks up only when one number crosses a limit | A SourceMedium alert: `create_metric_alert` |
| Answers the same question in words each time | A SourceMedium briefing: `prepare_briefing` |
| Only moves or reshapes rows | A scheduled query (`sm-pipeline-builder`) |
| Combines SourceMedium with other tools, or acts on what it finds | An agent. Keep reading |

## Reports, alerts, and briefings in SourceMedium

SourceMedium calls these Insights. It runs them and sends the email, so nothing has to
stay running on the person's side. Reports and metric alerts wait for late data. An
Admin or Editor can set one up from the chat, for the stores they can access. If the
connection does not list the tools above, `navigate_workspace` gives the link to
**Insights**, where they can do it.

- **Look first.** `list_insights` shows what already runs. A request for something new
  is a new Insight, even when a similar one exists.
- **They email only the person asking.** For a team or a Slack channel, create it, then
  give its link: a person adds the others under **Send to**. Say so before they assume
  the team is covered.
- **An alert looks at one metric, once a day, on the last full day.** It compares with a
  number or with the day before. For a single order, a check within the day, or a
  comparison with last week, say that it cannot, and offer a report or a briefing. A
  person can also describe another daily condition under **New alert** in Insights.
- **Read the rule back in the person's words.** `rule` states it with its unit, and
  `latest_check` shows what the last full day would have done. If the limit would fire
  every day, say so.
- **Some metrics cannot have an alert at a store**, because nothing confirms that a day
  is complete. The refusal lists the ones that can. Offer those, or the metric in a
  daily report. Do not swap in another metric without asking.
- **A briefing is not saved until the person opens the link** and chooses **Create
  briefing**. Write the question to stand alone: later runs see none of this chat.
- **To change one**, read it with `get_insight` first. One that anyone else is set to
  receive can only be changed in the app.

The rest of this guide is for a job that needs its own agent.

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
