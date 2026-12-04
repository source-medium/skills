# Shopify Raw Export

How to get Shopify's own numbers at order grain, what those numbers mean,
and how they map to SourceMedium columns. The same ShopifyQL query runs
through the SourceMedium MCP or in the Analytics editor; prefer either over
the admin Orders CSV.

| Source | Grain | Matches the number operators quote? | Net sales exact? |
|---|---|---|---|
| ShopifyQL `sales` through `run_shopifyql_report` (SourceMedium MCP) | one row per order per day, paged with `LIMIT` and `OFFSET` | yes, it reads Shopify Analytics data, the data behind Shopify's own reports | yes |
| ShopifyQL `sales` exploration (Analytics) | one row per order (with `GROUP BY order_id`) | yes, it is the same engine as the Analytics dashboards | yes |
| Admin Orders page CSV | one row per **line item** | no, it is a different basis (created time, includes test and unpaid) | approximate |

## Access and plan

- Analytics explorations (the ShopifyQL editor) are available on every
  Shopify plan. Only cross-store analytics is restricted to Plus and
  Enterprise organizations, and this skill never needs it.
- The staff permission is **Reports**, in the Analytics section of store
  permissions: it "allows users to view and create reports". There is no
  separate permission for exporting a report; **Dashboards** alone (Overview
  and Live View) is not enough.
- The Orders page export needs the **Orders** permission plus its distinct
  **Export** permission ("allows users to export orders").
- Through the SourceMedium MCP, no staff permission is involved:
  `run_shopifyql_report` needs the store connection's `read_reports`
  permission, which a store connected before November 2026 gains by
  reconnecting Shopify in SourceMedium.
- Two-step authentication: Shopify does not document when a code is
  prompted; on the verification run the admin asked for one right after the
  account picker. Plus organizations can require a secure sign-in method
  for all users. The human answers the challenge; the agent never handles
  codes.

## Shopify Analytics semantics

These definitions are Shopify's, from its sales-report and ShopifyQL schema
pages (links at the end of this file). They decide what you can compare to
what. Where a statement comes from observation rather than the docs, it
says so.

- **Gross sales** = product price × quantity, before discounts. Excludes
  taxes, shipping, duties, and fees. Selling a gift card product is excluded
  from every sales report; paying with a gift card is included at full value.
- **Discounts** = line and order discounts, shown **negative** in ShopifyQL
  output (observed on live rows; the docs state the sign only for reversals).
- **Sales reversals** (`sales_reversals`; `returns` and the whole `*_returns`
  metric family are deprecated since 2026-10 and still run with a warning) =
  value removed through refunds, returns, cancellations, or edits, shown
  **negative** on the day the reversal was processed, under the original
  order id. A refund of an order sold before the window therefore shows up
  as its own row with gross 0 and `orders` 0. A refund that is still pending
  can show as a positive amount until it completes.
- **Net sales** = gross sales − discounts − sales reversals (with the signs
  above, gross + discounts + reversals).
- **Shipping charges**, **taxes**, **duties**, **additional fees**: separate
  columns (`shipping_charges`, `taxes`, `duties`, `additional_fees`, all
  verified 2026-10-05), each net of their own refunds. On a reversal row the
  tax column goes negative too.
- **Total sales** = net sales + taxes + duties + shipping charges + fees.
- **Day** = the day the sale happened, in the store's timezone (ShopifyQL
  also has a `TIMEZONE` modifier that overrides it). The docs do not name
  the timestamp; on live rows the day equalled the date of
  `order_processed_at` in the store timezone, and for ordinary checkout
  orders processed and created time are seconds apart. The Orders page
  export, by contrast, carries `Created at`.
- Test orders are excluded. Draft orders appear once converted into orders.
  Open, archived, pending, and cancelled orders are all included: a
  cancelled order keeps its gross sale and gets a `sales_reversals` of the
  same amount, so it reports net 0 with `orders` = 1 (verified 2026-10-05 on
  POS and online cancellations, refunded and voided alike). SourceMedium
  marks the order `is_order_sm_valid = FALSE` when its payment status became
  refunded or voided, or its cancel reason is fraud or declined; then the two
  sides differ by one order and zero net. A Shopify order cancelled without
  its payment status changing can stay valid in SourceMedium (rung 3 in
  `DISCREPANCY_CAUSES.md`). An order edited after its day shows the edit on
  the edit day.
