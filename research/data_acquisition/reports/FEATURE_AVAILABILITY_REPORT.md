# Feature availability and leakage report

Design: direct 12-month horizon. For target month t the forecast origin is o = t-12 and the information set is "everything published by the end of month o". A source month m is usable only if m <= o - lag, i.e. m = t-k with k >= 12 + lag.

## Lags used and the evidence for each
| Source | Lag (months) | Evidence performed | Residual uncertainty |
|---|---:|---|---|
| Tea Board target | 3 (sensitivity 6) | `scripts/tea_board_publication_lag.py`: the 26 monthly export PDFs listed on the Tea Board page (2021-08..2023-10) were uploaded 1-6 months after their month (median 2, mean 2.1, p90 4, 8x1, 13x2, 2x3, 1x4, 1x5, 1x6 months); on 2026-12-26 the latest month online was 2026-10 | Only 26 months of evidence from PDF folder dates (the numeric tables may appear earlier); historical release dates for 2014-2021 are unknown; lag 3 covers 23 of 26 observed lags (88 percent), lag 6 all |
| CBSL USD_LKR (monthly average) | 1 | an average over month m cannot exist before m ends | actual CBSL posting date not measured |
| NOAA ONI | 2 | latest table row on 2026-12-26 was centred 2026-10 (needs 2026-11 observations) | NOAA's exact release date not measured; ONI is also re-computed with new 30-year base periods (revision risk, see NOAA change page in `raw/climate/`) |
| CHIRPS | 1, FINAL product only | README: final data "typically complete during the third week of the following month"; prelim files exist from the 2nd of the next month but differ from final by 18.1 percent on average (max 41.5) in 22 compared months, so a serving system using preliminary data would see different inputs than the training data | files in the final folder may be re-run later; we have no vintages |
| World Bank Colombo tea price | 1 | Pink Sheet file "Updated on December 02, 2026" contains 2026-11 | not measured for earlier years; 2023-07 value suspect |

## Rules implemented (`scripts/build_training_candidate.py`)
- Every feature reads source months through one accessor that asserts k >= 12 + lag (a violation aborts the build).
- **Poison test (154 rows x all features):** every observation later than the allowed cutoff was replaced by 1e9 and features recomputed; results identical -> 0 failures. **Negative control:** moving the cutoff one month earlier than allowed produces 1,539 failing (row, feature) cells across target-lag, FX, ONI, rainfall and price features (`leakage_negative_control.json`), so the test can detect leakage.
- t-12 target value, same-month and any future values are never used. Seasonal terms use t-24, t-36, t-48 only.
- Calendar features (month sin/cos) are known in advance.
- Results saved in `leakage_test_results_ylag3.json` (primary) and `..._ylag6.json` (sensitivity file `m1_real_data_training_candidate_ylag6.csv`, target lags t-18..t-20).

## Remaining availability risks (not removable here)
1. **Vintage/revision:** all values are the latest published (2026-12-26). Tea Board totals, CHIRPS, NOAA base-period updates and World Bank values may have been different when first released, so historical backtests are slightly optimistic relative to true real-time operation.
2. **Serving data:** CHIRPS final lags a month; if the serving system relied on preliminary rainfall, inputs would differ (18 percent mean abs gap). With origin = target-12 the rainfall actually used in a live forecast is 12+ months old, i.e. final, so this matters only if the horizon is shortened.
3. **ONI** values at a given centred month are overlapping 3-month means; the lag of 2 months ensures the 3-month window is complete.
4. Target-lag choice (3 vs 6) changes which lagged months enter the features; both files are provided.
