# Dataset verification (script `01_verify_dataset.py`; results `dataset_verification_results.json`) - PASSED

| Check | Result |
|---|---|
| Five drivers present in the common B1 file (USD_LKR, ONI, rainfall, World Bank Colombo price, Buyer Demand) + target | all present |
| `m1_five_driver_common_B1.csv` equals the `complete_F5 == True` subset of `m1_five_driver_dataset_B1.csv` | identical (values compared numerically) |
| Rows / coverage | 54 rows, 2021-05..2026-10 (66 calendar months in span) |
| Target identical to the four-driver candidate on the same months | identical (exact array equality); all 54 dates exist in the 154-row candidate |
| Every shared base column (fx, oni, rain, price, target-history, calendar, provenance) identical to the four-driver candidate on these rows | identical |
| NaN / empty strings in the model features of the 54 rows | 0 / 0; no zero-valued buyer features |
| Independent re-derivation of the B1 buyer features from the country-level Comtrade rows and release dates (new code, not the pipeline's) | 54/54 equal (<=1e-9), same source months and release dates |
| Buyer month <= origin; Comtrade first release <= end of origin month; fx/oni/rain/price/target source months respect their lags (1/2/1/1/3 months) | 0 violations; origin = target month - 12 for all rows |
| All 61 component months behind the buyer features are real Comtrade rows (`OBSERVED_COMTRADE_PREVIEW`, status OBSERVED, QC-usable) | yes; no synthetic or filled values |
| Target provenance in the 54 rows | 51 ORIGINAL, 3 DERIVED (2025-03, 04, 05: sum of Tea Board package rows because the total row was blank; corroborated, see acquisition audit) |
| Rows whose lagged target inputs include a derived month | 2026-06..2026-10 (5 rows; all are test months) |

## The 12 months missing from 2021-05..2026-10
| Months | Cause (verified from the release dates) |
|---|---|
| 2022-02..2022-07, 2022-12, 2023-01..2023-03 (10 months; origins 2021-02..07 and 2021-12..2022-03) | Comtrade released Turkiye/Azerbaijan 2020-2021 months in batches in 2021-07/08 and 2022-04; one component month (2020-08) was first released only on 2024-02-20. At these origins no 6-month window within 9 months of the origin had been released, so the buyer feature is **not available** and the row is dropped (never filled). Candidate windows checked at 0, 3, 6, 9 months back all contain 1-6 months released after the origin. |
| 2024-08, 2024-11 | The four-driver price features are missing: the World Bank 2023-07 price is masked as suspect (feeds `price_usd_latest` for 2024-08 and `price_usd_logchg_3m` for 2024-08/11). Buyer features exist for these months (source 2023-06 / 2023-09). |
Caveats: the 9-month staleness cap was set in the acquisition step before any modelling. "First release" is Comtrade's ingestion time, not necessarily the national agency's publication time, so the as-of rule is conservative for the buyer feature.

## Remaining dataset concerns (unresolved)
- All 54 buyer rows rely on values Comtrade re-released after first publication; their original values are not available.
- Rows 2021-05..2022-01 never serve as test months (no 20 training rows exist before 2025-01).
- The test set (2025-01..2026-10) has lower exports than much of the training period (2021-2022), a level shift that affects all models.
