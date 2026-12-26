# Feature configurations for experimental training (no model has been trained)

Dataset: `processed/m1_real_data_training_candidate.csv` (154 rows, target month 2014-01..2026-10, horizon 12 months, target-lag 3). Sensitivity: `..._ylag6.csv`. Column-level definitions: `processed/feature_configurations.csv`. Target column: `target_y_mn_kg` (monthly tea export, million kg).

| Config | Features | Complete rows |
|---|---|---:|
| Baseline | y_m15, y_m16, y_m17, y_roll3_mean, y_seas_mean, y_seas_n_terms, cal_sin, cal_cos | 154 |
| A | Baseline + fx_logchg_3m, fx_logchg_12m, oni_latest, oni_chg_3m | 154 |
| B | A + rain_latest, rain_3m_mean | 154 |
| C | A + price_usd_latest, price_usd_logchg_3m | 152 |

Use the `complete_<config>` column to select rows; do not impute.

## Decisions and why
- **ONI only; RONI excluded.** Both describe the same ENSO signal (I did not compute their correlation in this session; they differ only in the definition of the Nino-3.4 anomaly), so using both adds collinearity without new information. No specific justification for RONI was found. RONI stays in `processed/oni_roni_monthly.csv` for later comparison.
- **No buyer demand.** Comtrade coverage was too incomplete (see phase-1 reports) and was not used.
- **Experiment C uses World Bank Colombo auction price in USD only.** It covers all 184 months, is a Sri Lankan auction series, and has one suspect month (2023-07, masked). Rejected alternatives: F&W LKR price (14 months unavailable; LKR price embeds the exchange rate that Experiment A already contains); Tea Board sub-district mean (unweighted average over sub-districts, not a national price). Residual caveat: the WB figure is a monthly average whose definition (grade mix) is set by the World Bank, not verified by us.
- **Target-lag 3 months is the primary assumption** (see FEATURE_AVAILABILITY_REPORT). Sensitivity file uses 6.
- **Same-month-last-year (t-12) is not available** at a 12-month horizon with lag 3; seasonality is carried by y_seas_mean (t-24, t-36, t-48) and calendar terms. First rows have only 1-2 seasonal terms (`y_seas_n_terms`).
- Features are small in number on purpose: 154 rows. Lagged target features are mutually correlated (r 0.81-0.84 between y_roll3_mean and each lag); this is a known redundancy.
- **Descriptive facts only:** over all 154 rows, correlation of the target with y_seas_mean is 0.67 and with y_roll3_mean 0.44; with the exogenous features it lies between -0.18 (price_usd_latest) and 0.01, i.e. |r| < 0.2. These were computed in-sample on the full period and are not evidence for or against any model; they suggest exogenous drivers may add little linearly.

Evaluation guidance (not executed): use rolling-origin (expanding window) validation ordered by `month`; never random splits; treat 2020-2022 as regime-break periods; compare A/B/C against Baseline on the same rows (rows where complete_C is true).
