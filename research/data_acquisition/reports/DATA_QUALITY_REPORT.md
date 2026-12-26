# Data quality report (from `scripts/validate_dataset.py`, `validation_results.json`)

Hard checks: none failed (154 consecutive months, no duplicates, no missing target, no negative values).

| Column | n | missing | first-last | min | max | zero | robust outliers (|z|>4, MAD) |
|---|---:|---:|---|---:|---:|---:|---:|
| TEA_EXPORT_QTY_KG | 154 | 0 | 2014-01..2026-10 | 13,258,752 (2020-03) | 29,829,221 (2014-03) | 0 | 0 |
| USD_LKR | 154 | 0 | same | 130.19 | 363.39 | 0 | 0 |
| ONI | 154 | 0 | same | -1.11 | 2.73 | 0 | 0 |
| RONI | 154 | 0 | same | -1.46 | 2.25 | 1 (true zero anomaly) | 0 |
| RAINFALL_MM | 154 | 0 | same | 37.8 | 684.7 | 0 | 0 |
| TEA_AUCTION_PRICE_USD | 154 | 0 | same | 2.48 | 4.49 | 0 | 0 |
| TEA_AUCTION_PRICE_LKR_FW | 130 | 24 | 2015-01..2026-10 | 368 | 1,599 | 0 | 0 |
| TEA_PRICE_SUBDISTRICT_MEAN_LKR | 154 | 0 | same | 355 | 1,460 | 0 | 0 |

- Target: monthly (not cumulative) - no year rises monotonically Jan to Dec; low months (2020-03 COVID, April of 2021/2023/2024) are confirmed by Forbes & Walker.
- Robust-outlier screening is blind to the known regime break: USD_LKR rose from about 131 to 363 (peak 2022-11, Sri Lankan crisis), and LKR auction prices rose several-fold (Forbes & Walker 368 to 1,599 LKR/kg). Level-based models must handle this (log changes, USD prices).
- ONI reaches 2.73 (SON 2026), inside the physical range but at the extreme end of the 2014-2026 sample.
- Units: kg (target), LKR per USD, deg C, mm/month, USD/kg and LKR/kg - recorded in `data_dictionary.csv`; no unit conversion was applied.
- Availability / leakage: the merged file is keyed by the month a value *describes*. Assumed publication lags (months): FX 1, ONI/RONI 2 (3-month window), rainfall 1-2, prices 1. For the M1 direct 12-step design the origin is target - 12, so the latest usable FX month is target - 13 and ONI target - 14. Same-month driver values must never be used for the same month's forecast target; the Tea Board target itself is published after month end and may be revised.
