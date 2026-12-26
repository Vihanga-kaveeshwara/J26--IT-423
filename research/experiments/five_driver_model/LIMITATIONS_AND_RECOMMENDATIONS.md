# Limitations and Recommendations

## Limitations
1. **Tiny sample:** 54 five-driver-complete rows (60/63 at h=6/3); training windows in the test are 20–39 rows. Long-history target-only models use 118–139 rows — a structural advantage not available to five-driver models.
2. **Short, autocorrelated test:** 22 months, n_eff ≈ 13 at best; folds of 4–6 months; p-values indicative only. One regime (2025–26).
3. **Does not beat simple baselines at h=12:** best five-driver model (B, MAE 1.281) ≈ seasonal naive (1.294) and worse than target-history (0.985 long; 1.074 same rows).
4. **Buyer Demand coverage:** B1 = Türkiye + Azerbaijan only (~9% of Sri Lanka's exports); Iraq/Iran absent; values are revised Comtrade releases, not vintages.
5. Publication lag of 3 months for Tea Board data is assumed.
6. h=6 and h=3 are exploratory; the h=6 α=10 result (MAE 1.010) is not a nested-validated finding, and multiple configurations were examined.
7. Elastic Net's selected α=1.0 sits at the grid upper edge; XGBoost not tuned; Random Forest not run; SHAP not used.
8. Association only: LODO and coefficients do not establish causality (ONI, FX, rain, price, buyer effects).
9. Negative bias (−0.83) of the residual model suggests the residual stage under-forecasts in 2025–26.

## Recommendations
- Keep **v1.3.0 in production**. Do not promote this model; it fails to beat a target-history-only baseline.
- If a driver model is desired operationally, use the target-history Ridge baseline and consider the Buyer + ONI residual correction only as a monitored shadow model.
- Collect more months (buyer demand history before 2021, point-in-time Comtrade vintages, Iraq/Iran/other markets) before re-testing; re-run this pipeline unchanged as new months arrive and re-assess when ≥ 36 test months exist.
- Pre-register h=6 as a hypothesis and test it on fresh months only.
- Report the five-driver gain over four-driver (−15%) as weak, single-sample evidence.
