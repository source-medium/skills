# Discrepancy Causes

The ladder. Ordered by how often each rung is the whole answer in practice.
For each rung: what it looks like, how to detect it, how to quantify it, and
what to say. Climb from the top; most validations end on the first three.

Quantify every rung with orders and currency, then put it in the
attribution table. A rung that is ruled out is reported as ruled out, with
the check that ruled it out.

## 1. Store timezone differs between Shopify and SourceMedium

**Looks like:** daily totals differ in both directions, largest on the
first and last day of the window; the window total differs by the value of
a few hours of orders; order-by-order everything matches.

**Detect:** the offset query in `COMPARISON_PROTOCOL.md` against the
Shopify store timezone (`get_shopify_store`, or Settings > General).
Comparator shows `day-shift` rows concentrated at window edges.

**Quantify:** re-run the comparator with `--shopify-utc-offset <shopify
offset>`; the `day-shift` class should fall to zero and the total delta with
it.

**Say:** SourceMedium is configured to report this store in `<SM tz>` while
Shopify reports in `<Shopify tz>`. Daily and weekly totals will always
differ by boundary orders until one of them changes. Recommend aligning the
SourceMedium store timezone (a configuration change, requested through
support) if the operator wants the dashboards to match Shopify day for day.

## 2. Created time versus processed time

**Looks like:** a handful of orders sit on different days; those orders are
drafts completed later, orders whose payment was captured later, or POS
orders. The Orders CSV (created time) shows this; the ShopifyQL export
(processed time) mostly does not.

**Detect:** for `day-shift` orders, compare `order_created_at` with
`order_processed_at` in the SM extract.

**Say:** Both Shopify Analytics and SourceMedium use processed time. The
Orders page export does not. Compare on processed time or accept the drift.

## 3. Valid-order definition

**Looks like:** Shopify counts more orders; SM's missing orders are
cancelled, voided, fully refunded, declined, or test. A cancelled order
contributes an order to Shopify's count but zero net (gross sale plus an
equal reversal), so counts drift while net may not.

**Detect:** comparator class `sm-invalid`. `is_order_sm_valid` is FALSE
when the order is on a channel that is not a valid sales channel, its
payment status is voided, cancelled, uncollectible, draft, or refunded (a
full refund), it was cancelled for fraud or a declined payment, or the
Exclude zero-dollar orders setting is on and drops it. `order_payment_status`,
`order_cancellation_reason`, and `order_cancelled_at` in the SM extract name
the rule for most rows. On the Shopify side, `get_shopify_order` (or the
Orders CSV's `Financial Status`) shows the payment status, cancellation, and
test flag.

The reverse also happens: a Shopify order cancelled without its payment
status changing can stay valid in SourceMedium. Where Shopify booked a
reversal for it, it matches as a valid order with `order_cancelled_at` set
and less refund than Shopify shows, which the comparator tags
`refund-missing-in-sm`. Its payment status, in the extract and in
`get_shopify_order`, is the evidence.

**Say:** `is_order_sm_valid` deliberately removes orders that are not real
sales. Shopify Analytics keeps the sale and books an equal reversal. When
the reversal lands in the same window the net agrees and only the count
differs; when it lands later, net differs too until the window contains
both. Both tools are applying their own definition correctly. If the
operator wants Shopify's convention, they can query SM without the validity
filter; say what that would include. Fully refunded orders are not valid
orders, so a refund rate on valid orders counts partial refunds only.

## 4. Channel scope: POS, draft, and excluded orders

**Looks like:** SM lower than Shopify by a stable share; or the reverse when
the Shopify report excluded POS and the SM query did not.

**Detect:** comparator class `sm-channel` (`draft_orders`, `excluded`,
`exchanged`; these rows are also invalid in SM). POS
orders match on both sides in the default run; `channel-basis` appears only
when `--basis exclude-pos` was used to reproduce a POS-excluded figure.
Check the config: the
`sm-exclude-order` tag and the customer's channel overrides route orders to
`excluded`. Valid-order metrics and LTV leave `excluded` out, while
`rpt_executive_summary_daily` keeps it as its own channel rows: unfiltered,
that table sums every delivered channel, including `excluded`,
`draft_orders`, `exchanged`, and any `*_via_shopify` rows.

**Say:** which bucket holds the orders and why (tag, override, POS). If the
operator did not know an exclusion rule existed, that is the finding.

## 5. Refund attribution, exchanges, and partial refunds

**Looks like:** gross and discounts match, net differs; by day, Shopify
shows negative reversals on days with no corresponding SM movement. Two
Shopify-side wrinkles: a refund still pending can show as a positive amount
until it completes, and a custom refund (money returned without a line
item) appears in the Orders export's `Refunded Amount` but not as a sales
reversal in Analytics.

**Detect:** comparator classes `refund-attribution` (SM carries a refund
Shopify books after the export's last day), `edge-reversal` (a refund booked
across the window edge from its sale), and `prior-period-return` (a Shopify
row with `orders` = 0, the refund of an order sold before the export).
Shopify dates each refund by its row's `day`. `obt_orders` puts every refund
on its order, whenever it was processed; the extract's
`latest_order_refund_date` is the date of the order's latest line refund in
SourceMedium's store timezone. The comparator uses it: SM carrying more
refund is timing only when that date is after the export's last day (or
missing). `fct_refunds_processed` dates each refund line by
`refunded_at_local_datetime`, the way Shopify does; read it for the order
ids a refund class names:

