# BigQuery Access Request Template

Use this when a user cannot reach SourceMedium data.

## Two Ways In

- **Through SourceMedium, on every plan**: the SourceMedium MCP, signed in with
  the user's SourceMedium account. It needs no BigQuery permissions. Agency
  (partner) access works this way too.
- **Direct warehouse access, on every plan**: the user's own Google account
  querying BigQuery. On Foundation it is query-only access to the workspace's
  own datasets in the shared project (`sourcemedium-bi`). On Pro it reaches the
  dedicated project, and the customer's service accounts can be granted too.

## How Direct Access Is Granted

SourceMedium grants it from membership in the customer's SourceMedium
workspace, on Foundation and Pro alike. The customer's own Google Cloud admin
cannot grant it to people.

- **Who gets it**: accepted, direct members of the workspace.
- **Which identity**: the Google account whose email matches the workspace
  membership.
- **What it includes**:
  - Foundation: every role can query the workspace's datasets in the shared
    project (including its selected raw tables). Nobody can create datasets
    there, so joins to the customer's own tables happen outside the warehouse.
  - Pro: viewers read SourceMedium's datasets and run queries; editors and
    admins can also create their own datasets in the project; admins can grant
    the customer's own service accounts.
  - Either plan: finance and payroll raw tables (`sm_restricted`) only for
    Admins and the teammates an Admin allows.
- **How fast**: usually within minutes of accepting the invitation.

## What To Do

1. **With agency access**: connect the SourceMedium MCP to the agent
   (https://docs.sourcemedium.com/ai-analyst/connect-an-ai-assistant). The MCP
   is also the first route on every plan.
2. **Not a member yet**: ask a workspace admin (or editor) to invite you,
   using the Google account you will sign in to `gcloud` with. Accept the
   invitation.
3. **A member, but queries fail**: confirm `gcloud auth list` shows that same
   account, wait a few minutes after accepting, then rerun
   `python scripts/sm_bq_doctor.py --project <project>`. On Foundation the
   project is `sourcemedium-bi`; add `--tenant <tenant>` if the doctor cannot
   tell which datasets are yours.
4. **Finance and payroll tables refused**: ask a workspace Admin to allow
   Finance and payroll data for you under Team → Data access.
5. **Still failing**: send SourceMedium support the doctor output, the exact
   error, and any MCP `request_id`.

## Copy/paste message for a workspace admin

```text
Subject: SourceMedium workspace invitation for BigQuery analysis

Hi,

Please invite me to our SourceMedium workspace so I can query our SourceMedium
data in BigQuery:

- Google account: <your Google account email>
- Role: Viewer (or Editor if I need to create my own datasets, on Pro)

SourceMedium grants BigQuery access automatically to accepted members; no
Google Cloud change is needed on our side.

Thanks.
```

## Copy/paste message for SourceMedium support

```text
Subject: BigQuery access not working

Workspace: <workspace name>
Google account: <your Google account email>
Project tried: <project>
Doctor output and exact error:
<paste here>
```

## Success Criteria

- Through the MCP: `get_data_context` returns the warehouse and its datasets.
- Directly: `python scripts/sm_bq_doctor.py --project <project>` passes and
  prints your dataset names.
