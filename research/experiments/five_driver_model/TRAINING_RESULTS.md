# Training Results

## Final model fit
- Model: B_F5_RESID_RIDGE (baseline Ridge α=10 on 154 BASE rows; residual Ridge α=100 on 54 five-driver rows).
- Training target months 2021-05..2026-10 (origins 2020-05..2025-10); **54 five-driver rows**.
- In-sample MAE 1.35 (not a performance measure). Reload/refit check: max abs difference 0.0.
- Model selection (inner validation MAE at final window, 41 inner folds): B-Ridge 1.712, B-ENet 1.986, A-Ridge 2.341, A-ENet 2.736.

## Out-of-sample, h=12, 22 months (MAE / RMSE / MAPE% / bias; train rows)
| Model | MAE | RMSE | MAPE | bias | train rows |
|---|---|---|---|---|---|
| D target-history long | 0.985 | 1.321 | 5.11 | −0.02 | 118–139 |
| C4 resid long | 1.034 | 1.397 | 5.23 | −0.46 | 68–87 |
| D target-history restricted | 1.074 | 1.442 | – | – | 20–39 |
| **B five-driver resid Ridge** | **1.281** | **1.656** | 6.39 | −0.83 | 20–39 |
| E seasonal naive | 1.294 | 1.747 | 6.91 | +0.71 | – |
| B resid Elastic Net | 1.404 | 1.785 | | | 20–39 |
| B resid XGBoost | 1.424 | 1.742 | | | |
| A direct Elastic Net | 1.668 | 1.993 | | | |
| A direct XGBoost | 1.772 | 2.180 | | | |
| **A five-driver direct Ridge** | **1.896** | **2.323** | 10.41 | +1.47 | 20–39 |
| A direct Ridge α=10 | 1.940 | 2.280 | | | |
| C four-driver direct (same rows) | 2.256 | 2.615 | | | 20–39 |

## Fold-level MAE (h=12)
| Model | F1 | F2 | F3 | F4 |
|---|---|---|---|---|
| E naive | 0.82 | 1.70 | 1.53 | 1.04 |
| D target-history long | 0.65 | 1.22 | 1.09 | 0.98 |
| D target-history restricted | 0.98 | 1.32 | 1.01 | 0.95 |
| B five-driver resid | 0.95 | 1.49 | 1.53 | 1.09 |
| A five-driver direct | 2.50 | 1.58 | 1.98 | 1.35 |
| C four-driver direct | 3.17 | 2.11 | 2.07 | 1.39 |

The five-driver residual model is worse than target-history in every fold except it beats naive in F1/F2 only. Folds have 4–6 months each; fold differences are noisy.

## Other horizons (exploratory; separate; same 22 test months)
- h=6: A five-driver Ridge α=10 MAE 1.010 / RMSE 1.319 (best of all h=6 models), nested-tuned A 1.190, four-driver restr 1.175, naive 1.262, target-history restr 1.306, B resid 1.636. The α=10 result is one of many configurations examined at a short window, so it is **not** claimed as a finding; the nested-tuned (non-peeking) version, 1.190, is 6% better than naive and not statistically established.
- h=3: naive 1.262 best; five-driver A Ridge 1.405; B resid 1.651.

Files: `predictions.csv`, `fold_results.csv`, `metrics.json`, `actual_vs_predicted.png`, `fold_mae.png`, `mae_by_horizon.png`, `residual_plots.png`.