```sql
SELECT order_id,
       DATE(refunded_at_local_datetime) AS refund_day,
       SUM(order_line_refunds) AS item_refunds
FROM `<project>.<sm_transformed_v2>.fct_refunds_processed`
WHERE sm_store_id = '<sm_store_id>'
  AND order_id IN ('<order_id>', '<order_id>')
  AND DATE(refunded_at_local_datetime) >= DATE '2026-07-26'  -- padded window start
GROUP BY order_id, refund_day
ORDER BY order_id, refund_day
```

Two refund classes are not timing and stay in the residual until a cause
below explains them: `refund-missing-in-sm` (Shopify booked a refund inside
the export that SM does not carry, or carries less of) and
`refund-missing-in-shopify` (SM dates a refund inside the export that the
export does not show). Check these SourceMedium rules before escalating,
with `get_shopify_order` showing the order's refunds and line items:

- **Exchanges that moved no money.** On Shopify, such an exchange is a
  refund of the returned item cancelled by an adjustment of the same
  amount. When the order has refunded no money at all, and no other refund
  on it pays out more than the items it lists, SourceMedium books that
  refund as refunding nothing: its item, tax, and shipping refunds net to
  zero, and the item's revenue and tax stay on the order. A return an app
  pays out as its own store credit, outside a Shopify refund, books the same
  way. Where Shopify's report reverses the returned item, the order surfaces
  as `refund-missing-in-sm`.
- **Kept amounts.** When the store keeps part of a refund, such as a return
  fee, `order_refunds` is smaller by the amount kept, and the tax refund is
  the one Shopify states for the returned items.
- **Split refunds.** When the money comes back in a separate refund on the
  same order, the refunds together book the returned item, its tax, and its
  shipping as refunded, even when Shopify reports no money refunded because
  the payment was voided or never collected.
- **A cancelled order that stayed valid** (rung 3).
- Otherwise check freshness (rung 6) for `refund-missing-in-sm` and a
  custom refund for `refund-missing-in-shopify`, then escalate.

**Say:** Shopify books a return on the refund day; `obt_orders` restates
the original order. A week that contains refunds of earlier orders will
always differ on net between the two, in opposite directions at the start
and end of the window. Order-grain totals over the same order set agree,
apart from refunds booked after the export ends and the SourceMedium rules
above. For refunds by the day processed, SourceMedium has
`fct_refunds_processed` and `rpt_executive_summary_daily`, whose
`order_refunds` are the refunds processed that day.

## 6. Freshness and publish lag

**Looks like:** the last day or two of the window are low or empty in SM;
`missing-in-sm` rows are all recent.

**Detect:** `table_last_data_date` for `obt_orders` in
`dim_data_dictionary`, compared with the window end. Then the SM extract's
max `order_processed_at`. `get_account_health` says whether the Shopify
connection and the pipeline are healthy, in the customer's own vocabulary.

