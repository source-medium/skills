# /// script
# requires-python = ">=3.11"
# dependencies = ["google-cloud-bigquery>=3,<4", "requests>=2,<3"]
# ///
"""Load one outside source into BigQuery, one raw row per record.

Copy this file for each source. Change SETTINGS and fetch(). The rest stays the same. It
runs on any machine or scheduler that has Python:

    uv run load_source.py --dry-run                                fetch and count, write nothing
    uv run load_source.py                                          carry on from the last load
    uv run load_source.py --since 2025-01-01 --until 2025-02-01    one window of history

It signs in to BigQuery with GOOGLE_APPLICATION_CREDENTIALS, or your own gcloud login.
A run that fails exits non-zero and leaves the table as it was. Running it twice changes nothing.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone

import requests
from google.api_core.exceptions import NotFound
from google.cloud import bigquery
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ---------------------------------------------------------------- SETTINGS: change these
TABLE = "your-project.loyalty_raw.point_transactions"
API_URL = "https://api.example.com/v1/transactions"
START = datetime(2025, 1, 1, tzinfo=timezone.utc)  # how far back the first load goes
OVERLAP = timedelta(days=3)  # read this much again each run, to catch late changes
# True when the source recalculates past days and can drop rows, as ad platforms do. Then
# source_time is the report date, OVERLAP is how far back it recalculates, and rows the
# source no longer returns for those days are deleted.
ROWS_CAN_VANISH = False
ALLOW_EMPTY = False  # Incremental feeds only. A replacement window needs a verified snapshot.
MAX_BYTES_BILLED = 20 * 1024**3


def fetch(since: datetime, until: datetime):
    """Yield (id, source_time, record) for everything changed from since up to until.

    Change this for the source. Raise on anything unexpected: a page that is skipped
    quietly is data lost quietly.
    """
    session = requests.Session()
    retry = Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["Authorization"] = f"Bearer {os.environ['SOURCE_API_KEY']}"
    params = {"updated_since": since.isoformat(), "updated_before": until.isoformat(), "limit": 200}
    while True:
        response = session.get(API_URL, params=params, timeout=60)
        response.raise_for_status()
        page = response.json(parse_float=str)  # keeps 19.99 exact, never a float
        for record in page["data"]:
            yield record["id"], record["updated_at"], record
        if not page.get("next_cursor"):
            return
        params["cursor"] = page["next_cursor"]


# ---------------------------------------------------------------- the same for every source
SCHEMA = [
    ("id", "STRING", "REQUIRED"),
    ("source_time", "TIMESTAMP", "REQUIRED"),
    ("payload", "JSON", "REQUIRED"),
    ("loaded_at", "TIMESTAMP", "REQUIRED"),
]


def check_target(table: str) -> None:
    """Refuse a dataset SourceMedium manages: it replaces those tables."""
    parts = table.split(".")
    if len(parts) != 3 or parts[0] == "your-project":
        sys.exit("Set TABLE to your own project.dataset.table.")
    if re.match(r"sm_|smdelivery_|_", parts[1]) or "_sm_" in parts[1] or parts[0] == "sourcemedium-bi":
        sys.exit(f"{parts[1]} belongs to SourceMedium. Use a dataset of your own.")


def as_utc(value) -> datetime:
    """Accept a datetime, a time such as 2026-12-01T05:00:00Z, or a plain date."""
    time = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    return time if time.tzinfo else time.replace(tzinfo=timezone.utc)


def merge_sql(table: str, staging: str, rows_can_vanish: bool) -> str:
    vanished = (
        "WHEN NOT MATCHED BY SOURCE AND T.source_time >= @since AND T.source_time < @until THEN DELETE"
        if rows_can_vanish
        else ""
    )
    return f"""
