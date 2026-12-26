# Limitations and conclusions

## 1. Answers to the research question (A weak signal · B sample restriction · C level change · D combination)
**Best-supported answer: D (combination), dominated by A.**
| Factor | Evidence | Strength |
|---|---|---|
| **A — weak driver signal (as constructed, h=12, Ridge)** | With 118–137 training rows four-driver Ridge is still 2.0× worse than target-history (MAE 1.971 vs 0.985; worse in 18/22 months; HAC p ≤ 0.001; CI of the loss difference excludes 0). Over 101 origins (2018-04…2026-10) it is worse in 8 of 9 years (2.56 vs 1.83; p ≤ 0.003). Adding Buyer Demand to the target-history model worsens it (1.07 → 1.44). | strong for this feature construction and horizon |
| **B — restricted sample** | Long history lowers four-driver MAE by ≈15 % (2.32 → 1.97) and closes ≈21 % of the gap to target-history; not significant on 22 months (p 0.2–0.3); target-history gains only ≈8 %. | partial contributor, not main |
| **C — level change** | Training-mean offsets of +1.3 (restricted) to +3.05 (long) Mn kg are fully cancelled by target-history lags but not by driver features; baseline-plus-residual cuts long F4 error by 16 % in 2025–26 (−4 % over 101 origins) yet remains 68 % worse than target-history. | explains part of F4's bias |

## 2. Required comparisons
1. **Long-history four-driver vs restricted four-driver:** 1.971 vs 2.316 MAE; 2.258 vs 2.742 RMSE (−15 %/−18 %); suggestive, not established.
2. **Restricted four-driver vs five-driver (identical rows):** 2.316 vs 1.940 MAE (−16 %); n_eff ≈ 5; HAC p 0.09–0.15 (abs), 0.03–0.05 (sq); inconsistent across folds and variants.
3. **Target-history vs four-driver, long history:** 0.985 vs 1.971; target-history clearly better.
4. **Seasonal naive vs the rest:** naive 1.294 beats C, D, E (by +52 %, +79 %, +50 % MAE; E vs naive not established), loses to long target-history (−24 %, p 0.05–0.08 in 2025–26; −8 %, n.s., over 101 origins).

## 3. Limitations
* **Sample/inference:** 22 autocorrelated test months (n_eff 5–22 depending on the pair); HAC lag choices (2, 5) under-correct for h=12 dependence; four folds are descriptive only; 36 models were evaluated (primary: 6) — exploratory rankings carry no multiplicity correction.
* **Representativeness:** 2025–26 is a calm window (seasonal-naive MAE ≈1.3 vs ≈2.3 historical median); the extended evaluation helps but covers only long-history models and reuses the same feature construction.
* **Design scope:** Ridge α=10 (fixed) as primary; XGBoost, other algorithms, shorter horizons and slow driver components not tested here; driver features use lags ≥13 months, which the diagnosis suggests are beyond the horizon where the drivers carry signal.
* **Data:** 3 derived target months (2025-03…05) and 5 rows with derived inputs (2026-06…10); the suspect 2023-07 price (two rows excluded, not imputed); the 3-month target publication lag rests on thin evidence (sensitivity at lag 6: B 0.951, C 1.989 — same conclusions); ONI/CHIRPS/Comtrade revisions not captured.
* **Buyer Demand:** B1 = Türkiye + Azerbaijan only (≈9 % of exports); Iraq and Iran absent; all values latest-revised; 54 rows; B2 and fixed-lag-6 buyer data unused. Results say nothing about the importance of buyer demand itself.
* **Long history:** includes the 2014–19 regime, the 2020 collapse and early rows with fewer seasonal terms (`y_seas_n_terms` 1–2); no regime treatment in the primary models.
* **Compute note:** the first run attempt failed from an OpenBLAS memory-allocation error; rerun single-threaded; results unaffected (previous experiment's predictions reproduced to 4·10⁻¹⁵).

## 4. Integrity checks passed
Prediction reproduction vs previous experiment; identical shared columns/target on common rows; availability-lag audit (15/13/14/13/13); corruption test (max prediction difference 0.0, 34 models × 22 origins); negative control (22/22 origins changed for 18 full-history models); 1,354 saved predictions within cutoff; script scan for random splits/CV/selection/tuning/imputation (none).

## 5. Conclusions (answers to the six questions)
1. **More history improves four-driver forecasting — modestly and not demonstrably:** ≈15 % lower MAE (≈18 % RMSE) with 3.5–5.9× more rows; the difference is within the noise of 22 months.
2. **The four-driver model does not beat target-history with long training history:** it is about twice as bad (1.97 vs 0.99), and also worse than seasonal naive.
3. **Buyer Demand's value with identical rows:** a 16 % MAE gain on the primary pair, but not statistically reliable, not consistent across folds, reversed in the target-history variant, and E remains far worse than target-history. No measurable value demonstrated; importance not refuted.
4. **Sample size was not the main reason** — it explains roughly a fifth of the gap to the baseline; weak signal in the driver features (as constructed at h=12) and level/regime effects explain the rest, with the former dominant.
5. **Structural change affects F4's bias** (level offset ≈ 3 Mn kg in long history) and baseline-plus-residual helps in 2025–26, but it does not close the gap to target-history and is nearly neutral over 101 origins; windows give no consistent benefit. Conclusions 1–3 survive.
6. **Next direction:** (a) evaluate drivers as *increments over the target-history baseline* — pre-registered minimal feature sets (e.g. year-on-year price change, which showed r=+0.32 at the h=12 lag in the diagnosis; slow ONI/rain components), strongly shrunk, with the target-history model as reference — over the long-history extended evaluation (many origins, all years), at h=12 and shorter horizons; (b) in parallel, improve Buyer Demand coverage and obtain dated Comtrade snapshots (Iraq/Iran, vintages) so a buyer index can later be tested with enough rows. Do not tune or select on the 2025–26 window.

## 6. Status
Research experiment only. v1.3.0, the production pointer and all existing datasets/experiments/diagnosis files were not modified; nothing committed or pushed.