**Say:** SourceMedium publishes on a schedule; orders after the last publish
are not there yet. Narrow the window to the last published day and re-run.
Only if `missing-in-sm` orders are **older** than the last data date is
this a load gap rather than lag; that is an escalation with order ids.
When orders that matched in an earlier validation now differ, check
SourceMedium's What's new (https://docs.sourcemedium.com/help-center/changelog)
for a definition change that restated history.

## 7. Store and project mismatch

**Looks like:** nothing matches, or match rate is a fraction; order names
overlap but ids do not.

**Detect:** `SELECT DISTINCT sm_store_id` in the SM project versus the
Shopify handle that produced the export. A Shopify store's `sm_store_id` is
derived from its myshopify.com domain, which `get_shopify_store` reports
for the store the Shopify tools read. Multi-store tenants and agencies
hit this. Order names repeat across a brand's stores with different ids,
so a name-level match can look fine while the ids disagree.

**Say:** the export and the extract are from different stores. Redo with
the right pair. Never continue a comparison across stores.

## 8. Currency

**Looks like:** every amount differs by a near-constant ratio.

**Detect:** `is_order_currency_canonicalized` in the SM extract (the
comparator notes how many rows are converted). TRUE means reporting-currency
conversion is on and the `order_*` amounts were converted into the
reporting currency, `order_converted_currency_code`: the currency set on
the SourceMedium store (`dim_stores.store_currency_code`). `order_currency_code`
still names the order's own currency, so comparing it with the export
cannot catch this. For converted rows, compare `order_original_*` with the
export and check `order_original_currency_code` against the export's
currency (the Orders export's `Currency` is the shop currency).

**Say:** SM reports this store converted into its reporting currency,
`<converted currency>`; Shopify reports in its store currency,
`<export currency>`. Compare `order_original_*` with the export, and state
the rate SM applied (`order_currency_conversion_rate_applied`). Label SM
amounts with the reporting currency only for converted rows; the rest are
in `order_currency_code`.

## 9. Order edits and line-basis differences

**Looks like:** `gross-delta` on a few orders; the order was edited after
placement (Shopify books the edit on the edit day, so the original day's
gross stays put), or includes a tip, a gift card product (excluded from
Shopify gross sales), or a 100% discounted line.

**Money added on a Loop exchange** looks the same. Loop creates a second order
for the replacement, and Shopify books what the shopper added there.
SourceMedium books it on the original purchase, which surfaces as
`gross-delta`, and buckets the replacement `exchanged`, which surfaces as
`sm-channel`, so the two offset. `root_sm_order_key` on `obt_orders` names the
purchase.

**Detect:** per-order deltas in `matched_deltas.csv`; read the order with
`get_shopify_order` (line items with unit prices and discounts, refunds;
see `SHOPIFY_RAW_EXPORT.md`), or open it in Shopify admin (vector 3 or the
human) and look at the timeline.

**Say:** which orders, what changed, and when. If SM reflects the
pre-edit state and the edit is older than the last publish, that is an
escalation; if the edit is newer, it is rung 6.

## 10. Shipping, tax, and duties inclusion

**Looks like:** net matches, total differs; or the operator is comparing
Shopify "Total sales" to SM `order_net_revenue`.

**Detect:** comparator class `shipping-tax-delta`; confirm which Shopify
column the operator quoted.

**Say:** the matching pairs are net to net and total to total; name the
pair the operator should use.

## 11. Discount handling

**Looks like:** `discount-basis` deltas; gross matches, discounts differ,
often on orders paid partly with gift cards or using shipping discounts.

**Detect:** per-order discount deltas; `order_discount_codes_csv` in
`obt_orders`, or the discount codes `get_shopify_order` returns; whether
Shopify is counting a shipping discount inside `discounts` (it is not; SM
has `order_shipping_discounts` separately, and `rpt_executive_summary_daily`
leaves shipping discounts out of `order_discounts` on every channel,
Amazon included, netting them in `order_net_shipping_revenue`).

**Say:** which discount type sits on which side.

## 12. Fully discounted and zero-value orders

**Looks like:** order counts differ while revenue does not, or a reporting
view differs from `obt_orders` by a round amount.

**Detect:** orders with `order_gross_revenue > 0` and
`order_net_revenue = 0`; check whether the workspace has the Exclude
zero-dollar orders setting on (`is_order_sm_valid` applies it) and whether
the operator's SM number came from an Executive Summary or a customized
view that nets these out.

**Say:** which table the SM number came from and how it treats them.

## 13. Something else

If the residual survives every rung: list the order ids, the metric, both
values, and the SM extract timestamps, and escalate to SourceMedium support
with the report attached. Do not propose a mechanism you have not shown.
