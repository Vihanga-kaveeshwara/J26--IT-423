# Structural-change experiment (exploratory)

Does the 2021–22 level step-down explain model performance? Everything here is **exploratory**; no observation was removed, no window was chosen on the test window, and nothing is claimed to "work" without out-of-sample evidence. Source: `metrics.json`, `fold_results.csv`, `charts/03, 04`. 22 test months unless stated.

## 1. Background evidence (from the diagnosis)
Annual mean exports: 2014–19 ≈ 22.7–26.5; 2021 23.0; 2022 20.1; 2023–26 ≈ 19.2–19.8 (stable). Level non-stationarity is strongly supported; driver–export relationships are not shown to be stable or to have changed.

## 2. Full history vs recent windows vs baseline-plus-residual
| Approach (alpha 10) | Target-history (BASE) MAE | Four-driver (F4) MAE | F4 bias |
|---|---:|---:|---:|
| Full long history (118–139 rows) | 0.985 | 1.971 | +1.73 |
| Last 60 rows | 1.157 | 2.463 | +1.80 |
| Last 36 rows | 0.926 | 2.168 | +1.41 |
| Last 24 rows | 1.060 | 1.638 | −1.28 |
| Most recent n rows, n = restricted count (20–39) | 1.035 | 1.701 | −1.40 |
| Restricted rows (2021-05 onward; 20–39) | 1.074 | 2.316 | +1.79 |
| Baseline-plus-residual, long history | 1.010 | **1.651** | +1.31 |
| Baseline-plus-residual, restricted rows | 1.467 | 1.737 | +0.52 |
| Baseline-plus-residual, F4 on last 60 rows | – | 2.199 | +1.17 |
Seasonal naive 1.294; target-history long 0.985 is the benchmark every variant must beat.

## 3. What the results say
1. **Windows:** no monotone effect. F4 improves with 24 rows (1.64) and with matched recent rows (1.70) but worsens with 36 (2.17) and 60 (2.46) relative to the full history (1.97); BASE is flat within ±0.1–0.2 (w36 0.926 is the best number in the table but is not distinguishable from 0.985 and was not selected for anything). Short windows swing bias from +1.8 to −1.3 (they over-correct towards the 2025 low level when the window is tiny). **Window handling is not supported** as a fix.
2. **Baseline-plus-residual:** for F4 on long history, MAE falls from 1.971 to 1.651 (**−16.2 %**; residual better in 19/22 months; HAC p < 0.001 for both lags; block CI of the loss difference [0.19, 0.44]). For BASE it makes no difference (0.985 → 1.010, p 0.48/0.45). On restricted rows F4 improves 25 % (2.316 → 1.737; HAC p 0.09/0.18; CI [0.01, 1.17]), F5 residual 1.647 (vs F4 residual: −5 %, p 0.55/0.46).
   * Consistent with the **level-offset mechanism**: the form removes the training-mean level carried by the Ridge intercept (long-history offset ≈ +3.05 Mn kg) and thereby helps the model that could not cancel it.
   * But the best residual F4 (1.651) is still **68 % worse than target-history 0.985** and 28 % worse than seasonal naive; so the level step explains part of F4's failure but **not why drivers fail to add value**.
   * Over the 101-origin extended evaluation the residual form is nearly neutral: F4 2.463 vs 2.563 (−3.9 %), BASE 1.832 vs 1.827 — so the 16 % gain in 2025–26 is window-specific and should not be generalised.
3. **Decomposition (level offset vs feature contribution, mean over 22 months):** B +3.04/−3.06; C +3.06/−1.33; D +1.35/+0.44; E +1.35/−0.13; restricted BASE +1.35/−1.37. Level shift creates the offset in every model; the target-history model neutralises it, the driver models do not — the driver features add +1.7 (long) to +1.8 (restricted) Mn kg relative to BASE.
4. **Which drivers contribute?** (long-history ablation, exploratory, multiplicity not corrected) BASE + one driver stays within 0.98–1.14 (ONI 0.976, price 1.025, rain 1.055, FX 1.136); removing price from F4 lowers MAE 1.97 → 1.17, FX → 1.31, ONI → 1.54, rain → 1.83. The harm appears when several driver groups are combined (especially price together with the others) rather than from one group alone; no group is shown to add skill on its own. Not a basis for feature selection on this window.

## 4. Does structural change affect the conclusions?
* **Conclusion 1 (more history helps F4 a little):** holds, but the larger level offset of the long window is a side effect; matched recent rows do as well or better.
* **Conclusion 2 (F4 loses to target-history with long history):** unaffected by window or residual form in 2025–26 and in the 101-origin evaluation.
* **Conclusion 3 (Buyer Demand effect):** the benefit disappears or reverses in the target-history and residual variants; its apparent size depends on the level-offset handling.
* **Overall:** structural change **explains part of F4's over-forecast** (explanation C), but not the driver models' inferiority to target-history (explanation A remains the largest unexplained component). A level-adjusted driver model is worth testing only against the target-history baseline over many origins.

## 5. Claims not made
No claim that residual modelling, windowing or dropping 2021 improves forecasts. The 16 % residual-form gain is an in-window observation; it has not been validated on held-out periods and fails to materialise in the 101-origin evaluation.
