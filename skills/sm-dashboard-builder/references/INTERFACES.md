# Interfaces

HTML is the default output. Use other interfaces when the user asks or when the
dashboard must be refreshable inside an existing BI tool.

## HTML Default

Use a manifest-driven standalone HTML dashboard:

- Embed query results as JSON.
- Embed chart specs/config next to the data. The bundled HTML builder expects
  Vega-Lite specs, but custom HTML may use another chart library.
- Include SQL receipts and data freshness.
- Use the smallest renderer that fits the target. For the bundled builder this
  means CDN scripts for `vega`, `vega-lite`, and `vega-embed` unless offline
  output is requested.
- Do not add fake filters. If controls are not wired to data, present scope as
  static context.
- Treat standalone HTML as a point-in-time artifact unless a real refresh path
  is implemented.

Best for:

- Fast operator dashboard drafts
- Shareable analysis artifacts
- Local development in Claude Code/Codex
- Auditable dashboards where SQL is visible

Not best for:

- Large raw datasets that require browser-side aggregation
- Dashboards that need governed, scheduled refresh
- Dashboards where row-level permissions must be enforced in the BI layer

## Live Dashboard in Claude or ChatGPT

Claude (with Claude Data) and ChatGPT (as a Site) can save a dashboard that
keeps calling the SourceMedium MCP. Each person who opens it reads through
their own SourceMedium connection and sees only what they already can, so no
warehouse key is involved. Claude's live sharing (beta) is the exception: its
viewers need no SourceMedium connection of their own, so they are not limited
to what they could see themselves. Share such a dashboard only with people who
may see all of its data. A ChatGPT Site needs a Business, Enterprise or Edu
workspace with SourceMedium added as a workspace plugin, and gets no
SourceMedium data when shared outside that workspace. Setup steps:
https://docs.sourcemedium.com/onboarding/analytics-tools/claude-and-chatgpt-dashboards

Define metric contracts and validate each query first, as for HTML. The
manifest and HTML builder do not render live pages, so keep the SQL receipt
visible on each chart instead. Then build the page to these rules:

- Back each chart with `query_metrics` whenever it can answer. It also answers
  viewers whose data access is limited to selected brands, and its `sql` is the
  query to show for the chart.
- Use `run_bigquery_sql` only for charts `query_metrics` cannot answer, such as
  the cross-table MER and CAC or a custom calculation, and never label a custom
  calculation as a SourceMedium metric. A viewer limited to selected brands
  gets `QUERY_SCOPE_DENIED` there: show that refusal on the chart, never a zero
  or a blank.
- Expect repeated calls. Opening or refreshing the page can repeat every tool
  call, and the host may cache or combine identical ones. Keep each query
  bounded by date and aggregated.
- A warehouse call returns at most 5,000 rows and about 150 KB. Aggregate in
  SQL to the grain the chart shows, return several series from one query
  instead of one call per series, and label any chart whose result came back
  truncated.
- To load more rows, page code may call `run_bigquery_sql` again with the same
  `sql` and the `next_cursor` it returned. Start from a fresh query on every
  load and never save a cursor in the page: it works only for the viewer who
  ran the query, for about a day.
- Do not save warehouse rows in the page. Rows saved in a ChatGPT Site's own
  database are a copy outside SourceMedium's access checks, and the Site's
  editors can read them. Save only totals, and only when needed.
- Never put a password, key or token in the page or the prompt. Each viewer's
  sign-in is the access.
- Show the date the data runs through. In a ChatGPT Site, **Refresh now**
  reloads through the visitor's connection; a scheduled refresh cannot use it,
  so do not rely on one for SourceMedium data.

## BI Tools and Plans

BI tools that take a service account key file, such as Metabase, connect with
an app credential. A workspace editor or admin creates one in **Dashboards**,
under **Run it yourself**, on Foundation or Pro. The key reads every dataset in
a dedicated warehouse, or the datasets granted to the workspace on the shared
one, so the BI tool's own permissions decide who sees what. Store and channel
filters navigate; they do not restrict access.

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

## Embedded App / React

If building an app instead of standalone HTML:

- Keep SQL/result contracts separate from presentation components.
- Use a chart library intentionally: the project's existing library first, or
  Vega-Lite, ECharts, Recharts, Observable Plot, Chart.js, or similar when
  starting from scratch.
- Preserve SQL receipts and metric definitions in a developer/debug panel or
  downloadable artifact.
- Validate rendered charts in a browser; nonblank canvas/SVG and readable text
  are required.
- To extend SourceMedium's Next.js App, work in the customer's copy of the
  public template (https://github.com/source-medium/sm-app-template) and
  follow its README and `AGENTS.md`.
