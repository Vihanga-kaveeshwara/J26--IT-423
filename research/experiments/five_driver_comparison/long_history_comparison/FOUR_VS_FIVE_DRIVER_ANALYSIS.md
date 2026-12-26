# Four- vs five-driver analysis (Buyer Demand effect on identical rows)

Key comparison: **D (restricted four-driver) vs E (restricted five-driver)** — identical 20–39 training rows per origin, identical test rows, target, scaler, α=10, metrics. Only difference: `buyer_B1_dir_log3`, `buyer_B1_dir_logchg3`. Source: `metrics.json`, `fold_results.csv`.

## 1. Primary result
| | MAE | RMSE | MAPE % | sMAPE % | bias | R² |
|---|---:|---:|---:|---:|---:|---:|
| D four-driver | 2.316 | 2.742 | 12.11 | 11.26 | +1.79 | −1.06 |
| E five-driver | 1.940 | 2.280 | 10.24 | 9.69 | +1.22 | −0.43 |
| change | **−16.2 %** | −16.8 % | −1.9 pp | −1.6 pp | −0.57 | |
E has lower absolute error in 14 of 22 months (D in 8). Mean absolute-error difference 0.376 Mn kg.

## 2. Is the improvement reliable?
* Differential ACF(1)=0.61 ⇒ **n_eff ≈ 5.4** of 22.
* Absolute loss: HAC p = 0.087 (lag 2) / 0.146 (lag 5); block-bootstrap 95 % CI of the mean difference [0.01, 0.80] (block 3) / [−0.02, 0.91] (block 6) — touches/contains zero. (Unadjusted Wilcoxon p = 0.023 ignores autocorrelation.)
* Squared loss (more sensitive to the large 2025 misses): HAC p = 0.028 / 0.054, CI [0.44, 4.17] (block 3).
* Approximate minimum detectable difference at this n_eff ≈ 0.8 Mn kg (earlier diagnosis) — twice the observed 0.38. The data are **suggestive, not conclusive**.
* **Fold consistency:** MAE change D→E: F1 −18 %, F2 −39 %, F3 +11 %, F4 +32 % — benefit only in the 2025 folds, reversed in 2026.

## 3. Robustness of the Buyer Demand effect (exploratory variants, same restricted rows)
| Variant | Without Buyer | With Buyer | Change | Notes |
|---|---:|---:|---:|---|
| Ridge F4 → F5 (primary) | 2.316 | 1.940 | −16.2 % | above |
| α=1 / α=30 (earlier experiment) | – | – | −2 % / −12 % | effect depends on α |
| Baseline-plus-residual F4 → F5 | 1.737 | 1.647 | −5.1 % | HAC p 0.55 / 0.46; 12/22 months |
| **Target-history Ridge → + Buyer (2 features)** | 1.074 | **1.445** | **+34.5 % (worse)** | HAC p 0.115 / 0.031, CI of diff [−0.86, −0.03]; bias −0.02 → −0.32 |
| XGBoost F4 → F5 (earlier experiment) | 1.600 | 1.772 | +10.7 % (worse) | not rerun here |
| Five-driver (restricted) vs four-driver with long history | 1.971 (C) | 1.940 (E) | −1.6 % | HAC p 0.89 / 0.86 |

## 4. Interpretation
1. The only variant where Buyer Demand "helps" is the one starting from the over-forecasting four-driver Ridge. Buyer features lowered that model's forecasts by 0.57 Mn kg on average (bias +1.79 → +1.22). Where the starting model is already unbiased (target-history), the same two features **worsen** MAE by 34 %.
2. Even with Buyer Demand, E (1.940) is **+81 % worse than the restricted target-history model (1.074)** and +50 % worse than the seasonal naive (1.294; HAC p 0.096/0.147 — not established).
3. E is practically indistinguishable from long-history C (−1.6 %). So adding Buyer Demand to the restricted sample brings the four-driver model to roughly the level it reaches by quadrupling the sample — still far from the target-history model.
4. Hence the data **do not show** that Buyer Demand adds measurable forecasting value over an adequate baseline. They also **cannot show it is unimportant**: B1 (Türkiye + Azerbaijan) is ≈9 % of Sri Lanka's exports, Iraq/Iran are unobserved, Comtrade values are revised, the sample is 54 rows, and the test is one window with ≈5 effective observations.
5. Why a 16 % gain appears in one comparison: plausibly the buyer log-level feature is partly acting as a correction for the level/regime drift (its 2025 standardised values are large: mean |z|≈1.9 in 2025) rather than carrying demand information; this is a hypothesis supported only by the pattern above.

## 5. Claims that are **not** made
Buyer Demand is not claimed unimportant; five drivers are not claimed superior; no model is proposed for production.
