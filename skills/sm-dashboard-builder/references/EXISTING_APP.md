# Dashboards in an App You Already Have

For charts inside the brand's own app, such as an internal tool or an admin panel. The app
keeps its framework, sign-in, and chart library. Its server reads SourceMedium's warehouse
as one read-only account. You find and check every number through the MCP first.

`SKILL.md` says each viewer should read with their own access. Here the app's sign-in takes
that place, so it works only when everyone who can sign in may see everything on the page.

## Before You Build

1. **Who will open it?** The app reads every store in the workspace, so this suits a team
   whose members may all see every store. If clients, or people limited to some brands, need
   it, stop and say so. A store filter on the page is not an access rule. Suggest they
   [ask SourceMedium](https://docs.sourcemedium.com/product-tours/get-support) before going on.
2. **Does the app have a server and a sign-in?** A page that runs only in the browser cannot
   keep its access secret.
3. **Does a report already answer it?** `navigate_workspace` gives the link to **Dashboards**.

## Get the Query for Each Chart

`query_metrics` returns the SQL it ran in `data.sql`. It is the metric's exact definition,
including any change the team published under **Workspace metrics**. Use it instead of
writing your own.

1. Call `query_metrics` for the chart with a typed `start_date` and `end_date`. End at least
   10 days ago. For newer days the SQL can read a live table and hold the time you asked, so
   it does not work later.
2. Call it again with a different range of a different length. Compare the two SQL texts.
   What differs is a date.
3. Replace each date with a query parameter. Change nothing else. The tool says not to
   rewrite this SQL, and new dates alone keep the definition the same.
4. Run the new query with both ranges. Every row must match what `query_metrics` returned.

| In the SQL, for November 1 to 7 | Replace with |
|---|---|
| `DATE('2026-11-01')`, the first day | `@start_date` |
| `DATE('2026-11-07')`, the last day | `@end_date` |
| `DATETIME '2026-11-01 00:00:00'` | `DATETIME(@start_date)` |
| `DATETIME '2026-11-08 00:00:00'`, the midnight after the last day | `DATETIME(DATE_ADD(@end_date, INTERVAL 1 DAY))` |
| Any other date, such as a UTC time two days after the last day | The same distance from `@start_date` or `@end_date` |

The midnight after the last day is easy to miss. Using `@end_date` there drops the final
day, and the chart still looks right.

Then:

- Work out the dates on the server for each request, in the store's time zone. End
  yesterday.
- Show the date the data runs through. The copied SQL does not return it, so add a small
  query for the latest date with rows in that range. The newest days can still change.
- Copy one query for each grain. Do not add up rates, averages, or customer counts.
- Tell the person that a copied query stands still. When the team changes a metric, or
  SourceMedium starts counting a new sales channel, the app keeps the old rule and nothing
  warns them. Keep the metric names and the copy date beside each query. Put a monthly check
  in the app's README: call `query_metrics` again and compare the SQL.
- For a chart with no metric, write SQL as `MCP_QUERIES.md` describes.

## Read It From the Server

Choose how the server signs in. None of these reads finance or payroll tables.

- **The app runs on Cloudflare Workers: no key.** One command and one **Allow** click connect
  it. Follow `references/CLOUDFLARE_APP.md`. The list below still applies, except the parts
  about keys.
- **The app runs on Google Cloud, and the workspace is on Pro or Enterprise: no key.** An
  Admin adds the service account the app runs as in **Team → Outside access**, for the
  dataset the queries read. See
  [Outside access](https://docs.sourcemedium.com/data-activation/managed-data-warehouse/overview#outside-access).
  Google's client library then signs in by itself. Set its project to the one chosen there
  for running queries.
- **Anywhere else: a key.** An Editor or Admin creates it in **Dashboards → Run it yourself
  → Other tools → Create an access key**, as **Read only** if it asks. It is shown once. On
  that screen, open **Connecting a BI tool such as Metabase?** and choose **Download key
  file**. Queries run in the key's own project, not the project that hosts the app.

Then:

- **On your computer.** Outside Cloudflare, no key is needed if the person can already read
  the warehouse with their own Google account: `gcloud auth application-default login`.
  Otherwise create a second key for development, so either can be revoked alone.
- **The person puts a key in the host's secret store.** Never ask for it in chat. Never
  print it, commit it, or send it to the browser.
- **Key size.** Some hosts limit all environment variables together. AWS Lambda allows
  4 KB, and the key file takes more than half. Use the host's secret manager there.
- **Queries.** Use Google's BigQuery client library, or its REST API on Cloudflare, with
  named parameters. The browser asks for a chart by name, with dates. It never sends SQL. Set
  a maximum for bytes billed.
- **Sign-in.** Check it on the route that returns the data, not only on the page.
- **Caching.** Keep results in the server's memory for a few minutes, by query and
  parameters. Do not save them in a database, the browser, or a CDN.
- **Not a developer token.** The `pnpm signin` token in SourceMedium's app template belongs
  to one person, expires, and is for local work on the hosted Reporting App.

## Draw It

Use the app's own chart library, components, and date picker.

**To bring over a whole report**, copy it from SourceMedium's
[public template](https://github.com/source-medium/sm-app-template). First compare the
template's `package.json` with the app's:

- **The app also uses React, Tailwind, and Next.js or vinext.** Copying a report works. Most
  of a report is code shared by all of them, so copy that shared code once, keep the
  template's folders and file names, and add reports to it one at a time.
- **Anything else.** Rebuild the report in the app's own components. Take the layout, the
  wording, and the SQL, not the code.

When you copy:

- **Keep the app's own sign-in.** The template checks who is asking on every data request.
  Replace that check with the app's own on each route you copy. Do not just remove it.
- **Compare the numbers.** Check each copied report against `query_metrics` on two date
  ranges before anyone relies on it.
- **Write down the template commit** you copied from, in the app's README. SourceMedium
  corrects reports over time, and a copy does not get those corrections. Once a month, look at
  the template's `updates/` folder for changes to the reports you took, and tell the person
  about any that change a number.

## Check It

- Each total matches `query_metrics` for the same dates, on two ranges.
- A signed-out request to the data route is refused.
- If the app uses a key, the built browser files do not contain `private_key` or the key's
  `client_email`.
- A failed query shows an error on that chart, never a zero.
- It works on the real host, not only on your computer.
