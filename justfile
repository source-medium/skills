# skills: task runner

# The QA validates YAML, which needs PyYAML. uv supplies it, so a recipe never
# depends on which packages the machine's python3 happens to have (without it the
# YAML check is skipped).
python := "uv run --no-project --with pyyaml python"

# The deterministic package QA, the minimum before a merge: JSON
# and YAML validity, py_compile, SKILL.md frontmatter and file links, the plugin
# manifest, and each skill's own validators. CLI discovery downloads `skills` through npx, so
# it is in `ci-network`; live warehouse QA stays explicit (`--project`).
ci:
    {{python}} scripts/qa_all_skills.py --skip-cli-discovery

# Adds what needs the network: the `skills` CLI through npx, Claude Code's plugin
# validator, and the MCP tool names against SourceMedium's published reference
ci-network:
    {{python}} scripts/qa_all_skills.py

# Live warehouse QA. The demo warehouse proves every shipped SQL example runs
# and returns rows on the dedicated layout; SourceMedium's own shared-lane
# tenant proves the same names resolve on the shared layout (dry-run only:
# that tenant has little data). Read-only; needs gcloud access to both.
qa-live:
    {{python}} scripts/qa_all_skills.py --skip-cli-discovery --project sm-democo
    {{python}} scripts/qa_all_skills.py --skip-cli-discovery --project sourcemedium-bi --tenant sourcemedium --names-only
