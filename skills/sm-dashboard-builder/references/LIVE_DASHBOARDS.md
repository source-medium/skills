# Pages That Keep Reading SourceMedium

For a dashboard that loads its own numbers after you finish: a page in Claude, ChatGPT, or
another AI tool, or an app. Read `MCP_QUERIES.md` first. It has the call for each chart.
This file covers what changes when a page saves that call and repeats it.

## Four Things to Know About the Host

If you are not sure of one, test it with one small chart.

1. Can the finished page call an MCP server, or only the chat that built it?
2. Whose access does it use: each viewer's, or one person's?
3. When does it read again, and is the result stored?
4. Who can open it, and does saving it publish it?

| What you find | What to build |
|---|---|
| The page calls SourceMedium as each viewer | A live dashboard, by the rules below. This is the best case |
| The page reads with one person's access | A live dashboard only if everyone who can open it may see all that person can. They can see everything a query returns, on the page or not. Write the store or brand into the query |
| The page has its own server and one shared login | A live dashboard on an app credential from **Dashboards**, kept on the server. Everyone who can open it sees all that key can read, so the tool's own sign-in must decide who gets in. A key cannot read finance and payroll tables. For the brand's own app, see `EXISTING_APP.md` |
| Only the chat can read SourceMedium | A snapshot. Put the data date in the title and say it will not update |

SourceMedium must be connected in the host itself. A connection in your coding tool, or
in one person's chats, may not reach the pages it keeps.

## Rules for the Saved Call

**Dates must move.** A saved call repeats its arguments. With typed dates, "last 30
days" stays on the day you built it, and nothing looks broken.

- In `query_metrics`, save `last`, not `start_date` and `end_date`. If the host's copy of
  the tool has no `last`, refresh its SourceMedium tools. Until then, have the page work
  out both dates on every load.
- In `run_bigquery_sql`, use `CURRENT_DATE('<store_timezone>')`.
- Where a chart needs a second call with dates from the first, such as a comparison, have
  the page work them out on every load.
- Leave `conversation_id` out.

**Show the date the data runs through.** Take it from the result's `end_date`, or the latest
date in the rows. The host's "last refreshed" is only when the page asked.

**Show a refusal as a refusal.** Someone limited to some brands gets `QUERY_SCOPE_DENIED`
from `run_bigquery_sql`. Put the message on that chart, and let the others load.

**Keep each load light.** Opening or refreshing the page can repeat every call, and the
team shares the limits. Bound the dates, ask for several metrics in one call, and return
several series from one query. If a query is slow, save it as a table first with
`sm-pipeline-builder` (Pro). Do not build a page on `start_query`.

**Save nothing it can read again.** No warehouse rows in the page, its database, or
browser storage: a copy skips SourceMedium's access checks. No `next_cursor`, which works
only for the viewer who ran the query. The page's own records, such as targets and notes,
are fine.

**Save no secret.** Never copy a person's MCP sign-in, a key, or a token into a page.

**Sharing and publishing are the person's choice.** Build it private, say who will be
able to see what, and let them open it up.

## If You Cannot Build It There

Run and check every call here first. Then hand over a prompt to paste into the host, with
the tested calls inside. Do not offer an HTML file as if it were live.

```text
Using SourceMedium, build a dashboard that helps [who] decide [what].

Charts:
1. [Question]. Call query_metrics with exactly: [tested arguments, using last]
2. [Question]. Call run_bigquery_sql with exactly: [tested SQL]
3. [Ratio with no metric of its own]. Call query_metrics with exactly: [tested arguments,
   with both parts as metrics, using last]. Then divide each row.

Never save typed dates.
Rows are in data.rows, and numbers arrive as text, so convert them.
Rates are fractions, except [growth metrics], which are already percentages.
Do not add up [rates, averages, and customer counts]. Call again at the grain you show.
Currency: [code]. Label stores by name: [id = name].
Show the date the data runs through, and let me see each chart's query.
If SourceMedium refuses a call, show its message on that chart, never a zero.
Do not save SourceMedium rows in the page or its database.
Keep it private until I have checked it.
```

## Check It There

- Each total matches the same call made here.
- No saved call holds a typed date, and the dates in the result are current.
- A failed chart shows the reason.
- Someone else opened it with their own access. If some viewers are limited to
  certain brands, try one of them.
