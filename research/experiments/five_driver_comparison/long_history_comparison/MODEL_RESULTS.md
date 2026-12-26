# Model results (22 test months, 2025-01…2026-10; MAE/RMSE in Mn kg)

Files: `predictions.csv`, `fold_results.csv`, `metrics.json`, `charts/01, 02`. Bias = prediction − actual (positive = over-forecast). All Ridge models use α=10 unless stated.

## 1. Primary models
| Model | Train rows | MAE | RMSE | MAPE % | sMAPE % | Bias | R² |
|---|---:|---:|---:|---:|---:|---:|---:|
| **A** Seasonal naive | – | 1.294 | 1.747 | 6.91 | 6.59 | +0.71 | 0.16 |
| **B** Target-history Ridge, long history | 118–139 | **0.985** | **1.321** | **5.11** | 5.09 | −0.02 | 0.52 |
| **C** Four-driver Ridge, long history | 118–137 | 1.971 | 2.258 | 10.48 | 9.83 | +1.73 | −0.40 |
| **D** Four-driver Ridge, restricted rows | 20–39 | 2.316 | 2.742 | 12.11 | 11.26 | +1.79 | −1.06 |
| **E** Five-driver Ridge, restricted rows (= D + Buyer) | 20–39 | 1.940 | 2.280 | 10.24 | 9.69 | +1.22 | −0.43 |
| reference: target-history Ridge, restricted | 20–39 | 1.074 | 1.442 | 5.62 | 5.57 | −0.02 | 0.43 |
D, E and the reference reproduce the previous experiment exactly (max |Δ prediction| 3.6·10⁻¹⁵). MAPE/sMAPE are appropriate (actuals 15.3–26.0 Mn kg). R² is relative to the 22-month mean and is unstable on this small, autocorrelated window.

## 2. Fold-level MAE (primary)
| Model | F1 2025-01…06 | F2 2025-07…12 | F3 2026-01…06 | F4 2026-07…10 |
|---|---:|---:|---:|---:|
| A seasonal naive | 0.82 | 1.70 | 1.53 | 1.04 |
| B long target-history | 0.65 | 1.22 | 1.09 | 0.98 |
| C long F4 | 2.40 | 2.36 | 1.58 | 1.33 |
| D restricted F4 | 3.47 | 2.93 | 1.37 | 1.08 |
| E restricted F5 | 2.84 | 1.80 | 1.53 | 1.42 |
| restricted target-history | 0.98 | 1.32 | 1.01 | 0.95 |
Among the five primary models B has the lowest MAE in all four folds (the restricted target-history reference is slightly lower in F3 and F4: 1.01 vs 1.09, 0.95 vs 0.98). C is better than D in F1–F2 and worse in F3–F4; E is better than D in F1–F2 (−18 %, −39 %) and worse in F3–F4 (+11 %, +32 %) — the Buyer Demand effect is not consistent across folds.

