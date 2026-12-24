# M1 v1.4.0 diagnostic experiment v2 – results (research only; nothing promoted/registered)

Design (frozen before running): `EXPERIMENT_DESIGN.md`. Source verification: `../../dataset_candidates/m1_v1_4_0_g5_source_verification_v1/SOURCE_VERIFICATION.md`. Code: `run_experiment_v2.py`, `analyze_v2.py` (reuses v1 helper functions by import; v1 files unchanged). Raw results: `outputs/` (predictions for all 22 arms, `metrics_all_arms.csv`, `analysis_summary.json`, `run_info.json`).

## 1. Setup facts
- **FX source:** Fed G.5 single series, whole history, no splice with project FX. Verified against the Federal Reserve's own pages: methodology text "averages based on daily noon buying rates for cable transfers in New York City…" (monthly averages) and 6 of 6 Sri Lanka values equal to the FRED file (4 decimals). Remaining caveat: only 6 months compared; US noon rate, not CBSL's.
- **No missingness artefact:** all arms train only on origins ≥ 2001-02; no driver value is NaN in any used row (checked per arm: 0 NaN), so no driver missing-indicator exists. Exclusions: 13 training rows (origins 2000-01…2001-01) dropped for every arm incl. the control; training rows per refit 156–260 (frozen: 169–273).
- **Scoring set (all arms, identical):** 103 origins; 107 candidate targets 2016-02…2024-12 with origin ≥ 2015-02; excluded because the target or its origin month is missing in the project data (not filled): 2017-01, 2018-01, 2022-11, 2023-11. Phases: 57 pre-validation / 23 validation / 23 test.
- **Leakage:** driver values at origin t are dated ≤ t−1 (FX) and ≤ t−2 (ONI); target history ≤ t; labels used in training dated ≤ t. Placebo series are deliberately unrelated to real time (circular shifts; some contain post-origin values, which is irrelevant as they carry no real link).
- **Protocol:** identical to experiment v1 and the v1.3.0 backtest (h=12; XGBoost 160 trees depth 2, median imputer with missing indicators for the target-history features only; ETS and 3-yr seasonal mean unchanged; ensemble = mean of three).
- A_restricted differs slightly from stored v1.3.0 (MAE 1.871 vs 1.854) only because 13 early training rows were removed.

## 2. Results – all arms (ensemble; mn kg)
| Arm | MAE | RMSE | MAPE % | Bias | MAE pre/val/test | XGB MAE | cov80 2018+/test |
|---|---|---|---|---|---|---|---|
| FROZEN v1.3.0 | 1.854 | 2.389 | 9.11 | 1.24 | 1.631/1.985/2.277 | 2.086 | 56.8/60.9 |
| A_restricted (control) | 1.871 | 2.403 | 9.20 | 1.25 | 1.644/2.002/2.300 | 2.132 | 55.6/60.9 |
| FX (G.5) | 1.868 | 2.406 | 9.18 | 1.26 | 1.648/1.953/2.331 | 2.129 | 55.6/56.5 |
| ONI | 1.888 | 2.421 | 9.28 | 1.31 | 1.683/2.004/2.281 | 2.215 | 56.8/60.9 |
| FX+ONI | 1.884 | 2.417 | 9.27 | 1.30 | 1.659/1.984/2.343 | 2.198 | 56.8/60.9 |
| **T_step** (availability step, no driver info) | **1.804** | 2.310 | 8.84 | 1.10 | 1.595/1.946/2.179 | 1.869 | 58.0/65.2 |
| T_trend (time index) | 1.841 | 2.372 | 8.96 | 0.96 | 1.636/2.087/2.104 | 1.975 | 55.6/56.5 |

### Paired ΔMAE vs A_restricted (negative = better; 12-month block bootstrap 95% CI; ESS = effective n of 103)
| Arm | ΔMAE ens [CI] | ΔMAE XGB-only [CI] | DM p | wins/losses | ESS |
|---|---|---|---|---|---|
| FX | −0.002 [−0.045, +0.011] | −0.003 [−0.128, +0.031] | 0.91 | 56/47 | 90 |
| ONI | +0.018 [−0.016, +0.058] | +0.083 [−0.009, +0.196] | 0.42 | 44/59 | 39 |
| FX+ONI | +0.014 [−0.026, +0.026] | +0.065 [−0.056, +0.095] | 0.48 | 48/55 | 88 |
| T_step | −0.067 [−0.112, −0.022] | −0.263 [−0.393, −0.143] | 0.01 | 67/36 | 80 |
| T_trend | −0.029 [−0.120, +0.053] | −0.158 [−0.366, +0.021] | 0.56 | 62/41 | 82 |
| FROZEN | −0.017 [−0.027, +0.007] | −0.046 [−0.079, +0.021] | 0.12 | 57/46 | 103 |