- `WHERE is_pos_sale = false` is valid ShopifyQL, and it is the filter behind
  most POS-excluded dashboard figures. This skill never puts it, or any other
  filter, on the export: the comparison is every order against every order,
  and scope differences are classified by the comparator afterwards.

SourceMedium's `obt_orders` equivalents, with the sign convention matching:

| ShopifyQL `sales` | `obt_orders` | Note |
|---|---|---|
| `order_id` | `order_id` | Shopify numeric id; SM stores it as a string |
| `order_name` | `order_name` | `#1001` style; fallback match key only. Names repeat across a brand's stores with different ids, so never match on name across stores |
| `day` | `DATE(order_processed_at_local_datetime)` | only equal when the two store timezones agree |
| `gross_sales` | `order_gross_revenue` | |
| `discounts` | `order_discounts` | both negative |
| `sales_reversals` | `order_refunds` | both negative; Shopify books on the refund day, `obt_orders` on the order (`fct_refunds_processed` dates each refund), so by-day views drift |
| `net_sales` | `order_net_revenue` | gross + discounts + refunds on both sides |
| `shipping_charges` | `order_net_shipping` | |
| `taxes` | `order_total_taxes` | |
| `total_sales` | `order_total_revenue` | compare only after net matches |
| `orders` | `COUNT(*)` | 0 on a return-only row; the comparator uses this to recognize prior-period refunds |

## ShopifyQL queries

Files live in `assets/shopifyql/`. Replace the dates; keep the padding.
Through the SourceMedium MCP, add the paging in vector 1 below.

### Sales by order (primary)

```
FROM sales
  SHOW gross_sales, discounts, sales_reversals, net_sales, shipping_charges, taxes, total_sales, orders
  GROUP BY order_id, order_name
  TIMESERIES day
  SINCE 2026-07-26 UNTIL 2026-08-03
  ORDER BY day ASC
  LIMIT 100000
```

- `SINCE`/`UNTIL` are inclusive; this example pads 2026-07-27..08-02 by one
  day each side.
- No `WHERE` clause, whatever filters the operator's report had. Pass
  their figure with `--quoted-shopify-net`: the gap to the export's total is
  what their filter removed. The comparator's `--basis exclude-pos` cannot
  remove POS from this export, which has no channel column; to reproduce a
  POS-excluded figure, run the sales-by-day query with
  `WHERE is_pos_sale = false` and read its total. The order-level verdict
  always comes from the unfiltered run.
- Always export; never read the on-screen table as the dataset. The page
  renders a capped preview (about 1,400 rows on the store checked) and tells
  you to export for the rest. Without `LIMIT` a query returns 1,000 rows;
  `LIMIT 100000` was accepted on a live store, and the docs state no maximum,
  so if a window has more orders than that, split the window or page with
  `LIMIT count OFFSET count`.
- Verified 2026-10-05 against a live store: the query runs as written and
  returns order-grain rows. `TIMESERIES day` backfills empty days, which is
  why a placeholder row per empty day appears (`Order ID` and `Order name`
  read `None`, all amounts 0); the comparator drops those. `GROUP BY ..., day`
  is also documented and omits empty days; either is fine. `WHERE order_name
  = '#1001' OR order_name = ...` works for spot checks of specific orders.
- The schema has no `sale_kind`; return-only rows are recognized by
  `orders` = 0. Dimensions that do exist and are useful for spot checks:
  `is_sales_reversal`, `is_canceled_order`, `line_type`, `refund_id`,
  `sale_id`, `is_pos_sale`. If a future editor rejects a name, use its
  autocomplete; that list is authoritative for the store. Through the MCP,
  `parseErrors` says which name Shopify could not read.

### Sales by day (layer 2 cross-check)

```
FROM sales
  SHOW gross_sales, discounts, sales_reversals, net_sales, total_sales, orders
  TIMESERIES day
  SINCE 2026-07-26 UNTIL 2026-08-03
  ORDER BY day ASC
```

Its totals equal the Analytics overview for the same window with no
filters applied. A POS-excluded dashboard figure will be lower; that gap is
the POS orders, which the order-grain comparison matches individually.

## Vector 1: reading Shopify through the SourceMedium MCP

