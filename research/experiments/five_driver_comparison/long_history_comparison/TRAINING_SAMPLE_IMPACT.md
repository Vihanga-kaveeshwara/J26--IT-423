# Training-sample impact

Question: how much of the earlier driver-model underperformance is caused by training on only 20–39 rows? Numbers from `metrics.json`, `training_sample_by_origin.csv`, `charts/03, 04, 05`. 22 test months unless stated.

## 1. Actual sample sizes
Restricted 20–39 rows vs long history 118–137 (F4) / 118–139 (BASE): **3.5–5.9× more rows** (details in `DATASET_AND_SAMPLE_COMPARISON.md`).

## 2. Effect of more history
| Model family | Restricted rows | Long history | Change (long vs restricted) | Evidence |
|---|---:|---:|---|---|
| Four-driver Ridge | MAE 2.316 · RMSE 2.742 · bias +1.79 | MAE 1.971 · RMSE 2.258 · bias +1.73 | **−14.9 % MAE, −17.7 % RMSE** | long better in 15/22 months; absolute-loss HAC p 0.20/0.28, block CI of the difference [−0.81, +0.17] (includes 0); squared loss p 0.084/0.156, CI [−4.8, +0.26]; n_eff ≈ 10 |
| Target-history Ridge | MAE 1.074 · RMSE 1.442 · bias −0.02 | MAE 0.985 · RMSE 1.321 · bias −0.02 | −8.3 % MAE, −8.4 % RMSE | long better in 12/22 months; HAC p 0.40/0.38 |
**Reading:** more history *probably* helps the four-driver model somewhat (≈15 % lower MAE) but the improvement is **not statistically established** in this window, and it leaves the model ≈2× worse than the target-history model. The target-history model gains little from 4–6× more data (≈8 %, n.s.).

## 3. How much of the driver-vs-target-history gap is due to sample size?
| | Four-driver MAE | Target-history MAE | Gap (Mn kg) | Relative |
|---|---:|---:|---:|---:|
| Restricted rows | 2.316 | 1.074 | 1.242 | +116 % |
| Long history | 1.971 | 0.985 | 0.986 | +100 % |
Long history closes **≈0.26 Mn kg (≈21 %) of the gap**; ≈80 % remains. At 4–6× the data the four-driver model is worse than target-history in 18/22 months (HAC p ≤ 0.001, block CI of the mean loss difference [−1.33, −0.57]).

## 4. Row *count* vs row *composition*
* **Matched-N (most recent n rows, n = 20–39, same count as the restricted sample):** F4 MAE **1.701** (vs 2.316 restricted, vs 1.971 full long); BASE 1.035. Same number of rows as the restricted experiment but 2021 rows excluded in later origins → substantially better. So **which rows** matter at least as much as how many: the restricted sample is anchored in the high-export 2021 months.
* **Recent windows (long history):** F4 w24 1.638, w36 2.168, w60 2.463, full 1.971; BASE w24 1.060, w36 0.926, w60 1.157, full 0.985. Curves are **non-monotonic** (`charts/03`): no consistent relationship between window length and error → differences of this size are within noise for 22 months. No window is recommended; none was selected using the test window.
* **Shrinkage as a substitute for data (exploratory):** F4 MAE 2.282 (α=1), 1.971 (α=10), 1.722 (α=30); BASE 0.974/0.985/1.040. Stronger shrinkage helps the 16-feature model and does not help the 8-feature model, consistent with feature noise rather than lack of rows as the binding issue.

## 5. Level offset: more history is not unambiguously "better data"
Training-mean offset (training mean − actual, average over 22 origins): long history **+3.05**, restricted +1.35. Decomposition of mean bias (offset + feature contribution): B +3.04 −3.06 = −0.02; C +3.06 −1.33 = **+1.73**; D +1.35 +0.44 = +1.79; E +1.35 −0.13 = +1.22. The target-history model fully cancels even the larger long-history offset through its lag features; the four-driver model cancels only 43 % of it. More rows reduced D's error mainly in 2025 (fold MAE 3.47 → 2.40 and 2.93 → 2.36), but in the 2026 folds (H1 and Jul–Oct) the restricted sample was better (1.37 vs 1.58; 1.08 vs 1.33).

## 6. Extended evaluation (101 origins, long history only)
With 36–139 training rows and 2018–2026 targets, C (F4) is worse than B (target-history) in **8 of 9 years** (MAE 2.56 vs 1.83 overall; HAC p ≤ 0.003). The deficit is therefore **not** specific to the 2025–26 window or to the restricted sample. (Chart `04`.)

## 7. Conclusion on sample size
* Sample size is **a contributing factor** (≈15 % lower F4 MAE with long history; ≈21 % of the gap to the baseline), probably also through *which* rows are included.
* It is **not the main reason** for the earlier underperformance: with 3.5–5.9× more rows, four-driver Ridge is still ≈2× worse than target-history, and worse than the seasonal baseline (+52 %, p = 0.013/0.038).
* Caveats: one algorithm and feature construction; α=10 fixed; single test window for the primary comparison; non-significant differences above (items 2, 4) should not be treated as effects.