### Real driver vs time/availability controls (ΔMAE ens [CI], positive = driver worse)
T_step→FX +0.064 [−0.003, +0.101]; T_step→ONI +0.084 [+0.023, +0.153]; T_step→FX+ONI +0.080 [+0.010, +0.127]; T_trend→FX +0.027 [−0.086, +0.110]; T_trend→ONI +0.047 [−0.052, +0.150]; T_trend→FX+ONI +0.043 [−0.067, +0.128].

### Placebos (every one; ΔMAE ens vs A_restricted [CI]; XGB-only Δ)
| Placebo (shift, months) | ΔMAE [CI] | ΔMAE XGB | DM p |
|---|---|---|---|
| FX −150 | +0.001 [−0.041, +0.039] | +0.048 | 0.97 |
| FX −110 | +0.024 [−0.009, +0.085] | +0.083 | 0.40 |
| FX −70 | +0.033 [−0.025, +0.087] | +0.178 | 0.30 |
| FX −30 | +0.059 [+0.008, +0.114] | +0.248 | 0.05 |
| FX +30 | +0.030 [+0.000, +0.054] | +0.104 | 0.06 |
| FX +70 | −0.008 [−0.030, +0.017] | −0.023 | 0.55 |
| FX +110 | −0.003 [−0.045, +0.039] | −0.016 | 0.89 |
| FX +150 | +0.028 [−0.009, +0.061] | +0.121 | 0.16 |
| ONI −100 | +0.034 [+0.005, +0.058] | +0.126 | 0.03 |
| ONI −50 | +0.017 [−0.030, +0.052] | +0.067 | 0.53 |
| ONI +50 | +0.009 [−0.043, +0.055] | +0.040 | 0.77 |
| ONI +100 | +0.058 [+0.010, +0.100] | +0.234 | 0.03 |
| FX+ONI (−110,−50) | +0.032 [−0.022, +0.092] | +0.112 | 0.33 |
| FX+ONI (−30,+50) | +0.071 [+0.013, +0.127] | +0.301 | 0.03 |
| FX+ONI (+70,−100) | +0.022 [−0.011, +0.041] | +0.087 | 0.17 |
| FX+ONI (+150,+100) | +0.058 [+0.016, +0.089] | +0.238 | 0.01 |

Placebo benchmark (real ΔMAE rank): FX real −0.002 vs placebos mean +0.020 (range −0.008…+0.059), 2 of 8 placebos as good or better → empirical p = 0.33. ONI real +0.018 vs placebo mean +0.029, 2 of 4 as good → p = 0.60. FX+ONI real +0.014 vs placebo mean +0.046, 0 of 4 better → p = 0.20 (but the real arm itself is slightly worse than the control, so this is "less bad than noise", not improvement).

## 3. Decision rule (pre-specified) – outcome
| Arm | (i) beats control, CI<0 | (ii) beats time controls | (iii) placebo p ≤ 0.2 | (iv) non-inferior to frozen | Defensibly valuable |
|---|---|---|---|---|---|
| FX | no | no | no (0.33) | yes | **no** |
| ONI | no | no | no (0.60) | yes | **no** |
| FX+ONI | no | no | yes (0.20) | yes | **no** |

## 4. Interpretation
- With a consistent, fully populated G.5 FX series and no missingness indicator, FX gives no gain (ΔMAE −0.002, CI [−0.045, +0.011]); ONI is slightly worse; FX+ONI is not better than the control.
- A feature carrying **no driver information** (T_step, the 2015-02 availability step) improves ensemble MAE by 0.067 [CI −0.112, −0.022] and XGBoost-only by 0.26: this reproduces and explains the v1 "improvement" – a regime/time proxy – and shows how easily an apparent gain arises. No real driver matches it.
- Real drivers sit inside the placebo cloud (placebo ΔMAE spans −0.008…+0.071). Shifted placebo drivers are mostly harmful, so the real series are not significantly better than noise-with-structure either.
- All effects are below the ≈1.5 mn kg monthly target noise. Paired tests have ESS 39–103; a small true effect (<~0.05) could not be detected – "not demonstrated", not "proved absent".

## 5. Recommendation
**Improvement from FX and ONI is not demonstrated; the external drivers do not provide defensible predictive value in this design. Keep v1.3.0 in production; do not promote v1.4.0.** The time/regime effect (T_step/T_trend) is a separate observation about the target series (level shift/trend not captured by v1.3.0 features), not a driver result; it is unvalidated beyond this single backtest and should be investigated with the target-source workstream before being used. Limitations: one backtest design, 103 origins with 12-month overlap, only two driver families, unresolved target allocation noise, 4–16 placebo draws per family.