The SourceMedium MCP has fixed, read-only Shopify tools. Each runs one fixed
query with typed filters; none accepts GraphQL or changes the store. Each
takes `source_id` when more than one store is connected. Three matter here,
plus `get_shopify_store`, which reads the store's name, myshopify.com
domain, currency, whether prices include tax, and timezone.

| Tool | Reads | Use it for |
|---|---|---|
| `run_shopifyql_report` | one ShopifyQL query on Shopify Analytics data: `tableData.columns` and `tableData.rows`, or `parseErrors` saying why Shopify could not run it | the order-grain export and the sales-by-day check |
| `list_shopify_orders` | one page of orders, newest first unless `oldest_first`: ID, name, created, processed, updated and cancelled times, test flag, payment and fulfillment status, currency, source, tags, item count, and current subtotal, discounts, total and refunded amounts in the store currency | listing orders by creation date, status, payment status, tag or name |
| `get_shopify_order` | one order by ID: status and times, source and app, tags, discount codes, current money totals, up to 100 line items per call (SKU, quantities, unit prices, discounts), fulfillments, and refunds | explaining one residual order |

### The export through `run_shopifyql_report`

The query needs a date range and a `LIMIT`. Unlike the Shopify list tools
(which cap `first` at 100), `run_shopifyql_report` has no 100-row cap and
returns no cursor: ShopifyQL defaults to 1,000 rows per query, and the MCP
caps each Shopify response at 256 KiB (returning `RESULT_TOO_LARGE` if a page
exceeds it). Page the sales-by-order query yourself with `LIMIT` and `OFFSET`
and a second sort column so pages cannot overlap (ShopifyQL sorts by several
columns: `ORDER BY column [ASC | DESC][, ...]`):

```
FROM sales
  SHOW gross_sales, discounts, sales_reversals, net_sales, shipping_charges, taxes, total_sales, orders
  GROUP BY order_id, order_name
  TIMESERIES day
  SINCE 2026-07-26 UNTIL 2026-08-03
  ORDER BY day ASC, order_id ASC
  LIMIT 500 OFFSET 0
```

1. Pick a padded window that ends before today, so no new rows land in it
   while you page.
2. Start with a page size such as `LIMIT 500` (or `LIMIT 1000` on smaller
   windows). If a page returns `RESULT_TOO_LARGE`, halve `LIMIT` and restart
   from `OFFSET 0` so every page uses the same size. Step `OFFSET` by that
   page size (`0`, `500`, `1000`, and so on) until a page returns fewer rows
   than `LIMIT`.
3. Write one CSV: a header of the `tableData.columns` names (`day`,
   `order_id`, `order_name`, `gross_sales`, and so on, which the comparator
   reads), then every page's rows in that column order, with `day` written
   as its date, `YYYY-MM-DD`. Keep the placeholder rows; the comparator
   drops them.
4. Check the file: no order id appears twice on the same day, and the sum
   of `net_sales` equals the total of the sales-by-day query run through the
   same tool over the same window (add `LIMIT 1000` so ShopifyQL carries an
   explicit limit). A gap means a page was skipped or read twice: page again.
5. Record each page's `request_id` and when it ran, for the receipts.

A long window or a busy store means many pages. Split the window by date, or
use vector 3 or 4, which export every row in one file.

### Order records through `list_shopify_orders` and `get_shopify_order`

These read each order as it stands now, not what each day booked. They never
replace the export or the quoted figure, and their amounts do not go to the
comparator. Use them on the orders a residual class names:

- `get_shopify_order` takes the numeric id the comparator prints (the same
  id `obt_orders.order_id` carries). It shows the order's status and times,
  source, discount codes, line items with unit prices and discounts, and its
  refunds. Continue past 100 line items with `line_items_after`.
- `list_shopify_orders` takes `name` for one order (`#1001`), or
  `created_after` and `created_before` (a date, or a date-time with an
  offset such as `2026-07-26T00:00:00-07:00`) with `oldest_first` to list a
  window. It filters by creation time, not processed time, so pad further.
  `first` is at most 100 (default 10); pass `pageInfo.endCursor` as `after`
  for the next page. Its `test` flag explains an order the Orders CSV has and
  Analytics does not.
- Only orders the store connection's authorization permits come back, and
  older orders may require `read_all_orders`. An order missing from a list is
  not proof it is missing from Shopify; read it by id.