## 3. Paired comparisons (absolute-error loss; difference = MAE of first − MAE of second; positive ⇒ second better)
HAC = Diebold–Mariano-type test with Bartlett variance (lags 2/5); CI = block-bootstrap (block 3 / 6). n_eff from lag-1 autocorrelation of the differential.
| # | Comparison | MAE a → b | months b better | n_eff | HAC p (L2/L5) | block-bootstrap 95 % CI of mean diff | squared-loss HAC p (L2/L5) |
|---|---|---|---:|---:|---|---|---|
| 1 | **C long-history F4 (a) vs D restricted F4 (b)** | 1.97 → 2.32 (+17.5 %) | 7/22 | 9.7 | 0.20 / 0.28 | [−0.81, 0.17] / [−0.97, 0.21] | 0.084 / 0.156 |
| 2 | **D (a) vs E (b): Buyer Demand, identical rows** | 2.32 → 1.94 (−16.2 %) | 14/22 | 5.4 | 0.087 / 0.146 | [0.01, 0.80] / [−0.02, 0.91] | 0.028 / 0.054 |
| 3 | B (a) vs C (b): drivers with long history | 0.985 → 1.971 (+100 %) | 4/22 | 22 | <0.001 / 0.001 | [−1.33, −0.57] / [−1.41, −0.59] | 0.001 / 0.001 |
| 3b | restricted target-history vs B (sample size, baseline) | 1.074 → 0.985 (−8.3 %) | 12/22 | 21 | 0.40 / 0.38 | [−0.09, 0.21] / [−0.07, 0.16] | 0.14 / 0.058 |
| 4a | A naive vs B | 1.294 → 0.985 (−23.9 %) | 13/22 | 22 | 0.079 / 0.050 | [0.01, 0.64] / [0.13, 0.66] | 0.10 / 0.098 |
| 4b | A naive vs C | 1.294 → 1.971 (+52 %) | 6/22 | 10 | 0.013 / 0.038 | [−1.07, −0.14] / [−1.17, −0.07] | 0.031 / 0.080 |
| 4c | A naive vs D | 1.294 → 2.316 (+79 %) | 6/22 | 4.2 | 0.037 / 0.097 | [−1.85, −0.13] / – | 0.11 (L5) |
| 4d | A naive vs E | 1.294 → 1.940 (+50 %) | 9/22 | 8.2 | 0.096 / 0.147 | [−1.28, 0.10] / – | 0.28 (L5) |
| 5 | restricted target-history vs D | 1.074 → 2.316 (+116 %) | 5/22 | 12 | 0.006 / 0.019 | [−2.03, −0.51] / [−2.21, −0.41] | 0.010 / 0.033 |
| 6 | C long F4 vs E restricted F5 | 1.971 → 1.940 (−1.6 %) | 11/22 | 13 | 0.89 / 0.86 | [−0.36, 0.50] / [−0.26, 0.43] | 0.92 / 0.92 |
(Row 1: D (restricted) has 17.5 % higher MAE than C; equivalently C is 14.9 % lower in MAE and 17.7 % lower in RMSE than D. D beat C in only 7 of 22 months.) Full numbers: `metrics.json → paired_inference_test22`.

## 4. Exploratory variants (not part of the primary result)
| Group | Models (MAE) |
|---|---|
| Long history, driver groups | BASE+ONI 0.976 · BASE+PRICE 1.025 · BASE+RAIN 1.055 · BASE+FX 1.136 · F4−PRICE 1.171 · F4−FX 1.312 · F4−ONI 1.544 · F4−RAIN 1.825 · full F4 1.971 · BASE 0.985 |
| Recent windows (long) | BASE w24 1.060, w36 **0.926**, w60 1.157, matched-N 1.035 · F4 w24 1.638, w36 2.168, w60 2.463, matched-N 1.701 |
| α | BASE α1 0.974, α10 0.985, α30 1.040 · F4 α1 2.282, α10 1.971, α30 1.722 |
| Baseline-plus-residual | BASE long 1.010 · F4 long **1.651** · BASE restr 1.467 · F4 restr 1.737 · F5 restr 1.647 · F4 long w60 2.199 |
| Buyer on top of target-history (restr.) | BASE 1.074 → BASE+Buyer 1.445 |
| Assumed target lag 6 (long) | BASE 0.951 · F4 1.989 |
| Other | naive persistence 1.907 |
Several rankings among variants differ by amounts well inside noise for 22 months; read them as patterns, not winners. No exploratory variant was promoted to a primary model.

