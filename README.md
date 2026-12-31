# SourceMedium Agent Skills

Skills that teach a coding agent to work with your SourceMedium data: answer
questions with numbers that match your dashboards, build dashboards, turn good
queries into warehouse tables, and check a figure against Shopify.

They work through [SourceMedium's MCP server](https://docs.sourcemedium.com/ai-analyst/connect-an-ai-assistant),
on every plan. Direct BigQuery is there for building in your warehouse and for
the few reads the server does not cover.

## Install

### Claude Code

One command adds the skills and the SourceMedium connection:

```
/plugin install sourcemedium --marketplace source-medium/skills
```

It needs Claude Code 2.1.275 or later. Then run `/mcp`, choose **sourcemedium**,
and sign in with your SourceMedium account. Already connected SourceMedium in
Claude? Claude Code uses one connection, not two.

### Claude on the web and desktop

1. **Connect SourceMedium** from
   [Claude's directory](https://claude.ai/directory/connectors/sourcemedium).
2. **Add the skills.** In **Customize → Plugins**, choose **Add → Add
   marketplace → Add from a repository**, enter `source-medium/skills`, and
   install **sourcemedium**. A Team or Enterprise organization may need to allow
   it first.

The connection alone is enough for questions. The skills help when you build
something, such as a live dashboard in Claude.

### Codex, Cursor, and other agents

1. **Connect SourceMedium.**

   ```bash
   # Codex
   codex mcp add sourcemedium --url https://mcp.sourcemedium.com/mcp
   codex mcp login sourcemedium
   ```

   For Cursor, add this to `~/.cursor/mcp.json`, then choose **Login** in the MCP
   settings:

   ```json
   {"mcpServers": {"sourcemedium": {"url": "https://mcp.sourcemedium.com/mcp"}}}
   ```

   Other agents: [setup for each one](https://docs.sourcemedium.com/ai-analyst/connect-an-ai-assistant).

2. **Add the skills.**

   ```bash
   npx skills add source-medium/skills
   ```

   Add `--skill <name>` for just one. If your agent does not use the `skills`
   CLI, copy the folders from `skills/` into its skills directory.

Start a new session, then ask:

```
What was net revenue last week, and how does that compare with the week before?
```

## The skills

| Skill | Ask it to | Writes? |
|---|---|---|
| [`sm-bigquery-analyst`](skills/sm-bigquery-analyst) | Answer questions, connect and check access, set up recurring reports and alerts | Never your data. When you ask, it can save reports, alerts and settings in SourceMedium |
| [`sm-dashboard-builder`](skills/sm-dashboard-builder) | Get the right SourceMedium data behind every chart, wherever the dashboard is built: which call to make, how to read it, and how to keep it live | No |
| [`sm-pipeline-builder`](skills/sm-pipeline-builder) | Save a query as a view or table, schedule it, model it, or load an outside source | Yes, to your own datasets. Needs Pro or Enterprise |
| [`sm-data-validation`](skills/sm-data-validation) | Explain why a number differs from Shopify, order by order | No |

Try:

```
Which products do new customers buy first? Show me the query.
```

```
We rerun this margin query every day. Save it as a table that refreshes each morning.
```

```
Build a dashboard of revenue, orders and new customers, compared with last month.
```

```
Build a live dashboard here of weekly ad spend, CAC and MER for the team.
```

```
Write me a prompt I can paste into another AI tool to build a dashboard of ad spend and sales.
```

```
Our net revenue for last week doesn't match Shopify. Tell me what explains the gap.
```

## MCP or BigQuery?

| | SourceMedium MCP | Direct BigQuery |
|---|---|---|
| Use it for | Questions, metrics, live Shopify and Meta, slow queries, CSV files, your own tables | Creating views, tables, schedules, and models. Your other Google Cloud projects. Reads past the MCP's limits. Servers where nobody can sign in |
| Sign in with | Your SourceMedium account | The Google account on your SourceMedium membership, with `gcloud` |
| Plans | All | Read-only on Foundation. Building needs Pro or Enterprise, and an Editor or Admin role |
| Metric definitions | Applied for you | You copy them from the catalog |

## Update

- Claude Code plugin: `claude plugin update sourcemedium@sourcemedium`
- `skills` CLI: `npx skills update -y`

Start a new session after updating. [CHANGELOG.md](CHANGELOG.md) lists what
changed, and [COMPATIBILITY.md](COMPATIBILITY.md) has notes for each agent.

## More

- [Agent skills guide](https://docs.sourcemedium.com/ai-analyst/agent-skills)
- [Every MCP tool](https://docs.sourcemedium.com/ai-analyst/mcp-tools)
- [Warehouse access](https://docs.sourcemedium.com/data-activation/managed-data-warehouse/overview#managing-warehouse-access)
- Changing these skills? Start with [AGENTS.md](AGENTS.md).

## License

[Apache 2.0](LICENSE)