Neither tool returns customer contact data. Ask for no customer fields.

## Vector 3: driving the browser

Works with any browser automation that shares the operator's logged-in
Shopify admin session (Claude in Chrome, a CDP-attached browser, Playwright
connected over CDP). It does not work headless with copied cookies; Shopify
admin sessions do not survive that reliably.

1. **Navigate with the query in the URL.** The exploration page auto-runs a
   URL-encoded query (undocumented by Shopify, verified working 2026-10-05):
   `https://admin.shopify.com/store/<handle>/analytics/reports/explore?ql=<urlencoded ShopifyQL>`
   The `<handle>` is the store's admin subdomain, which can differ from the
   brand name. Ask if unsure; never guess a handle, it may belong to a
   different store.
2. **Wait for hydration.** 10 to 15 seconds after navigation. Export clicks
   fire silently into nothing on a half-loaded page.
3. **Verify the result before exporting.** Read the totals row. It should
   land near the operator's quoted number unless their report excluded POS;
   if it is far off, the window or the store handle is wrong, so fix that
   before exporting anything.
4. **Export.** The **Export** button in the report header (also reachable
   from the horizontal three-dots menu) opens an "Export report" dialog
   with formats CSV, XML, JSONL, and Parquet and two scopes: "All results
   from the data query (Can be more than 1000 rows)" and "Only results
   displayed in the report". CSV and all results are preselected; click
   **Export** (verified 2026-10-05). The file lands in the browser's
   download folder as `<report title> - <since> - <until>.csv`, where the
   title is derived from the first metric and time grain (for this query,
   `Gross sales by day - 2026-08-31 - 2026-09-03.csv`). Rename it
   immediately to `<store>_<start>_<end>_sales_by_order.csv` because names
   collide across stores.
5. **Confirm the file on disk** and its row count before moving on.

Traps:

- A 2FA challenge can appear on first admin navigation. Stop and ask the
  human to complete it; do not attempt to bypass it.
- The query editor is CodeMirror with `contenteditable="false"`; typing into
  it does not work. Use the URL parameter, or dispatch a paste event, then
  Ctrl+Enter to run.
- Browser downloads need a trusted click. A scripted or reference-based
  click on Export did nothing on 2026-10-05; a real pointer click at the
  button's position opened the dialog.
- Keep each automation step under the tool's timeout; Shopify pages are
  heavy.
- If the operator belongs to several stores (agency or multi-brand), confirm
  the handle matches the `sm_store_id` you are extracting from SourceMedium.
  A cross-store comparison looks exactly like a 100% discrepancy.

## Vector 4: the admin Orders CSV

When the human cannot open Analytics explorations (plan or permission), the
Orders page export is the fallback. `assets/MANUAL_SHOPIFY_EXPORT.md` has
the human-facing steps. Know its shape before you trust it:

- **One row per line item.** Shopify documents that additional line items
  sit on separate rows with "many of the fields" left blank. In practice the
  order-level columns (`Financial Status`, `Subtotal`, `Shipping`, `Taxes`,
  `Total`, `Discount Amount`, `Refunded Amount`, `Created at`,
  `Cancelled at`, `Source`, `Tags`) appear on the **first** row of each
  order and `Name` on every row. The comparator collapses on `Name` and
  takes the first non-empty value, so it is robust either way.
