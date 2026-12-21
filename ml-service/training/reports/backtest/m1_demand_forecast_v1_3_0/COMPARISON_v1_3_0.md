# Candidate 1.3.0 - combined evaluation (independent backtest)

1.3.0 = calendar-aligned state-space ETS (missing months NaN) + shared training/serving feature semantics + NaN `target_lag_12`. Backtest produced by the version-specific pipeline (`reports/backtest/m1_demand_forecast_v1_3_0/`, 152 origins, same protocol). Not promoted; v1 remains the default.

## Component consistency check (does the combined run behave like its parts?)

| Component in 1.3.0 backtest | Compared with | Max abs difference (mn kg) |
|---|---|---|
| seasonal mean | v1 | 0.00e+00 |
| ETS | 1.1.0 state-space ETS | 0.00e+00 |
| XGBoost | 1.2.0 aligned features | 0.00e+00 |
| ensemble | mean of the three components above | 1.07e-14 |

## Ensemble accuracy (mn kg)

| Split | Version | MAE | RMSE | MAPE % | WAPE % | Bias |
|---|---|---|---|---|---|---|
| Overall (152) | 1.0.0 (baseline) | 1.734 | 2.237 | 8.05 | 7.50 | +0.748 |
|  | 1.1.0 | 1.701 | 2.199 | 7.88 | 7.35 | +0.733 |
|  | 1.2.0 | 1.734 | 2.237 | 8.05 | 7.50 | +0.748 |
|  | 1.3.0 | 1.701 | 2.199 | 7.88 | 7.35 | +0.733 |
| | v1 as served (legacy inputs) | 1.743 | 2.251 | 8.08 | 7.53 | +0.763 |
| Pre-validation (<=2020) | 1.0.0 (baseline) | 1.546 | 1.923 | 6.60 | 6.36 | +0.486 |
|  | 1.1.0 | 1.514 | 1.872 | 6.46 | 6.23 | +0.475 |
|  | 1.2.0 | 1.546 | 1.923 | 6.60 | 6.36 | +0.486 |
|  | 1.3.0 | 1.514 | 1.872 | 6.46 | 6.23 | +0.475 |
| Validation (2021-22) | 1.0.0 (baseline) | 2.000 | 2.776 | 9.75 | 9.23 | +0.935 |
|  | 1.1.0 | 1.985 | 2.752 | 9.65 | 9.16 | +0.911 |
|  | 1.2.0 | 2.000 | 2.776 | 9.75 | 9.23 | +0.935 |
|  | 1.3.0 | 1.985 | 2.752 | 9.65 | 9.16 | +0.911 |
| Test (2023-24, 23) | 1.0.0 (baseline) | 2.335 | 2.883 | 13.00 | 12.16 | +1.766 |
|  | 1.1.0 | 2.277 | 2.867 | 12.65 | 11.86 | +1.747 |
|  | 1.2.0 | 2.335 | 2.883 | 13.00 | 12.16 | +1.766 |
|  | 1.3.0 | 2.277 | 2.867 | 12.65 | 11.86 | +1.747 |
| | v1 as served (legacy inputs) | 2.306 | 2.848 | 12.84 | 12.01 | +1.732 |

## Interval coverage (%)

| Split | Level | 1.0.0 | 1.1.0 | 1.2.0 | 1.3.0 | v1 as served |
|---|---|---|---|---|---|---|
| Overall 2018-24 (n=81) | 50% | 51.9 | 48.1 | 51.9 | 48.1 | 50.6 |
| Overall 2018-24 (n=81) | 80% | 67.9 | 66.7 | 67.9 | 66.7 | 69.1 |
| Overall 2018-24 (n=81) | 90% | 79.0 | 75.3 | 79.0 | 75.3 | 79.0 |
| Test 2023-24 (n=23) | 50% | 39.1 | 39.1 | 39.1 | 39.1 | 43.5 |
| Test 2023-24 (n=23) | 80% | 60.9 | 56.5 | 60.9 | 56.5 | 65.2 |
| Test 2023-24 (n=23) | 90% | 78.3 | 73.9 | 78.3 | 73.9 | 82.6 |

Average 80% interval width (mn kg): 1.0.0: overall 4.71 / test 4.94, 1.1.0: overall 4.40 / test 4.72, 1.2.0: overall 4.71 / test 4.94, 1.3.0: overall 4.40 / test 4.72

## Serving interval quantiles

| Quantile | 1.0.0 | 1.1.0 | 1.2.0 | 1.3.0 |
|---|---|---|---|---|
| q05 | -4.155 | -4.385 | -4.155 | -4.385 |
| q10 | -3.250 | -3.287 | -3.250 | -3.287 |
| q25 | -1.967 | -1.788 | -1.967 | -1.788 |
| q75 | 0.563 | 0.534 | 0.563 | 0.534 |
| q90 | 1.858 | 1.752 | 1.858 | 1.752 |
| q95 | 2.347 | 2.369 | 2.347 | 2.369 |

## Promotion gate - 1.3.0 vs explicitly named baseline 1.0.0 (non-inferiority; NOT evidence of significant improvement)

