# Four-driver vs five-driver (Buyer Demand) comparison

Convention: "change" = (five-driver error - four-driver error) / four-driver error, so **negative = Buyer Demand helped**. Identical rows, folds and hyperparameters; only the two buyer columns differ. Source: `metrics.json`.

## Primary (pre-specified) comparison: RIDGE_F4 -> RIDGE_F5, 22 test months
| | RIDGE_F4 | RIDGE_F5 | change |
|---|---:|---:|---:|
| MAE | 2.316 | 1.940 | **-16.2 %** |
| RMSE | 2.742 | 2.280 | -16.8 % |
| MAPE | 12.11 % | 10.24 % | -15.4 % |
| bias | +1.79 | +1.22 | |
- Months where F5 had the smaller absolute error: **14 of 22** (F4 better in 8). Mean paired difference 0.376 Mn kg; 95 % block-bootstrap CI **[-0.02, +0.84]** (includes zero); Wilcoxon p = 0.023 (unadjusted, assumes exchangeable months; errors are autocorrelated, and many comparisons were examined, so this is weak evidence).
- **Not consistent across folds:** MAE change F1 -18.2 %, F2 -38.6 %, **F3 +11.2 %, F4 +31.7 %**. Buyer Demand helped in 2025 (when both models over-forecast badly) and hurt in 2026.
- Both remain worse than NAIVE_SEASONAL (F5 +50 %, F4 +79 % MAE) and RIDGE_BASE. The improvement is relative to a poor reference.

## Robustness (exploratory; same convention)
| Variant | MAE change | months F5 better/worse | Notes |
|---|---:|---|---|
| Ridge alpha 1 | -2.0 % | 11 / 11 | no effect |
| Ridge alpha 30 | -12.2 % | 14 / 8 | Wilcoxon p 0.085 |
| Ridge, + total-market buyer features (F5_FULL) | -13.8 % | 12 / 10 | p 0.20 |
| **XGBoost (v1.3.0 settings)** | **+10.7 % (worse)** | 9 / 13 | p 0.19; worse in 3 of 4 folds |
| Ridge, excluding the 8 test months with derived target values/inputs (n=14) | -21.2 % | 10 / 4 | XGB +9.6 % |
| **Sensitivity: fixed-lag-6 dataset, same 22 test months** | Ridge 0.0 %, XGB -5.3 % | 10 / 12; 11 / 11 | assumed lag, not primary |
| Sensitivity: fixed-lag-6 dataset, own 35 test months | Ridge **+14.9 % (worse)**, XGB -1.0 % | 11 / 24; 16 / 19 | different sample/training sets |
The sign of the effect changes with the algorithm, the regularisation strength, and the lag assumption. The only robust pattern is that driver models are worse than the target-history baselines in this sample.

## Answers to the research questions
1. **Reasonable forecasts with the available sample?** Not from the five-driver model: 10.2 % MAPE versus 5.6 % for target-history Ridge and 6.9 % for the seasonal naive. (Experimental finding)
2. **Does Buyer Demand improve forecasting vs the four-driver reference?** In the single pre-specified comparison, MAE falls 16 %; in exploratory checks the effect ranges from about -22 % to +28 % and is zero or negative under XGBoost and the assumed lag-6 data. The evidence does **not** support a conclusion that Buyer Demand improves forecasting. (Experimental + statistical)
3. **Consistent across folds?** No: helps in 2025 folds, hurts in 2026 folds. (Experimental)
4. **Practically meaningful?** A 0.4 Mn kg MAE gain is irrelevant when a one-line seasonal naive is 0.65 Mn kg better than the five-driver model. (Interpretation)
5. **Is the small sample statistically unreliable?** Yes: 22 correlated test months, 20-39 training rows for 16-18 features, one test period (2025-2026) with a level shift, and several comparisons examined. Neither the nominal Wilcoxon p = 0.023 nor any other number should be read as confirmation. (Statistical)
6. **Iraq/Iran missing:** see LIMITATIONS_AND_RECOMMENDATIONS.md.
7. **Comtrade revisions:** all 54 buyer rows use values revised after first release; true real-time inputs were different by an unknown amount. (Limitation)
8. **Ready for further research or more data?** More data needed; see recommendations.
