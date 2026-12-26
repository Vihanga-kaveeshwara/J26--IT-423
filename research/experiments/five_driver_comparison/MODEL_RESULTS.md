# Model results (primary protocol: 22 test months 2025-01..2026-10; training 20-39 rows; h=12)

Overall out-of-sample metrics (Mn kg; source `metrics.json`, `predictions.csv`, `fold_results.csv`):
| Model | Tier | MAE | RMSE | MAPE % | sMAPE % | bias | R² |
|---|---|---:|---:|---:|---:|---:|---:|
| NAIVE_SEASONAL | primary baseline | **1.294** | **1.747** | 6.91 | 6.59 | +0.71 | 0.163 |
| RIDGE_F4 (four drivers) | primary reference | 2.316 | 2.742 | 12.11 | 11.26 | +1.79 | -1.062 |
| RIDGE_F5 (five drivers) | **primary** | 1.940 | 2.280 | 10.24 | 9.69 | +1.22 | -0.426 |
| RIDGE_BASE (target history only) | exploratory | 1.074 | 1.442 | 5.62 | 5.57 | -0.02 | 0.430 |
| NAIVE_PERSIST | exploratory | 1.907 | 2.453 | 9.71 | 9.82 | -0.08 | -0.650 |
| RIDGE_F5_FULL | exploratory | 1.998 | 2.378 | 10.56 | 9.97 | +1.17 | -0.551 |
| XGB_F4 | exploratory | 1.600 | 1.954 | 8.43 | 8.06 | +0.87 | -0.047 |
| XGB_F5 | exploratory | 1.772 | 2.180 | 9.33 | 8.99 | +0.69 | -0.304 |
Test actuals range 16.1-22.4 Mn kg. (MAE 1.29 is about 7 percent of the mean level.)

## Fold-by-fold MAE (RMSE in `fold_results.csv`)
| Fold | n | NAIVE_SEASONAL | RIDGE_BASE | RIDGE_F4 | RIDGE_F5 | XGB_F4 | XGB_F5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1 2025-01..06 | 6 | 0.82 | 0.98 | 3.47 | 2.84 | 2.50 | 2.82 |
| F2 2025-07..12 | 6 | 1.70 | 1.32 | 2.93 | 1.80 | 1.60 | 1.45 |
| F3 2026-01..06 | 6 | 1.53 | 1.01 | 1.37 | 1.53 | 0.96 | 1.16 |
| F4 2026-07..10 | 4 | 1.04 | 0.95 | 1.08 | 1.42 | 1.23 | 1.60 |

## Actual vs predicted (Mn kg; plot: `actual_vs_predicted_primary.png`)
| target | n_train | actual | NAIVE_SEASONAL | RIDGE_BASE | RIDGE_F4 | RIDGE_F5 |
|---|---:|---:|---:|---:|---:|---:|
| 2025-01 | 20 | 18.00 | 18.54 | 19.36 | 22.45 | 21.53 |
| 2025-02 | 21 | 18.63 | 20.22 | 19.90 | 22.54 | 21.83 |
| 2025-03 | 22 | 21.77 | 21.52 | 20.08 | 22.52 | 21.87 |
| 2025-04 | 23 | 16.79 | 16.22 | 17.32 | 21.03 | 20.73 |
| 2025-05 | 24 | 20.73 | 20.42 | 19.77 | 24.00 | 23.45 |
| 2025-06 | 25 | 21.52 | 23.17 | 21.55 | 25.71 | 25.05 |
| 2025-07 | 26 | 22.39 | 22.93 | 22.16 | 25.61 | 24.64 |
| 2025-08 | 27 | 21.77 | 23.14 | 22.36 | 25.23 | 23.19 |
| 2025-09 | 28 | 21.82 | 21.85 | 20.97 | 23.18 | 20.97 |
| 2025-10 | 29 | 20.01 | 19.79 | 19.52 | 21.24 | 20.14 |
| 2025-11 | 29 | 17.72 | 21.30 | 20.22 | 21.50 | 20.37 |
| 2025-12 | 30 | 16.12 | 20.62 | 19.38 | 20.67 | 19.63 |
| 2026-01 | 31 | 18.96 | 17.87 | 17.51 | 19.34 | 18.45 |
| 2026-02 | 31 | 18.21 | 19.84 | 18.37 | 20.34 | 21.05 |
| 2026-03 | 32 | 18.15 | 19.96 | 18.45 | 19.82 | 19.94 |
| 2026-04 | 33 | 16.61 | 16.16 | 16.14 | 17.65 | 18.12 |
| 2026-05 | 34 | 21.73 | 18.86 | 18.24 | 18.93 | 19.38 |
| 2026-06 | 35 | 19.71 | 21.04 | 19.51 | 19.50 | 19.55 |
| 2026-07 | 36 | 18.48 | 21.26 | 19.97 | 19.95 | 20.07 |
| 2026-08 | 37 | 21.20 | 21.78 | 20.73 | 20.26 | 19.81 |
| 2026-09 | 38 | 21.15 | 20.43 | 19.44 | 19.31 | 18.93 |
| 2026-10 | 39 | 18.23 | 18.32 | 18.37 | 18.30 | 17.75 |

## Residual analysis (forecast - actual)
| Model | mean | sd | lag-1 autocorr | Shapiro p | range |
|---|---:|---:|---:|---:|---|
| NAIVE_SEASONAL | +0.71 | 1.64 | 0.07 | 0.58 | -2.87..+4.50 |
| RIDGE_F4 | +1.79 | 2.13 | 0.49 | 0.21 | -2.80..+4.54 |
| RIDGE_F5 | +1.22 | 1.97 | 0.32 | 0.13 | -2.36..+3.94 |
The two driver models over-forecast systematically in 2025 (mostly +3 to +4.5 Mn kg in 2025-01..08, except 2025-03), when training data still came from the high-export 2021-2022 period; this error shrinks in 2026 as recent months enter the training set. Residuals of both are positively autocorrelated, so the 22 errors are not independent.

## Findings
- **Reasonable forecasts?** Only the simple models. The five-driver Ridge has MAE 1.94 (10.2 % MAPE) and **is worse than the seasonal naive baseline (1.29) and than a Ridge on target history alone (1.07)**. Adding all four verified drivers to target history made the Ridge worse (1.07 -> 2.32); adding buyer demand on top cut part of that loss.
- The pre-specified primary test therefore asks whether F5 is better than F4: yes in MAE (-16.2 %), but both are beaten by the baselines.
