# Model diagnosis — why target-history Ridge beats the driver models

Read-only. No model fitted; only design-matrix properties, correlations and the **saved** out-of-sample predictions were analysed.
Scripts: `scripts/d02_features_drivers.py`. Tables: `csv/effective_model_size_per_origin.csv`, `csv/feature_target_association.csv`, `csv/driver_vs_target_history_oos_residual.csv`, `csv/cross_correlation_driver_lags.csv`, `csv/feature_correlation_matrix_54rows.csv`. Charts: `charts/04, 05`.

Reference results (22 test months, MAE Mn kg): target-history Ridge 1.07 · seasonal naive 1.29 · 5-driver Ridge 1.94 · 4-driver Ridge 2.32 (XGBoost 1.77 / 1.60).

## 1. Is the feature set too large for the sample? — **Yes (strong, design-based evidence)**
| Feature set | nominal p | rank of design | n_train | n/p | effective df at α=10 |
|---|---:|---:|---:|---:|---:|
| Target-history (BASE) | 8 | **6** | 20–39 | 2.5–4.9 | 3.5–4.4 |
| 4-driver (F4) | 16 | **14** | 20–39 | 1.25–2.4 | 6.9–9.4 |
| 5-driver (F5) | 18 | **16** | 20–39 | 1.1–2.2 | 7.3–10.1 |
* `y_roll3_mean` is *exactly* (y_m15+y_m16+y_m17)/3 (max deviation 3·10⁻⁹) and `y_seas_n_terms` is the constant 3 on all 54 rows — two dead columns in every set. Ridge copes with the exact dependence but they add nothing.
* A driver model has 7–10 effective parameters fitted on 20–39 rows (≈25–35 % of n); the target-history model ≈4.
* Those 20–39 rows are a **restriction caused by Buyer Demand availability**: the same four-driver features exist for 118–139 admissible training rows in the 154-row candidate (`training_rows_used_vs_available_four_driver` in `csv/d03_results.json`). The comparison is internally fair but the four-driver and target-history models were tested at their *weakest* sample size.

## 2. Multicollinearity — **a small-sample artefact, not intrinsic**
* VIF on the 54 rows ≤ 5.3 (price level 5.3, Buyer level 5.0). Largest |r| pairs: rain_latest/rain_3m_mean 0.61, FX-12m/ONI −0.60.
* In the **n=39** window VIFs reach 10.7 (price), 7.9 (rain-3m), 7.6 (Buyer), 7.1 (ONI); in the **n=20** window they reach 458 (cal_cos), 182 (ONI), 99 (Buyer level), 85 (FX-3m), 77 (FX-12m).
* On the 154-row four-driver history VIF ≤ 2.2 for every feature. So collinearity is created by the short window (few independent observations of slowly-moving drivers), and it inflates coefficient variance exactly when the model is fitted on the least data.
* Drivers are not strongly collinear with the target-history features (max |r| 0.39: rain-3m vs cal_cos; 0.36 price level vs seasonal mean); the issue is variance, not redundancy.

## 3. Do the lagged target features already contain most of the information? — **Yes**
* Target (level) ACF: lag 12 = 0.58, lag 15 = 0.35, lag 24 = 0.58 (seasonal/level persistence). The anomaly (target − seasonal-naive) has ACF 0.25 at lag 1 and **−0.04 at lag 15**: beyond the seasonal mean, the value 15 months back adds almost nothing.
* corr(y, seasonal-mean feature) = 0.67; corr(y, y_m15) = 0.42; BASE Ridge (MAE 1.07) beats seasonal naive (1.29) mostly via the level/seasonal information and zero bias.
* **Do drivers explain what the target-history model missed?** Correlating the 22 out-of-sample errors of the target-history Ridge with each driver feature at the origin gives |r| ≤ 0.32 and p ≥ 0.16 for all 10 driver features (Buyer: +0.11, +0.06). The same is true against the seasonal-naive errors. There is no detectable residual signal for a driver model to exploit in this window.

## 4. Are the driver lags appropriate? — **Probably the h=12 constraint, not the lag choice, is the problem**
Cross-correlation of the target anomaly with each raw driver series at lags 0–24 months (154 months; `charts/05`):
| Driver | best lag (r, p using effective n) | r at the lag used by the dataset (13/14) |
|---|---|---:|
| Auction price (level) | 1 (−0.27, p=.008) | +0.15 |
| Auction price 3m change | 2 (−0.22, p=.02) | −0.06 |
| USD/LKR 12m change | 8 (−0.24, p=.02) | −0.12 |
| ONI 3m change | 6 (+0.19, p=.07) | −0.07 |
| ONI level | 10 (−0.12, n.s.) | −0.05 |
| Rainfall 3m mean | 23 (−0.22, p=.03) | +0.05 |
| Buyer B1 direct imports (log) | 5 (+0.36, p=.004; n=87) | n/a (variable 2–9) |
* The few relationships that look non-zero are at **short lags (1–10 months)** — not available to a 12-month-ahead model — and vanish at the 13–14-month lags actually used (|r| ≤ 0.15). The drivers behave as coincident/short-lead indicators, so for h=12 they would have to be forecast themselves or be replaced by slow-moving components.
* Caution: 10 % of the 250 lag cells have p<0.05 (5 % expected by chance, and the search over lags is not corrected). These are hypotheses, not findings.

## 5. Are standardisation and Ridge regularisation appropriate? — **Questionable at this sample size**
* sklearn's `alpha` penalises the *sum* of squares, so α=10 on n=20 is weak (≈0.5 per observation): effective df 7–10 of 14–16 columns.
* The scaler is estimated from 20–39 rows. Narrow windows give small SDs and large z-values for new regimes (ONI z ≈ +3.2 in 2025; see `OVER_FORECASTING_ANALYSIS.md`). Equal penalties on standardised features treat every driver as equally plausible a priori.
* α was fixed a priori (not tuned) — correct from a leakage standpoint. In the earlier robustness run the F4→F5 MAE change was −16 % at α=10, −2 % at α=1 and −12 % at α=30: the buyer-demand effect is sensitive to α. No fixed α addresses the level problem.

## 6. Why adding external drivers makes performance worse — ranked
1. **Signal is absent at the h=12 lags** (§3–4): no association with the target anomaly or the target-history residual (strong evidence).
2. **Over-parameterisation for 20–39 rows** (§1–2): ≈7–10 effective parameters estimated on a window where several drivers barely vary, VIF up to hundreds in the smallest window (strong, design-based; the *causal* link to the accuracy loss is inferred, not directly tested — that would need a refit with matched samples).
3. **Training-regime mismatch / extrapolation** (2021–22 high-export, La-Niña, FX-crash window vs a stable 2025–26 regime): driver contribution +2.8 Mn kg in 2025 (moderate evidence; correlational).
4. **Level/trend not represented**: only the target lags carry level, and the target-history model uses them to cancel the +1.35 training-mean offset (strong evidence for the mechanism; see over-forecasting report).
5. **Possible changes in driver relationships** (e.g. ONI): inconclusive (see structural report).
**Not established:** that the drivers are intrinsically useless. Nothing here supports that conclusion; the evidence is specific to this window, horizon, sample size and feature construction.

## 7. What would settle it (no run done here)
See `IMPROVEMENT_PROPOSALS.md`, especially P1 (same test months, long-history training for target-history/four-driver) and P5 (driver forecasting/slow components).
