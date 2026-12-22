# Before You Share a Dashboard

## Every dashboard

- [ ] It answers the question agreed at the start, and every chart serves it.
- [ ] Each chart uses a SourceMedium metric where one exists. A calculation of your own has its own name and a one-line definition.
- [ ] Each total matches the same call made here. Each custom query was compared with the closest `query_metrics` total.
- [ ] Rates, averages, and customer counts were asked for at the grain shown, not added up.
- [ ] Percentages are in the right scale: rates are fractions, growth rates are already percentages.
- [ ] Dates, time zone, stores, currency, and the date the data runs through are visible.
- [ ] A period still in progress is labeled, and compared only with the same days.
- [ ] Every filter changes every chart it should, or it is shown as fixed scope.
- [ ] A chart that shows only the top rows, or a cut-off result, says so.
- [ ] Every chart's query can be seen.
- [ ] No customer names, emails, phones, or addresses, unless asked for with a reason.
- [ ] Nothing failed is drawn as zero. A missing chart has a note saying why.

## A page that reads again

- [ ] No typed dates: `last` in `query_metrics`, `CURRENT_DATE` in SQL.
- [ ] No saved rows, `next_cursor`, key, or token.
- [ ] A refused call shows its message on that chart, and the others still load.
- [ ] The person knows whose access it reads with, and chose who can open it.
- [ ] Someone else opened it with their own access.

## An HTML snapshot

- [ ] The title or subtitle gives the date the data runs through, and says it will not update.
- [ ] `validate_dashboard_manifest.py --strict` passes, with no `<...>` left.
- [ ] Only aggregated results are inside. Anyone with the file can read them all.

## A BI tool

- [ ] Every query uses the resolved project and dataset names, and ran without an error.
- [ ] The tool's own permissions limit who sees it. A filter does not.
