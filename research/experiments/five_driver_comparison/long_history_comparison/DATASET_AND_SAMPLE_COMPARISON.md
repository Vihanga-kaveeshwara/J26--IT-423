# Dataset and sample comparison

Source: `scripts/01_dataset_comparison.py` → `dataset_comparison_results.json`, `training_sample_by_origin.csv`, `charts/05`.

## 1. The two datasets
| | Long history | Restricted (common five-driver) |
|---|---|---|
| File (sha256 prefix) | `m1_real_data_training_candidate.csv` (`d2c56420…`) | `m1_five_driver_common_B1.csv` (`4c137707…`) |
| Rows / span | 154, 2014-01…2026-10 | 54, 2021-05…2026-10 |
| Features | 8 target-history + 8 driver (FX 2, ONI 2, rain 2, price 2) | same + Buyer B1 direct (2) (+ unused total-market/share columns) |
| Incomplete rows | 2024-08, 2024-11 (price masked; excluded from F4 training, never imputed) | none |
| Target provenance | 151 original + 3 derived (2025-03…05) | 51 original + 3 derived |
| Rows with derived target inputs | 5 (2026-06…10) | same 5 |
| `y_seas_n_terms` | 3 (135 rows), 2 (12), 1 (7; 2014-01…2015-07 rely on pre-2014 data) | 3 on all rows |
* Restricted months are a **strict subset** of long-history months; 31 shared columns and the target are identical on the 54 common rows (0 differences).
* Availability rules identical in both files: target source = month − 15; FX, rain, price = month − 13; ONI = month − 14; origin = month − 12 (read from the `*_source_month` columns).
* The 12 months missing from the restricted file since 2021-05 are 2022-02…07, 2022-12, 2023-01…03 (Comtrade release batching left no usable buyer window at those origins) and 2024-08, 2024-11 (masked price). The long file has all months except the two masked-price rows for F4.
* All 22 test rows (2025-01…2026-10) exist in both files with complete features.

## 2. Training rows per forecast origin (target month t; rows with month ≤ t−15)
| Test month | Long BASE | Long F4 | Restricted | Ratio (F4) | Long-history mean target | Restricted mean | Long share of rows from 2014–19 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2025-01 | 118 | 118 | 20 | 5.9× | 22.85 | 21.55 | 61 % |
| 2025-07 | 124 | 124 | 26 | 4.8× | 22.67 | 21.01 | 58 % |
| 2026-01 | 130 | 129 | 31 | 4.2× | 22.53 | 20.69 | 56 % |
| 2026-10 | 139 | 137 | 39 | 3.5× | 22.39 | 20.57 | 53 % |
Across all 22 origins: long F4 118–137 rows (BASE 118–139), restricted 20–39 rows — **3.5–5.9× more training rows** — full table in `training_sample_by_origin.csv`.
Implication: the long window is anchored in 2014–19 (≈53–61 % of rows; mean level ≈24) so its training-mean level sits **≈3.0 Mn kg above (on average)** the 2025–26 actual level (≈19.5), versus ≈1.3 for the restricted window — the sample-size gain comes bundled with a larger level offset (see `STRUCTURAL_CHANGE_EXPERIMENT.md`).

## 3. Feature/row parity for the key comparison
D and E use exactly the same 20–39 rows per origin (the common-54 rows with month ≤ t−15) and differ only by `buyer_B1_dir_log3` and `buyer_B1_dir_logchg3`. B, C use the long rows; B and C differ only by the 8 driver features. D and RESTR_BASE use the same rows.

## 4. Buyer Demand specifics (unchanged from the acquisition step)
B1 = Türkiye + Azerbaijan imports from Sri Lanka; release-aware as-of rule (delay 2–9 months); all 54 rows use latest-revised Comtrade values; Iraq and Iran absent. No buyer values were created or filled; B2 and fixed-lag-6 buyer data were not used.

## 5. Dataset hashes (sha256, first 16)
`d2c5642011cf4af0` (long) · `4c13770731ec505e` (restricted) · `22a7ead59446dfa6` (long, target lag 18; sensitivity only) · previous `predictions.csv` read for reproduction check.
