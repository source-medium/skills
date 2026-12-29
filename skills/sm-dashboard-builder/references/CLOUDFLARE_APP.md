# Connect a Cloudflare App Without a Key

For an app the team already runs on Cloudflare Workers. Google recognizes that one Worker, so
there is no key to create, copy, store, or replace. The only step a person does with
SourceMedium is choose **Allow**.

Read `EXISTING_APP.md` first. It covers who may open the page and the query behind each chart.

## What You Need

- **The Worker is deployed** under the name it will keep. A new app can be an empty page for
  now. Renaming it later is fine. Deleting it and creating it again means connecting again.
- **Wrangler 4.173.0 or newer**, or `cf` 1.4.0 or newer, in the app. Older versions do not
  know this setting.
- **A sign-in to Cloudflare on this computer**: `npx wrangler login`, or
  `CLOUDFLARE_API_TOKEN` with permission to read Workers.
- **A person at this computer** who is an Admin or Editor in SourceMedium, can see every
  store, and can run SQL. Someone else cannot approve it from another computer.

## Connect It

1. From the app's folder, run this skill's script with the Worker's name:

   ```bash
   node <this skill's folder>/scripts/connect_cloudflare_app.mjs --name my-app
   ```

   It waits up to 10 minutes for the person, so run it in the background or raise your
   command time limit. If your sandbox blocks network or browser access, ask to run it
   outside the sandbox.
2. Tell the person that a SourceMedium page opened, that the app will be able to read every
   store in the workspace, and that they choose **Allow** if they agree. Never choose it for
   them. If no page opened, give them the link the script printed. If the page says it cannot
   be approved, stop the script. It waits for a click that will not come.
3. The script prints `vars` and `federated_credentials`. Merge them into the app's
   `wrangler.jsonc` and keep what is there. None of it is secret, so commit it. If the app
   deploys with a Wrangler environment, put both inside that environment: neither is
   inherited.
4. Deploy, then load a chart. A new approval takes a few minutes to start. Until then the
   call fails with `gcp_impersonation_denied`. Try again for up to 5 minutes before you change
   anything.

That error names a permission to add in Google Cloud, and Wrangler prints Google setup details
after a deploy. Skip both. SourceMedium has already done its own setup, for a different
identity than they name.

In `cloudflare.config.ts`, the same values go in `env`:

```ts
SM_WAREHOUSE: bindings.federatedCredential({
  provider: "gcp",
  workloadIdentityProvider: "projects/…/providers/…",
  serviceAccount: "…@….iam.gserviceaccount.com",
  scopes: ["https://www.googleapis.com/auth/bigquery"],
}),
```

A copy of SourceMedium's app template takes them in `worker-settings.json`. Its
[connection guide](https://github.com/source-medium/sm-app-template/blob/main/docs/connect.md)
shows where. If you copied only the template's data code into another app, also set the plain
variable `SM_WAREHOUSE_SIGN_IN` to `cloudflare`. Without it, that code asks for a key.

## Read the Warehouse

The binding has its own `fetch`. It signs each request, so the code never holds a token.
Google's client library is not needed. Call BigQuery's REST API:

```ts
const reply = await env.SM_WAREHOUSE.fetch(
  `https://bigquery.googleapis.com/bigquery/v2/projects/${env.BIGQUERY_JOB_PROJECT_ID}/queries`,
  {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      query: sql, // from this app's own list of charts, never from the browser
      useLegacySql: false,
      location: env.BIGQUERY_LOCATION,
      maximumBytesBilled: "50000000000",
      timeoutMs: 20000,
      parameterMode: "NAMED",
      queryParameters: [
        { name: "start_date", parameterType: { type: "DATE" }, parameterValue: { value: start } },
        { name: "end_date", parameterType: { type: "DATE" }, parameterValue: { value: end } },
      ],
    }),
  },
);
const result = await reply.json();
if (!reply.ok) throw new Error(`BigQuery refused the query: ${result.error?.status}`);
```

Four things to handle:

- **`jobComplete: false`** means the query is still running, not that it is empty. Read it
  from `/queries/{jobId}?location=…`, using the id in `jobReference`.
- **`pageToken`** means there are more rows. Aggregate in SQL so one page is enough, or read
  every page.
- **Every value is text or null.** Rows look like `{ f: [{ v: "12.5" }] }`, in the order of
  `schema.fields`. Convert numbers before you chart them.
- **An error is not zero.** Show it on that chart.

The template's
[`bigquery-rest.server.ts`](https://github.com/source-medium/sm-app-template/blob/main/src/lib/data/bigquery-rest.server.ts)
handles all four.

## On Your Computer and in Previews

Google accepts only the deployed Worker, so `wrangler dev` and preview URLs cannot use this
binding.

- **On a computer**, put the call to BigQuery behind one function. In development, send the
  request with a token from the person's own Google sign-in, if they can already read the
  warehouse: `gcloud auth print-access-token`. Keep that path out of the deployed code.
  Otherwise use saved sample rows.
- **In a preview**, use sample rows, or create a separate key for previews as
  `EXISTING_APP.md` describes.

## If Something Goes Wrong

| What you see | What it means |
|---|---|
| The script says Cloudflare did not find the Worker | It is not deployed yet, or the name differs. A Wrangler environment adds its own name |
| **Setup could not be verified**, after Allow | Google was slow to answer. Run the script again. The person chooses **Allow** again, and it picks up where it stopped |
| **No workspace to connect** on the page | This person cannot approve it. Ask a workspace Admin |
| **Not available here yet** on the page | Stop the script, and use a key, as `EXISTING_APP.md` describes |
| `gcp_impersonation_denied`, soon after Allow | Google has not caught up. Wait and try again |
| `gcp_impersonation_denied`, later on, or `UNAUTHENTICATED` from BigQuery | The access was revoked, or the Worker was deleted and created again. Ask the person before you run the script again |
| `gcp_exchange_denied` | The call came from a preview, or from a Worker on another Cloudflare account |
| `accessDenied` from BigQuery | The query names a table this app may not read |

Running the script again for the same Worker is safe, and returns the same settings. After its
access was revoked, or the Worker was deleted and created again, it returns new ones. Replace
the old settings with them and deploy.

## Replace a Key the App Already Uses

Connect and deploy as above, and move each query to the binding. When every chart loads
without the key, tell the person they can delete the key from Cloudflare and revoke it in
**Dashboards**. Both work side by side until then.

## Turn It Off

An Admin or Editor revokes it in **Dashboards → Run it yourself → Your own app on
Cloudflare**. Reads stop within a few minutes.