MERGE `{table}` T
USING (
  SELECT * FROM `{staging}`
  QUALIFY ROW_NUMBER() OVER (PARTITION BY id ORDER BY source_time DESC) = 1
) S
ON T.id = S.id
WHEN MATCHED AND S.source_time >= T.source_time THEN
  UPDATE SET source_time = S.source_time, payload = S.payload, loaded_at = S.loaded_at
WHEN NOT MATCHED BY TARGET THEN
  INSERT (id, source_time, payload, loaded_at) VALUES (id, source_time, payload, loaded_at)
{vanished}"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--since", type=as_utc, help="Start of the window, YYYY-MM-DD.")
    parser.add_argument("--until", type=as_utc, help="End of the window, not included.")
    parser.add_argument("--dry-run", action="store_true", help="Fetch and count. Write nothing.")
    args = parser.parse_args()
    check_target(TABLE)

    client = bigquery.Client(project=TABLE.split(".")[0])

    def query(sql: str, **params: datetime):
        config = bigquery.QueryJobConfig(
            maximum_bytes_billed=MAX_BYTES_BILLED,
            query_parameters=[bigquery.ScalarQueryParameter(k, "TIMESTAMP", v) for k, v in params.items()],
        )
        job = client.query(sql, job_config=config)
        job.result()
        return job

    schema = [bigquery.SchemaField(*field) for field in SCHEMA]
    now = datetime.now(timezone.utc)
    until = args.until or now
    since = args.since
    if since is None:
        # The table itself is the bookmark, so it can never be ahead of the data.
        try:
            client.get_table(TABLE)
            exists = True
        except NotFound:
            exists = False
        newest = next(iter(query(f"SELECT MAX(source_time) AS t FROM `{TABLE}`").result())).t if exists else None
        since = min(newest, now) - OVERLAP if newest else START

    rows = []
    for key, source_time, record in fetch(since, until):
        if key in (None, "") or not source_time:
            sys.exit(f"A record has no id or time, so it cannot be loaded safely: id={key!r}")
        rows.append({"id": str(key), "source_time": as_utc(source_time).isoformat(), "payload": record, "loaded_at": now.isoformat()})
    print(f"Fetched {len(rows)} rows from {since:%Y-%m-%d %H:%M} to {until:%Y-%m-%d %H:%M} UTC")
    if not rows and ROWS_CAN_VANISH:
        sys.exit("Empty replacement with ROWS_CAN_VANISH. Nothing was written. Verify the source window before removing any rows.")
    if not rows and not ALLOW_EMPTY:
        sys.exit("The source returned nothing. Nothing was written. Find out why before trusting it.")
    if args.dry_run or not rows:
        return

    target = bigquery.Table(TABLE, schema=schema)
    target.time_partitioning = bigquery.TimePartitioning(field="source_time", type_="MONTH")
    target.clustering_fields = ["id"]
    client.create_table(target, exists_ok=True)

    staging = f"{TABLE}__loading_{uuid.uuid4().hex[:8]}"
    side = bigquery.Table(staging, schema=schema)
    side.expires = now + timedelta(hours=6)
    client.create_table(side)
    try:
        client.load_table_from_json(rows, staging, job_config=bigquery.LoadJobConfig(schema=schema)).result()
        window = {"since": since, "until": until} if ROWS_CAN_VANISH else {}
        stats = query(merge_sql(TABLE, staging, ROWS_CAN_VANISH), **window).dml_stats
    finally:
        client.delete_table(staging, not_found_ok=True)

    print(f"Added {stats.inserted_row_count}, updated {stats.updated_row_count}, deleted {stats.deleted_row_count}")
    check = next(iter(query(f"SELECT COUNT(*) AS n, COUNT(DISTINCT id) AS ids, MAX(source_time) AS newest FROM `{TABLE}`").result()))
    print(f"{TABLE} now has {check.n} rows, newest {check.newest}")
    if check.n != check.ids:
        sys.exit(f"{check.n - check.ids} duplicate ids in {TABLE}")


if __name__ == "__main__":
    main()
