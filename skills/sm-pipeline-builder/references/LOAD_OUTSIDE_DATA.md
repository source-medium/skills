# Load Outside Data

Bring a source SourceMedium does not connect into the brand's warehouse. The data lands in
BigQuery. The code that fetches it has to run somewhere, so settle that first.

## Contents

- [Choose where it runs](#choose-where-it-runs)
- [Give it access](#give-it-access)
- [Look at the source](#look-at-the-source)
- [Load it raw](#load-it-raw)
- [Load the history](#load-the-history)
- [Model it](#model-it)
- [Check it](#check-it)
- [Schedule and watch it](#schedule-and-watch-it)
- [Send data the other way](#send-data-the-other-way)

## Choose where it runs

Ask what they already run jobs on. Show the options that fit, say which one you would pick
and why, and let them choose. Do not set up a service they did not choose.

| Option | Fits when | Know before choosing |
|---|---|---|
| **BigQuery itself** | The data is a Google Sheet, or files in Cloud Storage, Amazon S3, or Azure | Nothing to host. A Sheet becomes a table. A [data transfer](https://docs.cloud.google.com/bigquery/docs/dts-introduction) copies files on a schedule, and runs as the person who made it |
| **A loading tool**, such as Fivetran or Airbyte | They already pay for one, or it lists the source | No code to look after. It costs money, and it decides the table layout |
| **A scheduled job in their code host**, such as GitHub Actions or GitLab CI | A small script, run daily or hourly | Code, schedule, secrets, and failure emails in one place. Runs can start late |
| **A scheduler or cloud they already run**, such as Airflow, Dagster, AWS, or their own Google Cloud project | They have one, and someone looks after it | Fits long or heavy jobs. More to set up if they do not have it yet |

**It cannot run inside the SourceMedium warehouse project.** Cloud Run, Cloud Functions,
Composer, and similar services are off there, and no workspace role can turn them on. If
they want Google Cloud, they use a project of their own and write into the warehouse from it.

BigQuery also has paid connectors, for example for Facebook Ads, Salesforce, and Postgres.
They are charged to the warehouse project, so ask SourceMedium support before using one.

For a Google Sheet, share it with the address shown under **Data catalog → AI instructions**
in SourceMedium, or the team's agents cannot read the table
([how](https://docs.sourcemedium.com/ai-analyst/connect-an-ai-assistant#google-sheets-tables)).

## Give it access

An unattended job cannot sign in as a person. A workspace **Admin** creates a **Read and
write** key under **Dashboards → Run it yourself → Other tools**.

- One key for each pipeline, named after it, so one can be revoked without stopping the rest.
- The person puts the key straight into the secret store of the place they chose. It never
  goes in chat, code, or a repository. The same goes for the source's own key.
- The key can write to every dataset the brand owns. It cannot change SourceMedium's, or
  read finance and payroll tables.
- To test by hand, `gcloud auth application-default login` is enough. No key is needed.

## Look at the source

First check that SourceMedium does not already connect it (`SM_INTEGRATION.md`, section 1).
Then answer these with a few real requests. Documentation says what should happen.
Responses say what does.

1. What makes a record unique, and can that ID be empty?
2. Is there a "changed since" filter, and does it cover late edits?
3. How does paging end? Prove it on a range with more than one page.
4. Does the source recalculate past days, and can rows disappear when it does?
5. How far back does it go, and what are the rate limits?
6. In what unit and time zone are money and dates?

Agree with the person on what one row is and how fresh it must be, and write both down
beside the code.

## Load it raw

`assets/load_source.py` is a working loader for a script on any host. Copy it, then change
the settings and `fetch()`. Each record becomes one row: its ID, its time, and the whole
record as JSON. Nothing is thrown away, so a new field never needs a new load.

```bash
uv run load_source.py --dry-run    # fetch and count, write nothing
uv run load_source.py --since 2025-01-01 --until 2025-02-01
```

It already handles what usually goes wrong. Keep these if you write your own:

- **It can run twice.** Rows are matched on ID, so a rerun adds nothing.
- **It starts from the newest row in the table, less an overlap.** The bookmark cannot get
  ahead of the data, and late edits are read again.
- **It writes once, after every page arrived.** A failure halfway changes nothing.
- **No rows is a failure**, unless the source can really be quiet that long.
- **Money stays exact.** Decimals are kept as text and become `NUMERIC` in the model.
- **An ID is never empty.** BigQuery does not match empty keys, so each run would add the row
  again. Build one ID from all the columns that make a row unique.

If the source recalculates past days, as ad platforms do, set `ROWS_CAN_VANISH = True`. Use
the report date as the row's time, and an overlap as long as the source keeps revising.
Rows it no longer returns for those days are then deleted. Without this they stay forever
and inflate every total.

An empty replacement window stops the loader and leaves existing rows untouched.
Check that the source returned a complete report before removing any rows.
`ALLOW_EMPTY` applies only to incremental feeds where an empty response means
there were no changes.

Create the dataset first, after a yes: `bq mk --dataset --location=US <project>:<your_dataset>`.

## Load the history

- One month first. Check it, then the rest, oldest to newest, one window at a time.
- Say how many windows and roughly how many rows before starting, and stop if it goes past
  that.
- Count the rows in each window after it loads. A window with none is a question, not a
  success.
- To repair a period, run the same window again.

## Model it

Reports and agents read a view with real columns, never the raw rows:

```sql
CREATE VIEW `<project>.<your_dataset>.point_transactions_clean` AS
SELECT
  id AS transaction_id,
  JSON_VALUE(payload, '$.member_id') AS member_id,
  DATE(source_time, '<store_timezone>') AS transaction_date,
  CAST(JSON_VALUE(payload, '$.points_value') AS NUMERIC) AS points_value
FROM `<project>.<your_dataset>.point_transactions`
```

If the source sends a plain report date, use `DATE(source_time)` with no time zone. Shifting
it moves every row to the day before.

From here it is like any other table: join it to SourceMedium's, schedule it, test it, and
teach it to agents with `BUILD_ON_TOP.md`. `SM_INTEGRATION.md`, section 5, has the join keys.

## Check it

- **Against the source.** For one finished week, the row count and the main total match what
  the source's own screen shows. Explain any difference.
- **IDs are unique**, and no key column is empty.
- **Every day is there.** List the days with no rows, and find out why for each.
- **Joined totals did not grow.** Order revenue after the join equals order revenue before it.

## Schedule and watch it

- Schedule it after the source finishes its day, in the source's time zone.
- **Someone hears when it fails.** The loader exits non-zero, and most hosts can send an
  alert on that. Name the person, and make one run fail to prove it.
- **Someone hears when it goes quiet.** A job that stopped running sends nothing. Schedule a
  query that fails when the newest row is too old, with failure emails on
  (`BUILD_ON_TOP.md`, "A scheduled table").
- An expired login needs a person. Rate limits and timeouts only need another try, a few
  times and not forever.
- Leave a short note beside the code: what it loads, where it runs, who owns it, how to run a
  window again, and how to turn it off.

As one example, on GitHub Actions the whole job is:

```yaml
on:
  schedule:
    - cron: "17 11 * * *" # UTC. Avoid the exact hour, when runs start latest
  workflow_dispatch:
concurrency: loyalty-load
permissions:
  contents: read
jobs:
  load:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v7
      - uses: google-github-actions/auth@v3
        with:
          credentials_json: ${{ secrets.WAREHOUSE_KEY }}
      - run: pipx run uv run load_source.py
        env:
          SOURCE_API_KEY: ${{ secrets.SOURCE_API_KEY }}
```

## Send data the other way

To copy SourceMedium's own tables into a BigQuery project the brand owns, use **Warehouse →
Destinations**. To send the brand's own tables to another system, the same steps apply, plus:

- Know what the other side does with a repeated row. Prove that sending one window twice
  changes nothing.
- List the personal columns that leave the warehouse, and get a yes for them.
- A SourceMedium metric keeps its name only if it keeps SourceMedium's definition.
- Start after SourceMedium's tables are ready, not at a fixed hour.
