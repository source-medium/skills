# Working on this repository

Public skills that SourceMedium customers install in their own agents. Merging to
`main` publishes: the `skills` CLI and the Claude Code plugin both read it.

## What belongs in a skill

A skill holds judgment: which route to take, what order to work in, what goes
wrong. It does not hold facts another place already owns and changes.

| Fact | Owner | In a skill |
|---|---|---|
| Metric definitions and filters, channel lists | The live metric catalog | Point to it. In SQL, write `<filter:metric_name>` |
| Tables, columns, partitions | The live data catalog | Name a table only to say when to use it, or what trips people up |
| MCP tools, limits, errors | The MCP server and [its docs](https://docs.sourcemedium.com/ai-analyst/mcp-tools) | Show the call that does a job, not a list of what a tool accepts. `just qa-live` checks each example call |
| Plans, roles, setup screens | [docs.sourcemedium.com](https://docs.sourcemedium.com) | Link |

Copied facts go stale without anyone noticing. In December 2026 these skills had a
typed list of three sales channels after SourceMedium had started counting eight,
so their CAC no longer matched the product's.

## Rules

- The repository is public. No customer names, project ids, or figures. Examples
  use the demo warehouse, `sm-democo`.
- Only `sm-pipeline-builder` writes to a warehouse.
- Keep the four skill names. SourceMedium's app, its docs, and installed copies use
  them.
- Each skill must work installed alone. It may suggest another skill, never depend
  on its files.
- Keep `SKILL.md` short, and put detail in `references/`. The description decides
  when an agent opens the skill: say what it does and when not to use it, in under
  1,024 characters.
- Write for someone who does not know SourceMedium's internals. Short sentences,
  no em dashes.
- Leave out notes for maintainers. A customer's agent reads every file in a skill.
- Every SQL example must run. Test DDL with `bq query --dry_run` against
  `sm-democo`. Never create anything there.

## Check a change

```bash
just ci          # offline: package shape, links, scripts, validators
just ci-network  # adds the skills CLI, the plugin validator, and MCP tool names against the docs
just qa-live     # read-only BigQuery: every SQL and query_metrics example, on both warehouse layouts
```

`just ci` is the minimum. Run `just qa-live` when SQL or a script changes. It needs
`gcloud` access to `sm-democo` and `sourcemedium-bi`. The demo warehouse's values
are scrambled, so it proves that SQL runs, not that a number is right.

Then try the change the way a customer would: load it with
`claude --plugin-dir .`, and ask a question from `evals/`.

Add an entry to `CHANGELOG.md`, and raise `metadata.version` in each skill that
changed.

## After a merge

SourceMedium's docs and app describe these skills, and the docs repository pins this
one. When a skill's purpose or install command changes, update those too.