| Criterion | 1.3.0 | Baseline 1.0.0 | Limit | Result |
|---|---|---|---|---|
| overall ensemble MAE | 1.701 | 1.734 | 1.784 | PASS |
| 2023-24 ensemble MAE | 2.277 | 2.335 | 2.435 | PASS |
| overall ensemble RMSE | 2.199 | 2.237 | 2.337 | PASS |
| 50% interval coverage, overall_2018_2024 | 48.148 | 51.852 | 46.852 | PASS |
| 80% interval coverage, overall_2018_2024 | 66.667 | 67.901 | 62.901 | PASS |
| 90% interval coverage, overall_2018_2024 | 75.309 | 79.012 | 74.012 | PASS |
| 50% interval coverage, test_2023_2024 | 39.130 | 39.130 | 34.130 | PASS |
| 80% interval coverage, test_2023_2024 | 56.522 | 60.870 | 55.870 | PASS |
| 90% interval coverage, test_2023_2024 | 73.913 | 78.261 | 73.261 | PASS |

**Gate: PASS** (largest coverage change -4.3 pp; one test-phase origin = 4.3 pp). Promotion requires your explicit approval and has NOT been performed.

## 2025 served forecasts (mn kg): ensemble [seasonal / ETS / XGBoost]

| Target | v1 | 1.1.0 | 1.2.0 | 1.3.0 | 1.3.0 minus v1 |
|---|---|---|---|---|---|
| 2025-01 | 19.610 [19.77/19.11/19.95] | 19.691 [19.77/19.35/19.95] | 19.501 [19.77/19.11/19.62] | 19.582 [19.77/19.35/19.62] | -0.028 |
| 2025-02 | 18.301 [17.92/17.49/19.49] | 18.537 [17.92/18.20/19.49] | 18.324 [17.92/17.49/19.56] | 18.561 [17.92/18.20/19.56] | +0.260 |
| 2025-03 | 20.177 [20.06/19.11/21.36] | 20.404 [20.06/19.80/21.36] | 20.038 [20.06/19.11/20.94] | 20.266 [20.06/19.80/20.94] | +0.089 |
| 2025-04 | 16.271 [16.12/16.59/16.10] | 15.631 [16.12/14.67/16.10] | 16.550 [16.12/16.59/16.94] | 15.910 [16.12/14.67/16.94] | -0.360 |
| 2025-05 | 19.656 [19.27/18.92/20.78] | 20.024 [19.27/20.03/20.78] | 19.256 [19.27/18.92/19.57] | 19.623 [19.27/20.03/19.57] | -0.033 |
| 2025-06 | 20.623 [20.81/20.16/20.90] | 20.762 [20.81/20.58/20.90] | 20.623 [20.81/20.16/20.90] | 20.762 [20.81/20.58/20.90] | +0.139 |
| 2025-07 | 20.741 [20.81/21.24/20.17] | 20.860 [20.81/21.60/20.17] | 21.046 [20.81/21.24/21.09] | 21.165 [20.81/21.60/21.09] | +0.424 |
| 2025-08 | 20.638 [19.95/21.07/20.90] | 20.590 [19.95/20.92/20.90] | 20.283 [19.95/21.07/19.84] | 20.236 [19.95/20.92/19.84] | -0.402 |
| 2025-09 | 20.874 [20.15/20.10/22.38] | 20.753 [20.15/19.74/22.38] | 20.874 [20.15/20.10/22.38] | 20.753 [20.15/19.74/22.38] | -0.120 |
| 2025-10 | 20.163 [20.01/19.10/21.38] | 20.151 [20.01/19.07/21.38] | 20.522 [20.01/19.10/22.45] | 20.510 [20.01/19.07/22.45] | +0.347 |
| 2025-11 | 19.565 [19.44/18.58/20.67] | 19.378 [19.44/18.02/20.67] | 19.293 [19.44/18.58/19.86] | 19.107 [19.44/18.02/19.86] | -0.458 |
| 2025-12 | 20.046 [20.31/19.19/20.64] | 19.815 [20.31/18.49/20.64] | 20.046 [20.31/19.19/20.64] | 19.815 [20.31/18.49/20.64] | -0.232 |

1.3.0 vs v1 2025 ensemble change: mean |d| = 0.241, max |d| = 0.458.

80% intervals (lower-upper): 2025-01: v1 16.4-21.5 vs 1.3.0 16.3-21.3; 2025-06: v1 17.4-22.5 vs 1.3.0 17.5-22.5; 2025-12: v1 16.8-21.9 vs 1.3.0 16.5-21.6

## Missing `target_lag_12` handling (Decision 4A)

| Target | v1 served lag_12 | 1.3.0 served lag_12 | 1.3.0 missing-indicator |
|---|---|---|---|
| 2005-12 | 22.073 (origin-value fallback) | None (NaN) | 1 |
| 2019-01 | 21.423 (origin-value fallback) | None (NaN) | 1 |
| 2024-11 | 20.356 (origin-value fallback) | None (NaN) | 1 |

## Explanation endpoint verification on 1.3.0 (13 targets: all 2025 months + 2024-11)

| Check | Max abs error (mn kg) |
|---|---|
| shap_additivity | 6.98e-06 |
| shap_vs_xgb_component | 4.60e-05 |
| seasonal_vs_component | 4.70e-05 |
| ets_recon | 2.13e-14 |
| ets_vs_component | 4.73e-05 |
| contrib_vs_point | 5.00e-05 |