- **Dated by `Created at`** ("when the order was completed by the
  customer"). SourceMedium uses processed time. For most orders they are
  seconds apart; for draft orders completed later, pending-payment orders,
  and some POS flows they are not.
- **Includes everything**: test orders (Shopify says so explicitly),
  cancelled orders (`Cancelled at`), POS and draft orders (`Source`), and
  unpaid orders (`Financial Status`). That is what we want. The comparator
  uses `Financial Status` and `Cancelled at` to explain rows and compares
  POS orders like any other unless `--basis exclude-pos` is passed to
  reproduce a quoted figure.
- **It is a different measure from the Sales report.** Shopify: the Sales
  report shows goods exchanged, the export shows each order's current
  total. A custom (non-line-item) refund appears in `Refunded Amount` but
  not as a sales reversal.
- **Money columns** mirror the Order API fields: `Lineitem price` is the
  unit price before discounts; `Subtotal` is the sum of line prices after
  discounts and before returns (and includes tax when the store prices
  tax-inclusive); `Discount Amount` is the order's total discounts, line and
  order level; `Refunded Amount` is the sum of refund transactions, so it
  covers product, shipping, tax, and any custom amount. Hence
  gross = Σ(price × quantity), discounts = −`Discount Amount`, and
  net ≈ `Subtotal` − `Refunded Amount`, which is **approximate** whenever a
  refund included shipping or tax, and off by the tax on tax-inclusive
  stores. The report flags this; loosen the per-order tolerance to the
  shipping-plus-tax magnitude for refunded orders only. If a residual
  depends on this approximation, get the ShopifyQL export instead of
  arguing about it.
- **Currency**: `Currency` is the store's base currency at the time of the
  order, so every amount in the export is in shop currency. Compare with
  the SM `order_*` columns when the row is not converted
  (`is_order_currency_canonicalized` FALSE) or its reporting currency
  (`order_converted_currency_code`) is the shop currency, otherwise with
  `order_original_*`.

## Field detection in the comparator

`scripts/sm_reconcile_orders.py` normalizes headers (lowercase, non-
alphanumerics to `_`) and recognizes these aliases. If a store's export uses
a label not listed, pass `--shopify-map "<label>=<field>"`.

| Field | Accepted headers |
|---|---|
| `order_id` | `order_id`, `id` |
| `order_name` | `order_name`, `name`, `order` |
| `day` | `day`, `date`, `created_at`, `processed_at` |
| `gross` | `gross_sales` |
| `discounts` | `discounts`, `discount_amount` |
| `returns` | `sales_reversals`, `returns`, `refunds`, `refunded_amount` |
| `net` | `net_sales` |
| `shipping` | `shipping_charges`, `shipping` |
| `taxes` | `taxes`, `tax` |
| `total` | `total_sales`, `total` |
| `subtotal` | `subtotal` (Orders CSV only) |
| `lineitem_price`, `lineitem_quantity` | Orders CSV only |
| `financial_status`, `cancelled_at`, `source`, `currency` | Orders CSV only |

The exported CSV header carries the display labels exactly: `"Day",
"Order ID","Order name","Gross sales","Discounts","Sales reversals",
"Net sales","Shipping charges","Taxes","Total sales","Orders"`, with
ISO dates, unquoted plain numbers, and no currency symbols (verified on a
2,723-row export). The export contained no `TIMESERIES` placeholder rows;
those appear in the on-screen table. A `WITH TOTALS` row, a trailing
summary row, or a placeholder row is dropped automatically when its order
id is empty or reads `Total` or `None`.

## Sources

- SourceMedium MCP tools, including the Shopify tools and paging: https://docs.sourcemedium.com/ai-analyst/mcp-tools

- Sales report definitions: https://help.shopify.com/en/manual/reports-and-analytics/shopify-reports/report-types/default-reports/sales-report
- Sales discrepancies (test orders, export vs report, pending refunds): https://help.shopify.com/en/manual/reports-and-analytics/discrepancies/sales-discrepancies
- ShopifyQL `sales` schema (metrics, dimensions, deprecations): https://shopify.dev/docs/api/shopifyql/latest/schemas/sales_revenue/sales
- ShopifyQL syntax, `TIMESERIES`, `GROUP BY`, `LIMIT`: https://shopify.dev/docs/api/shopifyql/latest/syntax and https://help.shopify.com/en/manual/reports-and-analytics/shopify-reports/report-types/shopifyql-editor/shopifyql-syntax
- Exporting reports: https://help.shopify.com/en/manual/reports-and-analytics/shopify-reports/report-types/custom-reports/export-reports
- Exporting orders (CSV columns, email threshold): https://help.shopify.com/en/manual/fulfillment/managing-orders/exporting-orders
- Order API fields the export mirrors: https://shopify.dev/docs/api/admin-rest/latest/resources/order
- Store permissions (Reports, Orders > Export): https://help.shopify.com/en/manual/your-account/users/roles/permissions/store-permissions
- Explorations on all plans: https://help.shopify.com/en/manual/reports-and-analytics/shopify-reports/report-types/custom-reports/create-custom-explorations
- Two-step authentication: https://help.shopify.com/en/manual/your-account/logging-in/two-step-authentication
