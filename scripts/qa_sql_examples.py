#!/usr/bin/env python3
"""Check every SQL and query_metrics example the skills ship against a live warehouse.

Each example is dry-run (it must parse as a SELECT over real tables and
columns) and then executed under a bytes cap; its first row must carry at least
one non-NULL, non-zero value.
That catches a wrong column, a table that does not exist, and a filter
constant that matches nothing, none of which a package-shape check can see.

Examples use lane-neutral names, which this script resolves the same way the
analyst scripts do:

    `<project>.<sm_transformed_v2>.obt_orders`

`<filter:some_metric>` stands for that metric's filter in the live catalog, so
an example never carries its own copy of a definition SourceMedium can change.

Examples that name operator-owned tables (`<your_project>`, `<join_key>`, ...)
cannot run here and are skipped by name.

A ```json example with `metrics` is a query_metrics call. Its metrics must be in the
live catalog, and its columns must be on every table they read. Reported order
totals also take the columns of `obt_orders`.

    python scripts/qa_sql_examples.py --project sm-democo
    python scripts/qa_sql_examples.py --project sourcemedium-bi --tenant <tenant> --names-only

Use --names-only (dry-run only) against a tenant whose data is sparse: it still
proves every table, column, and dataset name resolves on that layout.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "sm-bigquery-analyst" / "scripts"))

from sm_bq_common import BqError, dry_run, execute, resolve_layout  # noqa: E402

PLACEHOLDER_RE = re.compile(r"<[a-z_][a-z0-9_]*>")
FILTER_RE = re.compile(r"<filter:([a-z0-9_]+)>")
# Names an operator fills in from their own warehouse. An example that uses one
# has nothing to run against here. Any other unresolved name is a bug.
OPERATOR_PLACEHOLDERS = {
    "<your_project>", "<your_dataset>", "<your_table>", "<join_key>", "<dim_col>", "<metric>",
    "<custom_metric>", "<store_col>", "<source_system_col>", "<order_id_col>", "<sm_store_id>",
    "<order_id>",
}
MAX_BYTES = 2 * 1024**3
# The demo warehouse is not published by the jobs that write this log, so it
# holds no success rows. Its examples are dry-run there, never row-checked.
NO_ROWS_IN_DEMO = {"obt_data_movement_job_logs_v1"}
WORKERS = 6
# Reported totals that query_metrics adds up from orders when a call names a
# column only `obt_orders` has.
SPLIT_BY_ORDERS = {
    "order_count_summary", "order_gross_revenue_summary", "order_discounts_summary",
    "order_gross_revenue_after_discounts_summary", "order_refunds_summary",
    "order_net_revenue_summary", "average_order_value_net_summary",
}


def sql_examples() -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for path in sorted((ROOT / "skills").rglob("*")):
        rel = path.relative_to(ROOT)
        if path.suffix == ".md":
            text = path.read_text(encoding="utf-8")
            for i, block in enumerate(re.findall(r"```sql\n(.*?)```", text, re.DOTALL)):
                for j, stmt in enumerate(split_statements(block)):
                    found.append((f"{rel} sql block {i + 1}.{j + 1}", stmt))
        elif path.suffix == ".json":
            for where, sql in json_sql(json.loads(path.read_text(encoding="utf-8")), ""):
                found.append((f"{rel}:{where}", sql))
    return found


def json_sql(node: object, where: str):
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("sql", "native_sql") and isinstance(value, str):
                yield f"{where}.{key}", value
            else:
                yield from json_sql(value, f"{where}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from json_sql(value, f"{where}[{i}]")


def split_statements(block: str) -> list[str]:
    # A block holds one query, or several separated by `;` or by a blank line
    # before a `--` comment header.
    statements = []
    for part in re.split(r";\s*\n|\n\s*\n(?=\s*--)", block):
        body = re.sub(r"--.*?$", "", part, flags=re.MULTILINE).strip().rstrip(";")
        # A view or table example is checked by the query it saves. Nothing is created.
        # One that reads an earlier step's table (no backticks) has nothing to check alone.
        saved = re.sub(r"^CREATE\b.*?\bAS\s+(?=(?:SELECT|WITH)\b)", "", body, flags=re.IGNORECASE | re.DOTALL)
        if saved != body and "`" not in saved:
            continue
        body = saved
        if re.match(r"^(SELECT|WITH)\b", body, re.IGNORECASE) and re.search(r"\bFROM\b", body, re.IGNORECASE):
            statements.append(body)
    return statements


def metric_filters(project: str, location: str | None, catalog: str, names: set[str]) -> dict[str, str]:
    if not names:
        return {}
    listed = ", ".join(f"'{name}'" for name in sorted(names))
    rows, _ = execute(
        project, location,
        f"SELECT metric_name, filter_condition FROM `{catalog}` WHERE metric_name IN ({listed})",
        max_bytes_billed=MAX_BYTES, max_rows=1000,
    )
    return {row["metric_name"]: row["filter_condition"] for row in rows if row["filter_condition"]}


def metric_calls() -> list[tuple[str, dict]]:
    found: list[tuple[str, dict]] = []
    for path in sorted((ROOT / "skills").rglob("*.md")):
        for i, block in enumerate(re.findall(r"```json\n(.*?)```", path.read_text(encoding="utf-8"), re.DOTALL)):
            call = json.loads(block)
            if "metrics" in call:
                found.append((f"{path.relative_to(ROOT)} json block {i + 1}", call))
    return found


def tables_read(catalog: dict[str, dict], names: list[str]) -> dict[str, set[str]]:
    """Every table these metrics read, through their aliases and the metrics they are built on,
    each with the metrics that read it."""
    tables: dict[str, set[str]] = {}
    seen, queue = set(), list(names)
    while queue:
        name = queue.pop()
        if name in seen or name not in catalog:
            continue
        seen.add(name)
        row = catalog[name]
        if row["preferred_metric_name"] in catalog:
            queue.append(row["preferred_metric_name"])
            continue
        # A metric built from several tables names no one table: "Multiple models".
        if re.fullmatch(r"\w+", row["underlying_model"] or ""):
            tables.setdefault(row["underlying_model"], set()).add(name)
        queue.extend(re.findall(r"\w+", row["dependent_metrics"] or ""))
    return tables


def check_metric_calls(project: str, location: str | None, datasets: dict[str, str]) -> list[str]:
    """Return one failure message per query_metrics example the catalog would refuse."""
    calls = metric_calls()
    rows, _ = execute(
        project, location,
        "SELECT metric_name, preferred_metric_name, underlying_model, dependent_metrics "
        f"FROM `{project}.{datasets['sm_metadata']}.dim_semantic_metric_catalog`",
        max_bytes_billed=MAX_BYTES, max_rows=1000,
    )
    catalog = {row["metric_name"]: row for row in rows}
    failures = []
    for where, call in calls:
        missing = [name for name in call["metrics"] if name not in catalog]
        if missing:
            failures.append(f"FAIL {where}\n  not in the catalog: {', '.join(missing)}")
            continue
        columns = [*call.get("group_by", []), *(f["column"] for f in call.get("filters", []))]
        select = f"SELECT {', '.join(columns)} FROM `{project}.{datasets['sm_transformed_v2']}."
        try:
            for table, metrics in sorted(tables_read(catalog, call["metrics"]).items()) if columns else []:
                try:
                    dry_run(project, location, f"{select}{table}`")
                except BqError:
                    if not metrics <= SPLIT_BY_ORDERS:
                        raise
                    dry_run(project, location, f"{select}obt_orders`")
        except BqError as exc:
            failures.append(f"FAIL {where}\n  {str(exc).splitlines()[-1][:400]}")
    print(f"{len(calls) - len(failures)} of {len(calls)} query_metrics examples match the catalog")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", required=True, help="Warehouse project to test against.")
    parser.add_argument("--tenant", help="Shared-lane tenant id.")
    parser.add_argument("--location")
    parser.add_argument("--names-only", action="store_true", help="Dry-run only; do not require rows.")
    args = parser.parse_args()

    layout = resolve_layout(args.project, args.location, tenant=args.tenant)
    names = {"<project>": args.project, "<store_timezone>": "America/New_York", **{f"<{k}>": v for k, v in layout["datasets"].items()}}
    mode = "dry-run only" if args.names_only else "dry-run and execute"
    print(f"SQL examples against {args.project} ({layout['lane']} lane, {mode})")

    examples = sql_examples()
    filters = metric_filters(
        args.project, args.location, f"{args.project}.{layout['datasets']['sm_metadata']}.dim_semantic_metric_catalog",
        {name for _, sql in examples for name in FILTER_RE.findall(sql)},
    )

    def check(example: tuple[str, str]) -> tuple[str, str]:
        """Return the outcome (passed, skipped, or failed) and what to print."""
        where, sql = example
        if "..." in sql:
            return "skipped", ""
        # Metabase native SQL carries template variables; give them a sample window.
        resolved = sql.replace("{{start_date}}", "DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)").replace("{{end_date}}", "CURRENT_DATE()")
        for placeholder, value in names.items():
            resolved = resolved.replace(placeholder, value)
        unknown = {name for name in FILTER_RE.findall(resolved) if name not in filters}
        if unknown:
            return "failed", f"FAIL {where}\n  the catalog publishes no filter for: {', '.join(sorted(unknown))}"
        resolved = FILTER_RE.sub(lambda match: f"({filters[match.group(1)]})", resolved)
        leftover = set(PLACEHOLDER_RE.findall(resolved))
        if leftover - OPERATOR_PLACEHOLDERS:
            return "failed", f"FAIL {where}\n  unknown placeholder(s): {', '.join(sorted(leftover - OPERATOR_PLACEHOLDERS))}"
        if leftover:
            return "skipped", ""
        try:
            estimate = dry_run(args.project, args.location, resolved)
            if estimate["statement_type"] != "SELECT":
                raise BqError(f"statement type {estimate['statement_type']}")
            if args.names_only or (args.project == "sm-democo" and any(name in resolved for name in NO_ROWS_IN_DEMO)):
                return "passed", ""
            rows, _ = execute(args.project, args.location, resolved, max_bytes_billed=MAX_BYTES, max_rows=1)
            # A scalar aggregate returns one row even when its filter matches
            # nothing, so the row must also carry a non-NULL, non-zero value.
            if not rows or not any(v not in (None, "0", "0.0", 0) for v in rows[0].values()):
                raise BqError("returned no rows or only NULL/zero: a filter constant or table matches nothing here")
        except BqError as exc:
            return "failed", f"FAIL {where}\n  {str(exc).splitlines()[-1][:400]}"
        return "passed", ""

    # Each example waits on BigQuery, so run a few at once.
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(check, examples))
    for _, message in results:
        if message:
            print(message)
    outcomes = Counter(outcome for outcome, _ in results)
    passed, failures, skipped = outcomes["passed"], outcomes["failed"], outcomes["skipped"]

    print(f"\n{passed} passed, {failures} failed, {skipped} skipped (operator-owned or illustrative)")
    call_failures = check_metric_calls(args.project, args.location, layout["datasets"])
    for message in call_failures:
        print(message)
    return 1 if failures or call_failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
