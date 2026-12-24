# Target monthly-allocation mismatch – workstream update (no target values modified)

Supplements `target_mismatch_investigation.md`. New raw files: `dataset_candidates/m1_v1_4_0_target_allocation_sources_v1/` (Forbes & Walker annual "Sri Lanka Tea Exports Summary" PDFs 2016–2021 + parsed comparison CSV). The F&W 2014 and 2015 files returned HTTP 404 (not downloaded).

## Step 1 – original dataset author / source
- The repository contains **no provenance** for the monthly `TB_*` columns: the raw/cleaned CSVs have no source or URL columns, the data-cleaning log only records corrections, and no README/notes name the origin.
- Git history: the dataset was first committed in `f677a55` (2026-10-19) by `sasindu2003`; later commits only touched code/reports. The dataset author must therefore be asked directly. **I cannot contact them.** Questions to ask: (1) which publication/page supplied the monthly `TB_Total_Exports` values for 2012–2024; (2) were monthly values typed from PDFs, scraped, or derived from annual totals; (3) were any months scaled to match annual totals (2012/2013 sum to exactly 318/317 mn kg); (4) were 2017-01 and 2022-11 omitted deliberately; (5) which product classification (HS-code CUSDEC circular?) was used.

## Step 2 – independent contemporaneous source for 2017–2021 (Forbes & Walker annual export summaries)
These summaries (published at year end, from Tea Board data) give monthly quantities; their TOTAL includes re-exports/other (≈3.5–3.9% above the Tea Board "Total Exports (Without RTD)").

Ratio F&W monthly total ÷ comparison series, within-year standard deviation of the monthly ratio:

| Year | vs Tea Board current monthly | vs project dataset |
|---|---|---|
| 2017 | 0.006 | 0.059 |
| 2018 | 0.005 | 0.082 |
| 2019 | 0.006 | 0.068 |
| 2020 | 0.007 | 0.115 |
| 2021 | 0.003 | 0.074 |

(2016 excluded: the Tea Board table has a missing/zero month making the ratio meaningless – not investigated further.)

**Finding (established):** For 2017–2021 the contemporaneous F&W monthly figures move together with today's Tea Board monthly series (ratio nearly constant at ≈1.035–1.039, i.e. only a level/definition offset), but **not** with the project's monthly values. Hence:
- The "later Tea Board revision" hypothesis is **not supported** for 2017–2021: the Tea Board monthly allocation published at the time equals the current one.
- The project dataset's monthly allocation is the outlier relative to two independent official-derived sources. Its annual totals equal the Tea Board's, so the project monthly values appear to have been produced by a different (undocumented) allocation of annual totals, or from a different monthly source.

## Step 3 – Tea Board PDFs 2014–2020
The Tea Board's "Tea Exports Volume" page lists monthly PDFs only for Aug-2021→Oct-2023; no 2014–2020 monthly PDFs were found on the site (a search suggested an annual handbook with a "Monthly Export Quantity & Value by Category" table; not located online). F&W files for 2016–2020 serve as a substitute contemporaneous source. 2014–2015 remain without an independent monthly source.

## Status
Cause of the project's monthly allocation: **still unresolved** (author input needed). Evidence now favours the Tea Board's current monthly series as the better monthly measurement. No target values were changed; per instructions, the project target remains the training/evaluation target (Option 1) and every evaluation must be read with the ≈1.5 mn kg monthly-noise caveat.

## Update (experiment v2 cycle) – questions that need answers from the original dataset author
1. Source: which publication/table supplied each monthly `TB_Total_Exports`, `TB_Bulk_Tea`, `TB_Packets`, `TB_Tea_Bags`, `TB_Instant_Tea`, `TB_Green_Tea` value 2012–2024 (URL, file, retrieval date)?
2. Method: typed/scraped from monthly reports, or derived (e.g., annual totals allocated to months, cumulative differences, smoothing)? Any scaling to annual totals (2012 and 2013 sum to exactly 318 and 317 mn kg)?
3. Definition: which total – "Total Exports (Without RTD)" vs Grand Total; which product classification (HS-code CUSDEC circular?), since category splits differ from the Tea Board's current categories while totals agree.
4. Gaps: why are 2017-01 and 2022-11 absent (the Tea Board publishes 19.56 and 18.54 mn kg)? (These two gaps also make the 12-month-ahead targets 2018-01 and 2023-11 unscorable, because their origins are missing.)
5. Was the data cleaned/modified after download beyond `reports/data_cleaning` (e.g., 2009-08 10× correction is logged; others?)
6. Is the project's monthly series intended to be the Tea Board's customs-registration month or shipment month?
Experiment v2 note: experiments v1/v2 both show a time-step feature improves forecasts without any driver information; this level/regime behaviour should be re-examined once the target source is clarified. Status unchanged: cause unresolved; no target value modified.
