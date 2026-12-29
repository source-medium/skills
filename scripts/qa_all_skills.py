#!/usr/bin/env python3
"""Run package-level QA for SourceMedium skills."""

from __future__ import annotations

import argparse
import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / "skills"
MCP_URL = "https://mcp.sourcemedium.com/mcp"
MCP_TOOLS_PAGE = "https://docs.sourcemedium.com/ai-analyst/mcp-tools.md"
# The Agent Skills format's own limit on a description.
MAX_DESCRIPTION = 1024
# A typed list of sales channels copies part of a metric definition, and goes
# stale when SourceMedium starts counting another channel.
TYPED_CHANNELS = re.compile(r"sm_channel\s+(?:NOT\s+)?IN\s*\(\s*['\"]", re.IGNORECASE)
TOOL_NAME = re.compile(r"`((?:get|list|run|search|query|start|cancel|save|add|prepare|navigate|meta|draft|publish|submit)_[a-z_]+)`")
NOT_TOOLS = {"run_id", "start_date", "draft_orders", "draft_id"}
QUICK_VALIDATE = Path(os.environ["SKILL_QUICK_VALIDATE"]) if os.environ.get("SKILL_QUICK_VALIDATE") else None


def run(cmd: list[str], *, cwd: Path = ROOT) -> None:
    print("+ " + " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, check=True)


def validate_json_files() -> None:
    for path in sorted([*ROOT.glob("skills/**/*.json"), *ROOT.glob(".claude-plugin/*.json"), ROOT / ".mcp.json"]):
        json.loads(path.read_text(encoding="utf-8"))
        print(f"json ok: {path.relative_to(ROOT)}")


def validate_yaml_files() -> None:
    try:
        import yaml
    except Exception as exc:
        print(f"yaml validation skipped: PyYAML unavailable ({exc})")
        return
    for path in sorted(ROOT.glob("skills/**/agents/*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise AssertionError(f"YAML root must be an object: {path}")
        print(f"yaml ok: {path.relative_to(ROOT)}")


def py_compile_scripts() -> None:
    scripts = sorted(str(path.relative_to(ROOT)) for path in [*ROOT.glob("skills/**/scripts/*.py"), *ROOT.glob("scripts/*.py")])
    if scripts:
        run([sys.executable, "-m", "py_compile", *scripts])


def quick_validate_skills() -> None:
    for skill_dir in sorted(path for path in SKILLS_DIR.iterdir() if path.is_dir()):
        if not (skill_dir / "SKILL.md").exists():
            continue
        basic_validate_skill(skill_dir)
        if QUICK_VALIDATE and QUICK_VALIDATE.exists():
            run([sys.executable, str(QUICK_VALIDATE), str(skill_dir)])


def basic_validate_skill(skill_dir: Path) -> None:
    skill_md = skill_dir / "SKILL.md"
    text = skill_md.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise AssertionError(f"{skill_md} must start with YAML frontmatter")
    try:
        _, frontmatter, body = text.split("---", 2)
    except ValueError as exc:
        raise AssertionError(f"{skill_md} has malformed frontmatter") from exc

    fields: dict[str, str] = {}
    current_key: str | None = None
    for line in frontmatter.splitlines():
        if not line.strip():
            continue
        if not line.startswith(" ") and ":" in line:
            key, value = line.split(":", 1)
            current_key = key.strip()
            fields[current_key] = value.strip().strip('"')
        elif current_key:
            fields[current_key] += " " + line.strip()

    if fields.get("name") != skill_dir.name:
        raise AssertionError(f"{skill_md} name must match directory")
    if not fields.get("description"):
        raise AssertionError(f"{skill_md} requires description")
    description = fields["description"].removeprefix(">").strip()
    if len(description) > MAX_DESCRIPTION:
        raise AssertionError(f"{skill_md} description is {len(description)} characters; the limit is {MAX_DESCRIPTION}")
    if not body.strip():
        raise AssertionError(f"{skill_md} requires body instructions")
    validate_references(skill_dir, text)
    print(f"skill ok: {skill_dir.name}")


def validate_references(skill_dir: Path, skill_text: str) -> None:
    """Every file a skill names exists, and SKILL.md leads to every reference."""
    # A path qualified by another skill's directory is that skill's to check.
    named = re.compile(r"(?<![\w/-])((?:references|scripts|assets)/[A-Za-z0-9_./-]*[A-Za-z0-9_])")
    for path in sorted(skill_dir.rglob("*.md")):
        for target in named.findall(path.read_text(encoding="utf-8")):
            if not (skill_dir / target).exists():
                raise AssertionError(f"{path.relative_to(ROOT)} names {target}, which does not exist")
    for path in sorted((skill_dir / "references").glob("*.md")):
        if f"references/{path.name}" not in skill_text:
            raise AssertionError(f"{skill_dir.name}/SKILL.md never leads to references/{path.name}")


def validate_text() -> None:
    for path in sorted([*ROOT.glob("*.md"), *SKILLS_DIR.rglob("*.md"), *SKILLS_DIR.rglob("*.json"), *SKILLS_DIR.rglob("*.yaml")]):
        text = path.read_text(encoding="utf-8")
        if "\u2014" in text:
            raise AssertionError(f"{path.relative_to(ROOT)} has an em dash")
        if TYPED_CHANNELS.search(text):
            raise AssertionError(f"{path.relative_to(ROOT)} types out sales channels; write <filter:metric_name> instead (AGENTS.md)")
    print("text ok: no em dashes, no typed channel lists")


def validate_plugin() -> None:
    """The Claude Code plugin installs these skills and the SourceMedium MCP server."""
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    marketplace = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    entries = [(entry["name"], entry["source"]) for entry in marketplace["plugins"]]
    if entries != [(plugin["name"], "./")]:
        raise AssertionError(f"marketplace.json must list {plugin['name']} at ./, not {entries}")
    server = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["sourcemedium"]
    if server != {"type": "http", "url": MCP_URL}:
        raise AssertionError(f".mcp.json must connect {MCP_URL} over http, not {server}")
    print("plugin ok: sourcemedium")


def validate_mcp_tool_names() -> None:
    """Every MCP tool the skills name is still in SourceMedium's published reference."""
    request = urllib.request.Request(MCP_TOOLS_PAGE, headers={"User-Agent": "skills-qa"})
    with urllib.request.urlopen(request, timeout=30) as response:
        published = set(TOOL_NAME.findall(response.read().decode("utf-8")))
    if "query_metrics" not in published:
        raise AssertionError(f"{MCP_TOOLS_PAGE} did not return the tool reference")
    for path in sorted(SKILLS_DIR.rglob("*.md")):
        unknown = set(TOOL_NAME.findall(path.read_text(encoding="utf-8"))) - published - NOT_TOOLS
        if unknown:
            raise AssertionError(f"{path.relative_to(ROOT)} names MCP tools the docs do not list: {', '.join(sorted(unknown))}")
    print("mcp ok: every tool named is in the published reference")


def package_specific_qa(project: str | None, tenant: str | None, names_only: bool) -> None:
    # The dashboard QA validates the templates and proves --strict refuses them
    # until their placeholders are resolved.
    dashboard_qa = SKILLS_DIR / "sm-dashboard-builder" / "scripts" / "qa_sm_dashboard_skill.py"
    if dashboard_qa.exists():
        run([sys.executable, str(dashboard_qa)])
        run([sys.executable, str(ROOT / "scripts" / "qa_connect_app.py")])

    live = ["--project", project] + (["--tenant", tenant] if tenant else []) if project else []
    analyst_qa = SKILLS_DIR / "sm-bigquery-analyst" / "scripts" / "qa_sm_bigquery_skill.py"
    if analyst_qa.exists():
        run([sys.executable, str(analyst_qa), *live])
    if project:
        run([sys.executable, str(ROOT / "scripts" / "qa_sql_examples.py"), *live, *(["--names-only"] if names_only else [])])

    pipeline_qa = SKILLS_DIR / "sm-pipeline-builder" / "scripts" / "qa_sm_pipeline_skill.py"
    if pipeline_qa.exists():
        run([sys.executable, str(pipeline_qa)])

    validation_qa = SKILLS_DIR / "sm-data-validation" / "scripts" / "qa_sm_data_validation_skill.py"
    if validation_qa.exists():
        run([sys.executable, str(validation_qa)])


def skill_cli_discovery() -> None:
    listed = subprocess.run(
        ["npx", "--yes", "skills", "add", ".", "--list"], cwd=ROOT, check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL
    ).stdout
    missing = [path.name for path in sorted(SKILLS_DIR.iterdir()) if (path / "SKILL.md").exists() and path.name not in listed]
    if missing:
        raise AssertionError(f"the skills CLI does not list: {', '.join(missing)}")
    print("skills CLI ok: lists every skill")


def cleanup_python_cache() -> None:
    for path in ROOT.glob("**/__pycache__"):
        if ".git" in path.parts:
            continue
        shutil.rmtree(path)
    pyc_files = [path for path in ROOT.glob("**/*.pyc") if ".git" not in path.parts]
    if pyc_files:
        raise AssertionError("Unexpected .pyc files remain: " + ", ".join(str(path) for path in pyc_files))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", help="Optional BigQuery project for live QA, such as sm-democo")
    parser.add_argument("--tenant", help="Shared-lane tenant id, with --project sourcemedium-bi")
    parser.add_argument("--names-only", action="store_true", help="Live SQL examples: dry-run only, no row requirement")
    parser.add_argument("--skip-cli-discovery", action="store_true", help="Skip what uses the network: the skills CLI, the plugin validator, and MCP tool names")
    args = parser.parse_args()

    atexit.register(cleanup_python_cache)
    quick_validate_skills()
    validate_json_files()
    validate_yaml_files()
    validate_text()
    validate_plugin()
    py_compile_scripts()
    package_specific_qa(args.project, args.tenant, args.names_only)
    if not args.skip_cli_discovery:
        skill_cli_discovery()
        validate_mcp_tool_names()
        if shutil.which("claude"):
            run(["claude", "plugin", "validate", "."])
    cleanup_python_cache()
    print("All skill QA passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
