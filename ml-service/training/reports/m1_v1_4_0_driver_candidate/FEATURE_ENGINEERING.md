# v1.4.0 candidate – feature engineering (feature spec `origin_features/3`, driver spec `driver_spec/1`)

Code: `training/m1_drivers.py` (new, additive; `m1_features.py` / v1.3.0 untouched). Setup unchanged: direct 12-month forecasting, forecast origin t = target − 12, ensemble = mean(seasonal mean 3-yr, state-space ETS, XGBoost).

| # | Feature | Group | Definition at origin t | Raw months read | Availability lag | If unavailable |
|---|---|---|---|---|---|---|
| 1–5 | target_lag_1, target_lag_12, target_rolling_std_6, target_change_1, target_pct_change_1 | target history | unchanged from `origin_features/2` | ≤ t | – | NaN + missing-indicator (as v1.3.0) |
| 6–8 | target_month, target_month_sin, target_month_cos | calendar | month of t+12 | – | – | – |
| 9 | fx_logchg_3m | driver:fx_usd_lkr | ln(FX[t−1]/FX[t−4]) | t−1, t−4 | 1 | NaN → training median, flagged `unavailable_defaulted_to_training_median` |
| 10 | fx_logchg_12m | driver:fx_usd_lkr | ln(FX[t−1]/FX[t−13]) | t−1, t−13 | 1 | same |
| 11 | oni_latest | driver:oni_anomaly | ONI[t−2] | t−2 | 2 | same |
| 12 | oni_chg_3m | driver:oni_anomaly | ONI[t−2] − ONI[t−5] | t−2, t−5 | 2 | same |

Rules
- **No leakage:** every driver month read is ≤ t − lag; the code asserts it. Training rows use the same function as serving (`build_driver_columns` → `driver_feature_row`), tested for train/serve parity.
- **Training rows:** origins ≥ 2001-02 (first origin where 12-month FX change exists in the single consistent G.5 source). Earlier rows are dropped (not imputed), for the candidate and for every comparison arm, so driver columns have no missing values at fit time and no driver missing-indicator exists (the availability artefact of experiment v1 is removed).
- **Missing at serving:** the fitted median imputer substitutes the training median (identical mechanism for every feature); the API reports status, source months and the limit month. Nothing is interpolated or invented.
- **XGBoost inputs exposed:** 12 raw features + the same transformed names/values (the imputer's missing-indicator columns remain for target-history features) in `xgboost_inputs`, plus `feature_groups`, `feature_lags` and `explanation_scope`.
- **Hyper-parameters** unchanged from v1.3.0 (160 trees, depth 2, lr 0.05, subsample 0.9, colsample 0.9, seed 42).
