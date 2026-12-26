# Methodology

## Target and horizon
`target_y_mn_kg` (monthly exports, Mn kg). Direct h-step forecasting; origin month = target − h. Primary h = 12; h = 6 and h = 3 reported separately and as exploratory.

## Availability rules (lags)
Tea Board target: published ~3 months late, so features use y at lag h+3, h+4, h+5. FX/rainfall/price lag 1, ONI lag 2. Buyer Demand: the latest month whose 6-month Türkiye+Azerbaijan Comtrade window had *first been released* by the end of the origin month (actual release-date rule; fixed-lag-6 is not used). Training rows for a test target t require row month ≤ t − h − 3 (their target is known at the forecast time).

## Features
BASE (8): three target lags, rolling 3-mean, seasonal mean (up to 3 same-month terms), seasonal term count, sin/cos month. Drivers (10): FX (2: 3m and 12m log change), ONI (2), Rain (2), Price (2), Buyer (2: log level of 3-month direction index and its 3m log change). F5 = BASE + 10 drivers (18). Preprocessing (StandardScaler) is fit on training rows only.

## Models
- **A direct**: Ridge / Elastic Net / XGBoost (fixed v1.3.0-style settings, untuned) on F5.
- **B baseline+residual**: baseline = Ridge(α=10) on BASE features. Baseline forecasts for each past row come from a rolling-origin fit using only data available then (≥36 rows); residual = actual − that out-of-sample forecast (never fitted-value residuals). Residual model (regularised) on the five drivers only; final = baseline forecast + predicted residual.
- References: C four-driver (direct and residual), D target-history only (long and restricted-row), E seasonal naive (mean of same month in earlier years).

## Validation
Expanding window, refit at every test month; test months 2025-01..2026-10 (22) for every horizon; identical origins/test rows across models; min 20 training rows; training counts per origin saved in `predictions.csv` (`n_train`). Folds: F1 2025-01..06, F2 2025-07..12, F3 2026-01..06, F4 2026-07..10.

## Nested tuning
For each outer test target, hyperparameters are chosen by an inner chronological validation: each inner target s is predicted by a model trained on rows with month ≤ s − h − 3 (prefix of the training window), min 8 inner training rows, ≥4 inner folds (else default), MAE criterion, ties → stronger regularisation. Ridge α ∈ {1000,300,100,30,10,3,1}; Elastic Net α ∈ {1,.3,.1,.03,.01} × l1 ∈ {.2,.6}. The outer test month is never in the inner folds. No origin fell back to defaults.

## Inference
Diebold–Mariano-type test with Bartlett HAC (lags 2 and 5), block bootstrap CIs (blocks 3/6), effective sample size from lag-1 autocorrelation; absolute and squared loss. The 22 months are autocorrelated (n_eff ≈ 13 for the best case), so p-values are indicative only.

## Driver contribution
(i) Standardised contribution = coefficient × z-score at each test row, averaged over origins; (ii) leave-one-driver-out (LODO) refits with identical origins; (iii) coefficient sign stability. These measure *model* contribution/association, not causation.

## Reproducibility
Scripts `scripts/01..06`, `fd_lib.py`; single-thread BLAS; seeds 20261227/28; fixed-α variants reproduce prior experiments to ~4e-15.
