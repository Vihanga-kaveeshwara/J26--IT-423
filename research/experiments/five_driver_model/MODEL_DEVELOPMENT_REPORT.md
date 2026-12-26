# M1 Five-Driver Model — Development Report

**Status: EXPERIMENTAL. Not promoted. Production default remains v1.3.0 (unchanged).**
Date: 2026-12-27. All work lives under `research/experiments/five_driver_model/`.

## 1. What was built
Five-driver forecasting models for Sri Lanka monthly tea exports (Mn kg), using all five drivers: **USD/LKR, ONI, Rainfall, Tea auction price (USD), Buyer Demand (B1 = Türkiye + Azerbaijan Comtrade imports)**. Buyer Demand is present in every five-driver model; it was never dropped or zero-filled.

Candidates (pre-declared, all five drivers): A direct Ridge / Elastic Net / XGBoost; B baseline-plus-residual Ridge / Elastic Net / XGBoost. Random Forest was deliberately not run (not justified at n ≤ 63). SHAP not used (not installed; linear models are directly interpretable).

## 2. Data actually usable
- Primary dataset: `m1_five_driver_dataset_B1.csv` (154 rows, 2014-01..2026-10) — **only 54 rows are five-driver complete** (target months 2021-05..2026-10, with gaps; origin = target − 12). The claim "154 five-driver months" is false and is not made.
- h=6: 60 complete rows; h=3: 63 (derived datasets in `data/`; primary untouched).
- Verification (script 01) passed: five drivers present, no NaN/inf/zero buyer values in complete rows, target equals Tea Board series, 0 timing violations, buyer values are real Comtrade (all 54 rows flagged as later-revised values).

## 3. Selected model (saved)
`B_F5_RESID_RIDGE`, h=12: Ridge(α=10) target-history baseline (long history, 154 rows) → Ridge residual model (α=100) on the five drivers (10 features) trained on rolling out-of-sample baseline residuals → Final = baseline + predicted residual.
Selection: lowest nested chronological inner-validation MAE at the final window among 4 pre-declared five-driver candidates (B-Ridge 1.712, B-ENet 1.986, A-Ridge 2.341, A-ENet 2.736). The 22-month outer test was **not** used for selection.

## 4. Headline result (h=12, 22 out-of-sample months 2025-01..2026-10)
| Model | MAE | RMSE |
|---|---|---|
| D target-history (long history) | **0.985** | 1.321 |
| D target-history (same restricted rows) | 1.074 | 1.442 |
| **B five-driver baseline+residual (saved)** | **1.281** | **1.656** |
| E seasonal naive | 1.294 | 1.747 |
| A five-driver direct Ridge | 1.896 | 2.323 |
| C four-driver direct (same rows) | 2.256 | 2.615 |

**Honest conclusion:** the best five-driver model is roughly equal to seasonal naive and is *worse* than a target-history-only model. The five-driver models are better than the four-driver model on identical rows, but this does not make them better than the simple baselines.

See MODEL_COMPARISON.md, TRAINING_RESULTS.md, DRIVER_CONTRIBUTION_ANALYSIS.md, LEAKAGE_VALIDATION_REPORT.md, LIMITATIONS_AND_RECOMMENDATIONS.md.
