# Compatibility

Each skill is a standard [Agent Skills](https://agentskills.io) folder: a
`SKILL.md`, with optional `references/`, `scripts/`, and `assets/`. Any agent that
reads that format can use them. The scripts are helpers. Every step also works
without them, except connecting a Cloudflare app without a key.

| Agent | Skills | SourceMedium connection |
|---|---|---|
| Claude Code | The plugin, or `npx skills add source-medium/skills` | Comes with the plugin. A server you added yourself, or a claude.ai connector, at the same address is used once |
| Claude, web and desktop | **Customize → Plugins → Add marketplace**, `source-medium/skills` | [Claude's directory](https://claude.ai/directory/connectors/sourcemedium) |
| Codex | `npx skills add source-medium/skills`. It also reads `agents/openai.yaml` | `codex mcp add`, then `codex mcp login` |
| Cursor | `npx skills add source-medium/skills` | `~/.cursor/mcp.json` |
| Others | The `skills` CLI, or copy a folder from `skills/` into the agent's skills directory | [Setup guide](https://docs.sourcemedium.com/ai-analyst/connect-an-ai-assistant) |

Add `--project` or `--global` to the `skills` commands to choose the scope.

Notes:

- **Start a new session after installing or updating.** An open session keeps the
  skills and MCP tools it started with.
- **Tool names carry a prefix** that depends on the agent and on how the server
  was added, such as `mcp__sourcemedium__query_metrics`. The skills use the plain
  names.
- **Use the plugin or the CLI in Claude Code, not both.** Otherwise each skill
  appears twice.
- **ChatGPT** uses SourceMedium's own plugin, which carries its own skills.
- **To build a dashboard in another tool** than the one you are in, ask
  `sm-dashboard-builder` for a prompt to paste there.
- **Direct BigQuery and the helper scripts** need a terminal, so they do not apply
  in Claude's chat.
- Helper scripts need Python 3.9+, except the one that connects a Cloudflare app, which
  needs Node 22.19+. The direct BigQuery ones also need `gcloud` and `bq`. The example loader in
  `sm-pipeline-builder` needs `uv`, or Python 3.11+ with the two packages it lists.
