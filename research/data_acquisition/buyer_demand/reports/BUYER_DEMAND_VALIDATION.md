# Buyer Demand validation (all checks were run; results in `reports/buyer_demand_validation_results.json`)

| Check | Result |
|---|---|
| Independent re-read of raw JSON vs `country_monthly_imports.csv` | 1,069 observed records, 0 mismatches |
| Phase-1 Turkiye file (52 months) vs new download | 0 differences |
| Direct <= total in every usable reporter-month | 0 violations |
| Basket sums recomputed from components | 164 index values, 0 mismatches |
| Five-driver files' base columns vs the four-driver candidate | identical (0 differences in 154 rows x 3 files); candidate and merged files unchanged (sha prefixes `d2c5642011cf4af0`, `ad84211dda4d84e7` recorded) |
| Leakage poison test (all data first released after the origin set to 1e9) | 0 failures (as-of and fixed-lag-6); **negative control** (allow data released 4 months after origin) -> 66 failing cells, so the test detects leakage |
| Mirror comparison (importer-reported annual kg / Sri Lanka's reported exports) | Azerbaijan 2019-2025: 0.95-1.12; Russia: 0.78-1.14; UAE: 0.91-1.08; China 2019-2024: 0.94-1.11 (2016/17: 1.54/1.70, unresolved); **Turkiye 0.05-0.07 (2014-15), 0.30-0.55 afterwards** |
| HS-revision changes (mean of 3 months before/after) | Turkiye H5->H6 2022-01: 448 -> 279 t (coincides with the 2022 Sri Lanka export collapse, mirror 29.7 -> 15.6 Mn kg); Azerbaijan 2019-01: 0.60 -> 0.77 Mn kg and H6 2022-05: 1.20 -> 0.90; not tested against the mirror at monthly level; a HS-revision effect cannot be separated from real changes (Russia H4->H5 2017-01: 3.29 -> 2.54 Mn kg is unexplained) |
| First-release lag (months after month end; median / p90 / max) | Turkiye 2.7 / 9.3 / 41.7; Azerbaijan 2.3 / 6.0 / 66.3; Russia 10.0 / 28.4 / 39.3; China 15.7 / 42.3 / 52.2; UAE 16.4 / 30.1 / 33.0 |
| Share of usable direct observations re-released after first release | Turkiye 88%, Azerbaijan 63%, Russia 53%, China 53%, UAE 67% -> our values are later revisions; real-time values may differ (size unknown) |
| In-sample correlation with target, B1 five-driver rows (n=54) | dir_log3 0.36, tot_log3 0.19, share3 0.45, changes about -0.07: descriptive only, not evidence of predictive value |

Not done: no vintage (as-first-published) values could be obtained; no model was trained.
