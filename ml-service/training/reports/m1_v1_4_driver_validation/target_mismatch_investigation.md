# M1 v1.4.0 – Target monthly-mismatch investigation (evidence only; no target values changed)

Status: investigation report. No dataset, target value, v1.3.0 artifact or production pointer was modified. No training was run.

## 1. Question
The project target (`TB_Total_Exports`, 2014–2024) and the Sri Lanka Tea Board's current "Total Exports (Without RTD)" monthly series have **identical annual totals** in most years but **different monthly values**. What explains it?

## 2. Established facts (reproducible from `dataset_candidates/m1_v1_4_0_drivers_v1/`)

| # | Finding | Evidence |
|---|---|---|
| E1 | Annual totals agree to within ±3 kg in 2014–2016, 2018–2021, 2023, 2024 (nine years, the project dataset being integer-kg, the Tea Board having fractional kg). | `target_project_vs_tea_board_annual.csv` |
| E2 | Years with a gap: 2012 (+11.8 mn kg, +3.9%), 2013 (+5.9 mn kg, +1.9%); 2017 (−4.1 mn kg) and 2022 (−0.57 mn kg) are explained by months **missing** in the project dataset (11 of 12 present). | annual table |
| E3 | 2012 and 2013 project annual sums are **317,999,999 kg and 317,000,000 kg**, i.e. round 318 and 317 mn kg. Monthly values within them are not round. This is consistent with monthly figures having been scaled/allocated to a rounded published annual total in those years. It is *consistent with*, not proof of, scaling. | `M1_combined_monthly_cleaned.csv` (read-only) |
| E4 | Monthly values do **not** match: mean abs gap 1.49–1.66 mn kg (target sd ≈ 3.4); 8% of months within 1%, 77% within 10%; correlation 0.81; within-year-deviation correlation 0.61. | `target_project_vs_tea_board_monthly.csv` |
| E5 | **Not a calendar shift**: shifting the official series ±1–3 months worsens fit; best shift = 0. | analysis |
| E6 | **Not a within-year permutation**: sorted monthly values still differ 2–5.5% of mean; only 32% of project months lie within 0.05% of any official month in the same year (chance ≈ 18%). | analysis |
| E7 | The project month is a *blend*: OLS project(t) = 2.1 + 0.19·official(t−1) + 0.61·official(t) + 0.11·official(t+1), R² 0.70 (identity gives 0.59). The project–official difference correlates with neighbouring-month official changes (0.46 prev, 0.38 next). This signature is typical of a **different monthly allocation (smoothing / shipment-vs-registration timing)**, not of random transcription errors. Annual difference sums ≈ 0. | `mm3.py` run |
| E8 | **Category definitions differ**: project components vs current Tea Board categories – Bulk ratio ≈1.07–1.09, Tea Bags ≈1.9–2.0 (corr 0.15), Packets ≈0.72 (corr 0.75), Green ≈1.15–1.18, Instant ≈3 (corr −0.04). Yet project components sum to the project total and official black+green+instant sum to the official total. The two sources classify products differently but agree on the grand total. | category analysis |
| E9 | Tea Board's own headline (Grand Total, what press/F&W/TEA quote) is ~8% above "Total Exports (Without RTD)"; project follows the *Without RTD* definition. | Tea Board AJAX + F&W summary |
| E10 | Project 2005 and earlier values are in mn kg, 2006+ in kg (unit change is handled in the model-ready column) – not a cause of the 2014+ mismatch. | cleaned dataset `TB_Quantity_Unit` |

## 3. Hypotheses tested

| Hypothesis | Verdict |
|---|---|
| Month-label shift / reporting-period offset | **Rejected** (E5) |
| Random reorder of months inside a year | **Rejected** (E6) |
| Different product definition changing totals | **Rejected for totals** (E1, E8) – categories differ but totals agree |
| Unit/scale conversion error | **Rejected** for 2014+ (ratio 1.000) |
| Annual total preserved but monthly *allocation* differs (smoothing, shipment vs customs-registration date, or later revision of monthly splits) | **Consistent with E1, E3, E7. Not directly confirmed.** |
| Revision/vintage (Tea Board revised monthly figures after first release) | **Untested.** The Tea Board's original monthly PDFs (Aug-2021→Oct-2023) are mixed text and scanned images, no OCR engine is installed, and the download was only partial; the partial files were discarded. Does not cover 2014–2020 at all. |
| Cumulative (YTD) differencing | **Untested** – no cumulative source retrieved |

## 4. Conclusion on cause
The cause **cannot be established from available evidence**. The best-supported (not proven) reading is that the project's monthly values come from a different monthly allocation of the same annual totals than the Tea Board's current monthly table. I did not guess a correction, did not rescale or replace any target value, and did not rebuild the historical target.

To resolve: obtain the original source of the project's monthly column (the person who assembled the dataset, or the original Tea Board monthly PDFs for 2014–2020), or ask the Tea Board which series is authoritative.

## 5. Practical reliability implication
- Annual level: reliable and official-consistent (2014–2016, 2018–2021, 2023–2024).
- Monthly shape: carries an unexplained ≈1.5 mn kg mean absolute uncertainty relative to the official series. This is **comparable to the v1.3.0 backtest MAE (1.70)** – so model error differences smaller than ≈0.2 mn kg cannot be interpreted as real without accounting for target noise.
- 2012–2013 appear scaled to rounded annual totals; 2017 and 2022 have missing months. Neither is patched.

## 6. Baseline on the separate Tea Board 2025 evaluation set (informational)
v1.3.0 direct 12-month forecasts issued for each 2025 month vs Tea Board "Total Exports (Without RTD)" (9 months available; Mar–May 2025 blank in the official total row): MAE 1.31, RMSE 1.63, bias +0.28 mn kg (`dataset_candidates/m1_v1_4_0_drivers_v1/baseline_v1_3_0_vs_tea_board_2025.csv`). Only 9 observations and a different series definition – **not comparable to the project backtests**; report separately as required by the Option-1 policy.
