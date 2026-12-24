# M1 v1.4.0 – Experimental driver-arm evaluation (research only; NOT promoted, no artifact registered)

## 1. Pre-training verification
- Candidate dataset `m1_v1_4_0_drivers_v1/MANIFEST.json`: all 9 listed output files re-hashed – 0 mismatches. Project dataset sha256 `216a4d25…fac62c` unchanged. v1.3.0 backtest `manifest.json` hash verified before use.
- Feature spec: `m1_v1_4_0_feature_specification_v2_FX_ONI.md` (FX lag 1, ONI lag 2: `fx_logchg_3m`, `fx_logchg_12m`, `oni_latest`, `oni_chg_3m`).

## 2. Protocol (identical for every arm; code: `run_experiment.py`)
- Same protocol as the v1.3.0 backtest (`run_backtest_v2/protocol-1`): direct h=12, origin = target−12, per-origin XGBoost refit on rows with label date ≤ origin (same hyper-parameters, median imputer + missing indicators, random_state 42), ETS(state-space) and 3-yr seasonal mean unchanged; ensemble = equal mean. **Only the XGBoost input columns differ between arms.**
- **Scoring set (fixed once, shared by all arms and by frozen v1.3.0):** targets 2016-02 … 2024-12 whose origin ≥ 2015-02, actual and origin observation present, ≥24 labelled training rows → **103 origins** (pre-validation 57, validation 23, test 23). Missing target months (2017-01, 2022-11 and months with absent origin/actual) are skipped – nothing interpolated.
- **Frozen v1.3.0:** taken from its stored, hash-verified backtest (not re-run). Arm A (re-fit control) reproduces it exactly (max abs diff 3.6e-15 for ensemble and XGBoost, actual diff 0) – this validates the harness.
- **Pre-2014 FX handling (primary arms B, D):** project-real FX exists only 2014-01→2024-12, so FX features are NaN for origins < 2015-02. These rows stay in training (the median imputer fills the value; the missing-indicator column marks them). No synthetic FX, no G.5 splice in the primary arms. Consequence: the number of training rows that actually carry FX information grows with time (0 at the first 11 scoring origins; median 41; max 93). ONI is complete for all rows (NOAA, 2000+).
- Sensitivity arms (clearly labelled): `B_g5`/`D_g5` use Fed G.5 FX for the whole history (all rows carry FX; 156–260 informative training rows). Controls: `D_placebo` (FX and ONI series circularly shifted 61 months: plausible values, wrong dates; same availability pattern) and, in `outputs_supplementary_placebo_controls/`, `B_placebo` and `B_missingonly` (FX feature = constant 0 where FX exists, NaN before 2015 – carries **no FX information**, only the data-availability pattern).
- Statistics: paired differences on the same origins; moving-block bootstrap (block 12 months, 10,000 resamples, seed 20261224) 95% intervals; Diebold–Mariano with HAC (lag 11) and Harvey–Leybourne–Newbold correction; effective sample size = n / (1+2Σ weighted autocorrelations of the loss differential). Interval coverage uses the existing causal expanding-window method, restricted to this scoring set (only 81 origins for 2018+, 23 test).

## 3. Results (ensemble unless noted; mn kg; lower is better)
| Arm | MAE | RMSE | MAPE % | Bias | MAE pre-val / val / test | XGB-only MAE | 80% cov (2018+ / test) |
|---|---|---|---|---|---|---|---|
| FROZEN v1.3.0 | 1.854 | 2.389 | 9.11 | +1.24 | 1.631 / 1.985 / 2.277 | 2.086 | 56.8 / 60.9 |
| A control | 1.854 | 2.389 | 9.11 | +1.24 | identical | 2.086 | identical |
| B +FX | 1.770 | 2.306 | 8.66 | +1.06 | 1.580 / 1.948 / 2.062 | 1.789 | 58.0 / 65.2 |
| C +ONI | 1.886 | 2.425 | 9.28 | +1.31 | 1.673 / 1.992 / 2.307 | 2.212 | 56.8 / 60.9 |
| D +FX+ONI | 1.787 | 2.330 | 8.72 | +1.07 | 1.624 / 1.945 / 2.032 | 1.877 | 55.6 / 65.2 |
| B_g5 (sens.) | 1.870 | 2.407 | 9.20 | +1.27 | 1.642 / 1.950 / 2.357 | 2.150 | 55.6 / 56.5 |
| D_g5 (sens.) | 1.886 | 2.424 | 9.28 | +1.30 | 1.663 / 1.960 / 2.364 | 2.191 | 56.8 / 60.9 |
| D_placebo | 1.819 | 2.331 | 8.92 | +1.14 | 1.618 / 1.907 / 2.230 | 1.933 | 58.0 / 69.6 |
(WAPE: A 8.52%, B 8.14%, D 8.21%.) Full numbers: `outputs/metrics_table.csv`, `outputs/analysis_summary.json`.

