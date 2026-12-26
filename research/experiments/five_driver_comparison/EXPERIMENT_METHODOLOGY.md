# Experiment methodology

**Question:** does adding Buyer Demand (basket B1 = Turkiye + Azerbaijan, release-aware) to the four-driver feature set improve a direct 12-month-ahead forecast of monthly tea exports? Nothing here trains or promotes a production model.

## Inherited conventions (read from v1.3.0 metadata and the data-acquisition audit)
- Target: monthly export quantity in million kg (`target_y_mn_kg`, TEA_EXPORT_QTY_KG). v1.3.0 is a *direct h=12* model evaluated by rolling-origin backtests: the forecast for month t is made at origin t-12. This is preserved.
- v1.3.0's own backtest (2012-2024, 152 origins, ensemble, uses a different dataset) is **not comparable** to the numbers here and is not used as a benchmark.

## Why the existing protocol cannot be copied as is
The 54-row common sample (2021-05..2026-10, with gaps) is too small for v1.3.0's protocol. I therefore use a stricter, smaller one (pre-specified before any model was run):
- **Training rows** for test target t: rows whose own *target was already published at origin t-12*, i.e. month <= t-15 (assumed Tea Board publication lag of 3 months). Only rows from the common 54 are used, for both models.
- **Minimum 20 training rows** per refit. This leaves **22 test months: 2025-01..2026-10** (all present in the common data), with 20..39 training rows. Earlier months of the 54 are used for training only.
- **Rolling-origin, expanding window, refit at every test month.** Folds for reporting: F1 2025-01..06, F2 2025-07..12, F3 2026-01..06, F4 2026-07..10 (6/6/6/4 months). No random splits, no shuffling, no CV.
- No hyperparameters tuned on any evaluation data (see below); no feature selection.

## Models (same rows, same horizon, same folds for all)
| Name | Tier | Description |
|---|---|---|
| RIDGE_F5 | **primary** | five drivers: baseline target-history features + FX(2) + ONI(2) + rain(2) + World Bank Colombo price(2) + Buyer Demand direct imports from Sri Lanka (2) = 18 features |
| RIDGE_F4 | **primary reference** | identical to RIDGE_F5 minus the two buyer features (16 features) |
| NAIVE_SEASONAL | **primary baseline** | mean of the same calendar month 2, 3, 4 years before the target (`y_seas_mean`; the same idea as v1.3.0's "seasonal mean 3yr", but lagged by one year because t-12 is not published at the origin) |
| NAIVE_PERSIST, RIDGE_BASE (target history only), RIDGE_F5_FULL (+ total-market buyer features), RIDGE alpha 1 and 30, XGB_F4 / XGB_F5 | exploratory | context and robustness only |
Ridge: `StandardScaler` + `Ridge(alpha=10)`, fitted inside each refit on the training rows only; alpha fixed a priori (1 and 30 are exploratory). XGBoost uses the v1.3.0 settings unchanged (160 trees, depth 2, lr 0.05, subsample 0.9, colsample 0.9, seed 42). Primary algorithm was chosen as Ridge before running because with 20-39 rows and 16-18 features a regularised linear model is the least flexible reasonable choice.

## Buyer Demand features (from the acquisition step)
For origin o, source month m* = latest month whose 6-month window of Turkiye+Azerbaijan imports had been **first released by UN Comtrade by the end of o** (and m* >= o-9). `buyer_B1_dir_log3` = ln(3-month mean of imports from Sri Lanka at m*), `dir_logchg3` = ln(mean3(m*)/mean3(m*-3)). Values are the latest revision, not as-first-published.

## Metrics
MAE, RMSE (Mn kg), MAPE and sMAPE (valid: all actuals are 15.3-26.0 Mn kg, none near zero), WAPE, bias, R². R² is computed against the mean of the 22 test actuals, so negative values mean worse than that constant; with 22 points and strong seasonality it is a coarse summary.
Paired comparison: per-month absolute-error differences, count of months won, Wilcoxon signed-rank p (unadjusted), 95% moving-block-bootstrap CI (block 4, 10,000 resamples) of the mean difference. These tests treat months as exchangeable although errors are autocorrelated (lag-1 residual autocorrelation 0.3-0.5), so p-values are optimistic.

## Sensitivity runs (not primary)
1. Fixed-lag-6 B1 dataset (`m1_five_driver_common_B1_fixedlag6.csv`, 69 rows, assumed 6-month release lag, release dates ignored): same protocol; gives 35 test months. Reported both on its own 35 months and restricted to the 22 primary months.
2. Excluding test months whose target is one of the 3 derived values (2025-03..05) or whose inputs include them (rows 2026-06..2026-10): 14 test months remain.

## Reproducibility
`scripts/01_verify_dataset.py` -> `02_run_experiment.py` -> `03_leakage_tests.py` (run with `ml-service/.venv`; Python 3.13, scikit-learn 1.6.0, xgboost 3.4.1, pandas 2.2.3, numpy 2.2.1, scipy 1.18.1). Input hashes: `metrics.json` and `dataset_verification_results.json`. Models are refitted per origin and not persisted; no model artifacts exist.
