#!/usr/bin/env python3
"""QA for the SourceMedium Pipeline Builder skill package. Offline, writes nothing."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import re
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
LOADER = ROOT / "assets" / "load_source.py"
UTC = timezone.utc

# The package must never carry a secret's value.
CREDENTIAL_PATTERNS = (
    ("Shopify access token", re.compile(r"shp(at|ss|ca|pa)_[A-Za-z0-9]{16,}")),
    ("Anthropic API key", re.compile(r"sk-ant-[A-Za-z0-9_-]{16,}")),
    ("OpenAI-style API key", re.compile(r"\bsk-[A-Za-z0-9]{20,}")),
    ("Stripe key", re.compile(r"\b[rsp]k_(live|test)_[A-Za-z0-9]{16,}")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("GitHub token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("GitLab token", re.compile(r"\bglpat-[A-Za-z0-9_-]{16,}")),
    ("AWS access key id", re.compile(r"\b(AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("Google API key", re.compile(r"\bAIza[A-Za-z0-9_-]{35}\b")),
    ("Google OAuth token", re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}")),
    ("JSON Web Token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.")),
    ("Authorization header value", re.compile(r"\bBearer\s+[A-Za-z0-9_.=-]{16,}")),
    ("SendGrid key", re.compile(r"\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}")),
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
)


def check(name: str, passed: bool, detail: str = "") -> bool:
    print(f"{'PASS' if passed else 'FAIL'} {name}")
    if not passed and detail:
        print(f"  {detail}")
    return passed


def validate_skill_md() -> bool:
    text = (ROOT / "SKILL.md").read_text()
    frontmatter = text.split("---", 2)[1]
    return all([
        check("name matches directory", "name: sm-pipeline-builder" in frontmatter),
        check("description routes away from analysis", "sm-bigquery-analyst" in frontmatter),
        check("description routes away from dashboards", "sm-dashboard-builder" in frontmatter),
        check("body leads to the loader", "assets/load_source.py" in text),
    ])


def validate_reference_routing() -> bool:
    """Every reference file is routed to from SKILL.md, and every routed path exists."""
    text = (ROOT / "SKILL.md").read_text()
    on_disk = {path.name for path in (ROOT / "references").glob("*.md")}
    routed = set(re.findall(r"references/([A-Za-z0-9_]+\.md)", text))
    ok = check(
        "every reference file is routed from SKILL.md",
        on_disk <= routed,
        f"orphaned: {sorted(on_disk - routed)}",
    )
    ok = check(
        "every routed reference file exists",
        routed <= on_disk,
        f"dangling: {sorted(routed - on_disk)}",
    ) and ok

    # Internal asset/script paths named anywhere in the package must resolve.
    dangling: list[str] = []
    for path in sorted(ROOT.rglob("*")):
        if path.is_dir() or path.suffix not in (".md", ".yaml", ".json"):
            continue
        # Skip paths qualified by another skill's directory (sm-dashboard-builder/assets/...).
        pattern = r"(?<![\w/-])(?:assets|scripts|evals)/[A-Za-z0-9_./-]+"
        for ref in re.findall(pattern, path.read_text()):
            target = ref.rstrip(".,;:)")
            if not (ROOT / target).exists():
                dangling.append(f"{path.relative_to(ROOT)} -> {target}")
    return check("no dangling asset/script paths", not dangling, "; ".join(dangling)) and ok


def validate_no_secrets() -> bool:
    hits = [
        f"{path.relative_to(ROOT)} ({label})"
        for path in sorted(ROOT.rglob("*"))
        if path.is_file() and path != Path(__file__).resolve() and path.suffix != ".pyc"
        for label, pattern in CREDENTIAL_PATTERNS
        if pattern.search(path.read_text(encoding="utf-8"))
    ]
    return check("no credential values in package", not hits, f"found in: {hits}")


def validate_evals() -> bool:
    data = json.loads((ROOT / "evals" / "evals.json").read_text())
    examples = data.get("examples", [])
    triggers = [e for e in examples if e.get("should_trigger")]
    negatives = [e for e in examples if not e.get("should_trigger")]
    ok = check("evals have trigger cases", len(triggers) >= 3, f"got {len(triggers)}")
    ok = check("evals have negative cases", len(negatives) >= 3, f"got {len(negatives)}") and ok
    shaped = all(
        isinstance(e.get("prompt"), str) and isinstance(e.get("expectations"), list) and e["expectations"]
        for e in examples
    )
    return check("every eval has a prompt and expectations", shaped) and ok


class FakeNotFound(Exception):
    """Stands in for google.api_core.exceptions.NotFound."""


class FakeBigQuery:
    """Stands in for the client: remembers every write, and holds one newest time."""

    def __init__(self, newest: datetime | None, *, missing_dataset: bool = False):
        self.newest = newest
        self.missing_dataset = missing_dataset
        self.writes, self.loaded, self.params = [], [], {}

    def get_table(self, _table):
        if self.missing_dataset or self.newest is None:
            raise FakeNotFound("table or dataset not found")
        return types.SimpleNamespace(table_id="points")

    def query(self, sql, job_config=None):
        row = types.SimpleNamespace(t=self.newest, n=1, ids=1, newest=self.newest)
        if "MERGE" in sql:
            self.writes.append("merge")
            self.params = job_config.query_parameters
        stats = types.SimpleNamespace(inserted_row_count=1, updated_row_count=0, deleted_row_count=0)
        return types.SimpleNamespace(result=lambda: [row], dml_stats=stats)

    def create_table(self, _table, exists_ok=False):
        self.writes.append("create")

    def load_table_from_json(self, rows, _table, job_config=None):
        self.writes.append("load")
        self.loaded = rows
        return types.SimpleNamespace(result=lambda: None)

    def delete_table(self, _table, not_found_ok=False):
        self.writes.append("clean up")


def load_loader():
    """Import the example without its two packages, which only a real run needs."""
    bigquery = types.ModuleType("google.cloud.bigquery")
    for name in ("SchemaField", "LoadJobConfig", "TimePartitioning"):
        setattr(bigquery, name, lambda *a, **k: None)
    bigquery.Table = lambda *a, **k: types.SimpleNamespace()
    bigquery.ScalarQueryParameter = lambda name, _type, value: (name, value)
    bigquery.QueryJobConfig = lambda **k: types.SimpleNamespace(**k)
    cloud = types.ModuleType("google.cloud")
    cloud.bigquery = bigquery
    exceptions = types.ModuleType("google.api_core.exceptions")
    exceptions.NotFound = FakeNotFound
    api_core = types.ModuleType("google.api_core")
    api_core.exceptions = exceptions
    fakes = {
        "google": types.ModuleType("google"),
        "google.api_core": api_core,
        "google.api_core.exceptions": exceptions,
        "google.cloud": cloud,
        "google.cloud.bigquery": bigquery,
    }
    for name in ("requests", "requests.adapters", "urllib3", "urllib3.util", "urllib3.util.retry"):
        fakes[name] = types.ModuleType(name)
    fakes["requests.adapters"].HTTPAdapter = fakes["urllib3.util.retry"].Retry = object
    spec = importlib.util.spec_from_file_location("load_source", LOADER)
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, fakes):
        spec.loader.exec_module(module)
    return module, bigquery


def validate_loader() -> bool:
    module, bigquery = load_loader()
    module.TABLE = "acme-warehouse.loyalty_raw.points"

    def run(records, newest=None, argv=(), missing_dataset=False, **settings):
        """Return what the run exited with (None when it finished), the client, and the window read."""
        client, seen = FakeBigQuery(newest, missing_dataset=missing_dataset), []

        def fetch(since, until):
            seen.append((since, until))
            for record in records:
                if isinstance(record, Exception):
                    raise record
                yield record

        bigquery.Client = lambda project: client
        with mock.patch.multiple(module, fetch=fetch, **settings), mock.patch.object(sys, "argv", ["load", *argv]):
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    module.main()
                    outcome = None
                except (SystemExit, ConnectionError) as exc:
                    outcome = str(exc) or "exit"
        return outcome, client, seen

    good = ("a1", "2026-01-05T00:00:00Z", {"amount": "19.99"})
    newest = datetime(2026, 1, 10, tzinfo=UTC)
    results = []

    outcome, client, seen = run([good])
    results.append(check("a first load starts at START and merges once", outcome is None and seen[0][0] == module.START and client.writes == ["create", "create", "load", "merge", "clean up"], f"{outcome} {client.writes}"))
    results.append(check("the record is loaded whole", client.loaded[0]["payload"] == {"amount": "19.99"} and client.loaded[0]["id"] == "a1"))
    _, _, seen = run([good], newest=newest)
    results.append(check("the next load starts at the newest row less the overlap", seen[0][0] == newest - module.OVERLAP, str(seen)))
    _, _, seen = run([good], newest=datetime.now(UTC) + timedelta(days=900))
    results.append(check("a row dated in the future does not skip the present", seen[0][0] < datetime.now(UTC), str(seen)))
    for name, records in (
        ("a failure on a later page writes nothing", [good, ConnectionError("page 2")]),
        ("an empty source fails and writes nothing", []),
        ("a record with no id fails and writes nothing", [good, (None, "2026-01-05", {})]),
    ):
        outcome, client, _ = run(records)
        results.append(check(name, outcome is not None and not client.writes, f"{outcome} {client.writes}"))
    outcome, client, _ = run([good], argv=["--dry-run"])
    results.append(check("a dry run writes nothing", outcome is None and not client.writes, str(client.writes)))
    outcome, client, seen = run([good], argv=["--dry-run"], missing_dataset=True)
    results.append(
        check(
            "a dry run before dataset creation starts at START and writes nothing",
            outcome is None and seen[0][0] == module.START and not client.writes,
            f"{outcome} {seen} {client.writes}",
        )
    )
    outcome, client, _ = run([], ALLOW_EMPTY=True)
    results.append(check("an empty incremental feed can succeed without writes", outcome is None and not client.writes, str(outcome)))
    outcome, client, _ = run([], ALLOW_EMPTY=True, ROWS_CAN_VANISH=True)
    results.append(check("an empty replacement cannot silently keep old rows", "ROWS_CAN_VANISH" in str(outcome) and not client.writes, str(outcome)))
    outcome, client, _ = run([("a1", "2026-01-05", {})], argv=["--since", "2026-01-01", "--until", "2026-02-01"], ROWS_CAN_VANISH=True)
    window = [("since", datetime(2026, 1, 1, tzinfo=UTC)), ("until", datetime(2026, 2, 1, tzinfo=UTC))]
    results.append(check("vanished rows are deleted only inside the window read", outcome is None and client.params == window, f"{outcome} {client.params}"))
    results.append(check("rows are never deleted unless asked", "DELETE" not in module.merge_sql("t", "s", False)))
    for table in ("acme.sm_transformed_v2.x", "acme.acme_sm_views.x", "acme.smdelivery_staging.x", "acme._scratch.x", "sourcemedium-bi.mine.x", "your-project.mine.x"):
        outcome, client, _ = run([good], TABLE=table)
        results.append(check(f"refuses {table}", outcome is not None and not client.writes, str(outcome)))
    return all(results)


def main() -> int:
    checks = [validate_skill_md(), validate_reference_routing(), validate_no_secrets(), validate_evals(), validate_loader()]
    print(f"\n{'PASS' if all(checks) else 'FAIL'} qa_sm_pipeline_skill")
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
