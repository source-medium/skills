# Interfaces

What each place needs from SourceMedium's data. Build where the person asked. For a page
in Claude, ChatGPT, or another AI tool, read `LIVE_DASHBOARDS.md`.

If they ask where to put it:

| They want | A good fit |
|---|---|
| Something quick, for themselves or a few people | The AI tool they already use, if its pages can read SourceMedium |
| A team dashboard people can filter and extend | The hosted Metabase |
| A view inside a BI tool they already use | That tool |
| A custom page that lasts, in code | Their copy of the Reporting App |
| Charts inside an app they already have | That app, reading from its own server |
| The same numbers sent every day or week | A SourceMedium report. Create it with `create_scheduled_report` if the connection lists it, or in **Insights** |
| One file, as of today | An HTML snapshot |

## BI Tools and Plans

BI tools that take a service account key file, such as Metabase, connect with
an app credential. A workspace editor or admin creates one in **Dashboards**,
under **Run it yourself**, on Foundation or Pro. The key reads every dataset in
a dedicated warehouse, or the datasets granted to the workspace on the shared
one, except finance and payroll tables. So the BI tool's own permissions decide who
sees what. Store and channel filters navigate; they do not restrict access.

Tools that sign in with a person's own Google account use that person's
warehouse access: limited dataset-level access on Foundation, and the dedicated
project on Pro. A live Claude or ChatGPT dashboard needs neither.

## Metabase

Metabase handoff should include:

- One SQL question/card per tile.
- Field names, metric definitions, and expected visualization type.
- Dashboard layout order and filter mapping.
- Required dashboard filters: date range, store, channel/source system when relevant.
- Notes on whether queries are native SQL or should become modeled questions.
- Default time range, refresh expectations, and whether the dashboard should be
  parameterized with field filters or native SQL variables. For field filters,
  write the source table as `` `dataset.table` `` without the project, as
  SourceMedium's Metabase template does.

Use `assets/metabase_cards_template.json` as the handoff shape when no Metabase
API/tool is available.

Do not promise Metabase creation unless the agent has a Metabase API/tool
available and authenticated. Otherwise produce a build checklist and SQL cards.

Check the foundation first. SourceMedium's foundation dashboards already cover
Overview, Business review, Performance tables, All stores, Paid marketing,
Creatives, Products, Retention, Geography, Orders, Subscriptions, Fulfillment,
Inventory, Customer service, Attribution and Data. Build a card only for what
they do not answer. Where the foundation is installed, its `SM ...` SQL
snippets carry SourceMedium's metric definitions into native SQL, so a card
that uses them follows later definition changes. Its period comparisons use the
selected dates; a period still in progress runs through the latest day with
data, so a month to date compares with the previous month to date.

Which Metabase:

- **Metabase Dashboards**, hosted by SourceMedium. It is set up for every
  active workspace with an Admin or Editor and an active store, with the
  foundation installed. Admins and Editors build SQL questions and dashboards
  in **Our dashboards**; Viewers view and cannot run new queries. Access
  limited to selected brands or stores cannot open it. It has no API access
  for scripts or AI agents, so hand over SQL cards for an Admin or Editor to
  paste. The foundation collection is view-only: duplicate a question into
  **Our dashboards** to change it. After two days unused it sleeps; opening it,
  or viewing **Dashboards** in SourceMedium, wakes it in about two minutes.
- **Your own Metabase**, with a key file from **Dashboards**. Add every dataset
  the key panel lists (transformed, metadata and experimental) to the
  connection. Install
  the foundation from the public template
  (https://github.com/source-medium/sm-metabase-template); its
  `docs/customize.md` covers adding a question or tab to your copy.

Guides:
https://docs.sourcemedium.com/onboarding/analytics-tools/metabase-hosted-by-sourcemedium,
https://docs.sourcemedium.com/onboarding/analytics-tools/connect-metabase and
https://docs.sourcemedium.com/onboarding/analytics-tools/metabase-foundation-dashboard

## Data Studio / Tableau / Power BI

Provide BI-ready data-source SQL or views:

- Stable column names and types.
- One row per intended visualization grain.
- Date field and dimensions clearly named.
- Numeric fields already normalized when needed.
- Metric definitions documented next to field names.

For Data Studio specifically, keep data-source tables narrow and dashboard
friendly. Avoid requiring complex calculated fields in the UI when BigQuery SQL
can compute them accurately.

## In Code

In a codebase that already exists, read `EXISTING_APP.md`. Use its chart library, keep
queries apart from components, and check the rendered page in a browser.

For a new app, start from SourceMedium's
[public template](https://github.com/source-medium/sm-app-template), not an empty project.
It has sign-in, store filters, metric definitions, and its own guide for agents.
SourceMedium already hosts a copy for each active workspace, so check whether one of its
reports answers the question first. To change that copy:

- An Admin or Editor connects it under **Dashboards → Customize the code**. Every
  push then builds a private preview with their data, and nothing goes live until
  someone publishes it.
- The hosted app updates itself until its code is connected. After that, the brand pulls
  in SourceMedium's updates.
- Follow the repository's `AGENTS.md` and its own skills, which cover adding a
  page and reading data. Reuse its query, chart, and date helpers. The numbers
  then match the app's other pages.
- To see real data locally, run `pnpm signin`, then `pnpm dev`.

[Reporting App guide](https://docs.sourcemedium.com/onboarding/analytics-tools/reporting-app-hosted-by-sourcemedium)

## HTML Snapshot

A single file showing the data as of the day it was built. Good for a one-time
review or an attachment. Not for anything people will reopen next week, for large
detail tables, or for viewers who may each see different data.

- Embed aggregated results only. Anyone with the file can read them all.
- Label it with the date the data runs through.
- Add no controls that do nothing.
- The bundled builder renders Vega-Lite from a CDN, so the page needs a network
  connection.