### Paired differences vs control A / frozen v1.3.0 (negative = better); ESS ≈ 47–60 of 103 origins
| Arm | ΔMAE ens [95% block-boot CI] | ΔRMSE ens [CI] | ΔMAE XGB [CI] | DM p (HLN) | wins/losses |
|---|---|---|---|---|---|
| B | −0.084 [−0.175, −0.028] | −0.083 [−0.149, −0.035] | −0.297 [−0.548, −0.164] | 0.05 | 69/34 |
| C | +0.032 [−0.002, +0.062] | +0.036 [−0.003, +0.066] | +0.126 [+0.021, +0.208] | 0.09 | 36/67 |
| D | −0.067 [−0.180, −0.005] | −0.058 [−0.137, −0.004] | −0.209 [−0.506, −0.076] | 0.20 | 61/42 |
| B_g5 | +0.016 [−0.035, +0.025] | +0.019 | +0.063 [−0.089, +0.086] | 0.54 | 48/55 |
| D_g5 | +0.032 [−0.017, +0.040] | +0.035 | +0.105 [−0.040, +0.127] | 0.18 | 44/59 |

### Controls – is the FX gain really FX?
| Comparison | ΔMAE ens [CI] | ΔMAE XGB [CI] |
|---|---|---|
| A → B (real FX) | −0.084 [−0.175, −0.028] | −0.297 [−0.548, −0.164] |
| A → B_missingonly (no FX information, availability pattern only) | **−0.065 [−0.116, −0.022]** | **−0.257 [−0.385, −0.162]** |
| A → B_placebo (shifted FX) | −0.050 [−0.101, −0.013] | −0.206 [−0.368, −0.103] |
| B_missingonly → B (value of FX content itself) | −0.019 [−0.090, +0.019] | −0.040 [−0.248, +0.060] |
| B_placebo → B | −0.033 [−0.123, +0.021] | −0.092 [−0.364, +0.072] |
| D_placebo → D | −0.032 [−0.146, +0.014] | – |

### Late-origin subsets (origins where ≥36 / ≥60 training rows carry FX) vs A
n=57 (targets ≥2020-02): B −0.120 [−0.256,−0.034], C +0.016 [−0.024,+0.066], D −0.134 [−0.295,−0.039]. n=33 (≥2022-02): B −0.175, C +0.039, D −0.198. (Subsets are selected by data availability, not outcomes, but are small and overlapping – exploratory.)

### Missing-data coverage / effective samples
103 scoring origins; driver features present at origin for 100% (FX real from 2015-02; ONI all). Training rows per refit 169–273; rows with a non-missing 12-m FX change: 0–93 (11 origins have zero). ESS of the paired MAE differential ≈ 47–67 (block length 12 months, h=12 overlap).

### Separate Tea Board 2025 evaluation (different target series, 9 months, not pooled)
MAE/RMSE/bias: A 1.327/1.627/+0.29; B 1.289/1.619/+0.45; C 1.293/1.604/+0.35; D 1.264/1.653/+0.58. n=9; no inference possible.

## 4. Gate (vs frozen v1.3.0, restricted scoring set)
Non-inferiority holds for A–D (overall/test MAE and RMSE deltas within tolerance; 80% coverage not lower by >5 pp). The *measurable-improvement* test (95% CI of ΔMAE entirely < 0) is formally met for B and D, **but I do not accept it as evidence of driver value**, because:
1. an uninformative availability indicator (`B_missingonly`) achieves −0.065 of B's −0.084 and B vs that control is not distinguishable from zero (CI includes 0);
2. shifted-date placebo drivers also "improve" (−0.05, −0.035);
3. when FX is available for the whole history (G.5; no availability pattern) the gain disappears (+0.016);
4. ONI hurts the XGBoost component (CI above 0) and adds nothing to D.
The apparent improvement is therefore best explained by the missing-value indicator acting as a **time/regime proxy** (pre-2015 vs later rows), (hypothesis, not separately tested: v1.3.0's ensemble is biased upward, +1.24 mn kg, and a regime marker lets the trees down-weight older, higher-volume rows). The controls support a data-availability artefact rather than an FX effect.

## 5. Conclusion
**Improvement from external drivers is NOT demonstrated.** Keep v1.3.0 as production. Also note the target-noise floor (≈1.5 mn kg monthly project-vs-Tea Board gap) exceeds every effect observed (≤0.3 mn kg).
Limitations: 103 origins, ESS ≈ 50; single backtest design; project target with unresolved monthly allocation; coverage figures rest on 81/23 origins; placebo shifts are one draw each (61 months).

## 6. Suggested next steps (need approval)
1. Resolve target allocation (ask dataset author; see `reports/m1_v1_4_driver_validation/target_allocation_workstream_update.md`) before more modelling.
2. If drivers are pursued, use a design without the availability artefact (e.g. G.5 FX for the full history labelled as such, or drop pre-2015 training rows – with fewer than ~100 origins left) and multiple placebo draws.
3. Optional: add the Tea Board 2025–26 months as holdout when more months arrive.

## 7. Files (new; nothing existing modified)
`run_experiment.py`, `run_supplement.py`, `analyze.py`; `outputs/` (predictions for all arms, frozen v1.3.0 predictions on the same origins, reproduction_check.json, analysis_summary.json, metrics_table.csv, Tea Board 2025 predictions); `outputs_supplementary_placebo_controls/` (predictions + supplementary_analysis.json; its in-script reproduction check crashed after the predictions were saved, so the A-vs-frozen check was done separately: max diff 3.6e-15); `OUTPUT_MANIFEST.json` (sha256).