## 5. Month-by-month predictions (Mn kg)
| Month | Actual | A naive | B long BASE | C long F4 | D restr F4 | E restr F5 |
|---|---:|---:|---:|---:|---:|---:|
| 2025-01 | 18.0 | 18.5 | 18.0 | 21.2 | 22.4 | 21.5 |
| 2025-02 | 18.6 | 20.2 | 18.9 | 21.7 | 22.5 | 21.8 |
| 2025-03 | 21.8 | 21.5 | 19.6 | 22.3 | 22.5 | 21.9 |
| 2025-04 | 16.8 | 16.2 | 17.3 | 19.9 | 21.0 | 20.7 |
| 2025-05 | 20.7 | 20.4 | 20.1 | 22.4 | 24.0 | 23.5 |
| 2025-06 | 21.5 | 23.2 | 21.9 | 24.4 | 25.7 | 25.0 |
| 2025-07 | 22.4 | 22.9 | 21.5 | 24.1 | 25.6 | 24.6 |
| 2025-08 | 21.8 | 23.1 | 21.7 | 24.0 | 25.2 | 23.2 |
| 2025-09 | 21.8 | 21.8 | 20.9 | 22.8 | 23.2 | 21.0 |
| 2025-10 | 20.0 | 19.8 | 19.5 | 21.3 | 21.2 | 20.1 |
| 2025-11 | 17.7 | 21.3 | 20.0 | 21.5 | 21.5 | 20.4 |
| 2025-12 | 16.1 | 20.6 | 18.9 | 20.3 | 20.7 | 19.6 |
| 2026-01 | 19.0 | 17.9 | 17.2 | 19.2 | 19.3 | 18.4 |
| 2026-02 | 18.2 | 19.8 | 18.0 | 19.6 | 20.3 | 21.1 |
| 2026-03 | 18.1 | 20.0 | 18.6 | 20.1 | 19.8 | 19.9 |
| 2026-04 | 16.6 | 16.2 | 16.9 | 18.2 | 17.7 | 18.1 |
| 2026-05 | 21.7 | 18.9 | 18.7 | 19.6 | 18.9 | 19.4 |
| 2026-06 | 19.7 | 21.0 | 20.5 | 21.8 | 19.5 | 19.6 |
| 2026-07 | 18.5 | 21.3 | 20.4 | 21.7 | 19.9 | 20.1 |
| 2026-08 | 21.2 | 21.8 | 21.1 | 21.7 | 20.3 | 19.8 |
| 2026-09 | 21.1 | 20.4 | 20.2 | 20.6 | 19.3 | 18.9 |
| 2026-10 | 18.2 | 18.3 | 19.1 | 19.3 | 18.3 | 17.8 |
Nov–Dec 2025 (17.7, 16.1) and May 2026 (21.7) are misses for every model.

## 6. Extended exploratory evaluation (long-history models only; 101 origins, target months 2018-04…2026-10)
| Model | MAE | RMSE | MAPE % | Bias |
|---|---:|---:|---:|---:|
| A seasonal naive | 1.991 | 2.682 | 10.3 | +1.53 |
| B long target-history | **1.827** | **2.381** | 9.3 | +0.60 |
| C long F4 | 2.563 | 3.212 | 13.0 | +0.58 |
MAE by target year (A / B / C): 2018 2.41/1.19/1.60 · 2019 1.15/1.67/1.91 · 2020 2.26/2.44/2.63 · 2021 1.29/2.07/2.02 · 2022 2.58/2.10/2.58 · 2023 3.36/2.75/3.57 · 2024 2.32/1.97/4.86 · 2025 1.26/0.93/2.38 · 2026 1.33/1.05/1.48. C is worse than B in 8 of 9 years (2021 ≈ tie). B vs C over all 101 origins: C better in 30/101 months, HAC p = 0.001 / 0.003, block CI of mean (B−C) [−1.27, −0.28]; B vs naive: −8.2 % MAE, p = 0.25 / 0.29 (not distinguishable); naive vs C: p = 0.017 / 0.025 (C worse).
Chart: `charts/04_extended_mae_by_year.png`. 2025–26 is the window in which the target-history model is best relative to naive (−24 %); over the longer evaluation its advantage over naive is small and not established.
