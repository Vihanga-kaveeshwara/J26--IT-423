# Experiment methodology — long-history vs restricted-history comparison

Research experiment only. Nothing is promoted; production v1.3.0, the production pointer, all datasets, the previous five-driver experiment and the diagnosis reports were only read.

## 1. Question and hypotheses
Why did the driver models lose to target-history models in the 54-row experiment?
* **A** weak driver signal · **B** training sample restricted by the Buyer Demand rows · **C** unstable level (2021–22 step-down) · **D** a combination.
Predictions that separate them:
* If **B** dominates → four-driver Ridge on long history should approach/beat target-history on long history, and long-history F4 should be much better than restricted F4.
* If **A** dominates → F4 stays worse than target-history even with 118–137 rows, in most years, not only in 2025–26.
* If **C** dominates → recent windows or a baseline-plus-residual form should repair F4 while the full-history fit does not.

## 2. What was reviewed first (not assumed correct)
Read: previous `EXPERIMENT_METHODOLOGY`, `MODEL_RESULTS`, `DATASET_VERIFICATION_REPORT`, `diagnosis/MODEL_DIAGNOSIS`, `VALIDATION_METHODOLOGY_REVIEW`, `IMPROVEMENT_PROPOSALS`; inspected both datasets (`DATASET_AND_SAMPLE_COMPARISON.md`).
* Inherited **unchanged**: horizon h=12 (origin = target − 12), training rows with month ≤ target − 15 (assumed 3-month Tea Board lag), feature lags (target 15, FX/rain/price 13, ONI 14 — re-audited from the `*_source_month` columns of both datasets), Ridge α=10 with `StandardScaler`, 22 test months 2025-01…2026-10, folds 6/6/6/4.
* **Documented caveats carried over from the diagnosis (not "fixed" here):** the 3-month lag rests on 26 PDF upload dates; 2025–26 is an easy window for the seasonal baseline; the 22 months are autocorrelated. They are addressed by (i) an assumed-lag-6 sensitivity (long history, B and C only), (ii) an *extended* exploratory evaluation (101 origins, 2018-04…2026-10) for long-history models, (iii) HAC/block-bootstrap inference with effective n.
* No correction of the previous availability rules was necessary.

## 3. Datasets
* **Long history:** `m1_real_data_training_candidate.csv` (154 rows, 2014-01…2026-10, four-driver features, sha256 `d2c56420…`). Rows without all F4 features are dropped from training (2024-08, 2024-11: masked 2023-07 price) — never imputed.
* **Restricted:** `m1_five_driver_common_B1.csv` (54 rows, 2021-05…2026-10, as-of release rule, sha256 `4c137707…`). Fixed-lag-6 and B2 data are **not** used as primary evidence.
* On the 54 common rows all 31 shared columns and the target are identical in both files (checked).
* Sensitivity only: `m1_real_data_training_candidate_ylag6.csv` (target lag 18; training month ≤ t−18).

## 4. Models (all direct h=12; refit at every test month on training rows only)
| ID | Role | Description | Training rows (22 origins) |
|---|---|---|---|
| A `A_NAIVE_SEASONAL` | primary | mean of same month 2/3/4 years earlier (`y_seas_mean`) | none |
| B `B_LONG_BASE` | primary | Ridge, 8 target-history features, all admissible rows since 2014 | 118–139 |
| C `C_LONG_F4` | primary | Ridge, 16 features (BASE + FX, ONI, rain, price), long history | 118–137 |
| D `D_RESTR_F4` | primary | same 16 features, the 20–39 common-54 rows | 20–39 |
| E `E_RESTR_F5` | primary | D + 2 Buyer Demand features, **identical rows to D** | 20–39 |
| `RESTR_BASE` | reference | target-history Ridge on the common rows | 20–39 |
Ridge = `StandardScaler` + `Ridge(alpha=10)` (fixed a priori, **not tuned**). BASE features (y_m15, y_m16, y_m17, y_roll3_mean, y_seas_mean, y_seas_n_terms, cal_sin, cal_cos) keep their original definition; note `y_seas_n_terms` is constant (3) in the restricted data but 1–3 in 2014–15 rows of the long data, and `y_roll3_mean` is an exact linear combination of the lags (harmless to Ridge).
**D vs E** differ only by the two Buyer Demand features; rows, origins, target, scaler, α, metrics are identical (verified by predictions reproducing the previous experiment to 4·10⁻¹⁵).

## 5. Exploratory experiments (kept separate from primary results)
* **Recent windows:** last 24/36/60 admissible rows; **matched-N:** the most recent n rows with n = the restricted row count at that origin (separates *how many* rows from *which* rows).
* **Driver ablation (long history):** BASE + one driver group; F4 minus one driver group.
* **α sensitivity:** α = 1 and 30 (BASE and F4, long).
* **Baseline-plus-residual:** Ridge on y − `y_seas_mean`, forecast = `y_seas_mean` + prediction (for BASE/F4 long, restricted BASE/F4/F5, F4 with 60-row window). `y_seas_mean` of every training row uses only targets published at that row's own origin.
* **Buyer on target-history:** `RESTR_BASE+BUY` (BASE + 2 buyer features, restricted rows).
* **Assumed-lag-6:** B and C with target lag 18.
* **Extended evaluation:** A, B, C, windows and residual variants over origins whose target month is 2018-04…2026-10 (≥36 admissible F4-complete rows; test row must have complete features; 101 origins).
All were specified before running, but they were *read* after the primary results; none was used to choose the primary models, and no variant was dropped or hidden.

## 6. Metrics and inference
MAE, RMSE, MAPE and sMAPE (actuals 15.3–26.0 Mn kg, none near zero), bias (pred − actual), R² (vs the 22-month test mean; interpret with care), fold-level and month-by-month results. Paired comparisons use per-month loss differentials with: months won, Bartlett effective n from lag-1 autocorrelation, Diebold–Mariano-type statistics with Bartlett HAC variance (lags 2 and 5; small-sample factor √((n−1)/n), t(n−1) reference), moving-block-bootstrap 95 % CIs (blocks 3 and 6; 4,000 resamples; seed 20261227) and Wilcoxon (unadjusted, shown only for reference). Absolute-error loss is primary; squared-error loss is reported alongside. No single p-value is used as the criterion.

## 7. Controls
Chronological expanding window, no random splits, no CV, no feature selection, no hyperparameter search (verified by a scan of scripts). `03_leakage_tests.py`: every target and feature after the cutoff (except the test row's own features) was replaced by 1e9 at all 22 origins → predictions identical (max difference 0.0) for all 34 non-naive models; negative control (rows from the 3 months before the cutoff wrongly admitted and corrupted) changed predictions at 22/22 origins for all 18 full-history models; 1,354 saved predictions all have `train_last_month` within the cutoff.

## 8. Reproducibility
Run `scripts/01_dataset_comparison.py` → `02_run_long_history.py` → `03_leakage_tests.py` → `04_charts.py` with `ml-service/.venv` (Python 3.13, scikit-learn 1.6.0, pandas 2.2.3, numpy 2.2.1, scipy 1.18.1). Set `OPENBLAS_NUM_THREADS=1` on memory-constrained machines (the first attempt failed with an OpenBLAS allocation error; results are unaffected). Input hashes and the full configuration (features per model) are in `metrics.json` (`config`). Outputs: `predictions.csv` (1,499 rows: 36 models × 22 test months + 707 extended-evaluation rows), `fold_results.csv`, `metrics.json`, `training_sample_by_origin.csv`, `dataset_comparison_results.json`, `leakage_test_results.json`, `charts/`.
