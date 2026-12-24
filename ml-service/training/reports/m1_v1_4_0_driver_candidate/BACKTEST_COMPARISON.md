# v1.4.0 candidate vs frozen v1.3.0 – backtest comparison (synthetic-target evaluation, NOT real-market evidence)

Identical protocol and identical 152 origins/targets (2012-01…2024-12, direct h=12). v1.3.0 numbers are its stored, hash-verified backtest (not re-run). Candidate = `FX_ONI` arm (G.5 FX + NOAA ONI features, lagged by publication delay). Files: `backtest_metrics_all_arms.csv`, `paired_analysis.json`, `../backtest/m1_demand_forecast_v1_4_0/`.
The target is the project's monthly series, which is synthetic at monthly level (see `../target_dataset_forensic_investigation/`). The synthetic generator itself includes FX/ONI effects "by construction", so even a positive result would not show real-market value.

## Ensemble metrics (mn kg)
| Arm | MAE | RMSE | MAPE % | Bias | MAE pre-val / val / test(2023-24) | XGB-only MAE | 80% cov 2018+ / test |
|---|---|---|---|---|---|---|---|
| **v1.3.0 (production)** | **1.701** | 2.199 | 7.88 | +0.73 | 1.514 / 1.985 / 2.277 | 1.883 | 66.7 / 56.5 |
| A_restricted (v1.3.0 features, rows ≥ 2001-02) | 1.710 | 2.207 | 7.92 | +0.74 | 1.519 / 2.002 / 2.300 | 1.907 | 67.9 / 60.9 |
| FX only | 1.721 | 2.220 | 7.96 | +0.73 | 1.538 / 1.953 / 2.331 | 1.942 | 69.1 / 60.9 |
| ONI only | 1.743 | 2.247 | 8.07 | +0.78 | 1.569 / 2.004 / 2.281 | 2.007 | 70.4 / 65.2 |
| **v1.4.0 candidate (FX+ONI)** | **1.729** | 2.237 | 8.01 | +0.76 | 1.541 / 1.984 / 2.343 | 1.992 | 67.9 / 60.9 |
| T_step (time-step control, no driver info) | 1.667 | 2.140 | 7.69 | +0.63 | 1.496 / 1.946 / 2.179 | 1.734 | 69.1 / 60.9 |

## Paired differences (negative = better than the comparison; 12-month moving-block bootstrap, 10,000 draws, 95% interval; ESS = effective n of 152)
| Comparison | ΔMAE ens [CI] | ΔRMSE ens [CI] | ΔMAE XGB-only | DM p (HLN) | wins/losses | ESS |
|---|---|---|---|---|---|---|
| FX vs v1.3.0 | +0.020 [−0.031, +0.068] | +0.021 [−0.025, +0.055] | +0.059 | 0.48 | 74/78 | 75 |
| ONI vs v1.3.0 | +0.042 [+0.005, +0.067] | +0.049 [+0.001, +0.074] | +0.123 | 0.04 | 62/90 | 80 |
| **FX+ONI vs v1.3.0** | **+0.029 [−0.019, +0.054]** | +0.038 [−0.015, +0.053] | +0.109 | 0.19 | 74/78 | 113 |
| FX vs A_restricted | +0.011 [−0.035, +0.054] | – | – | 0.67 | – | – |
| ONI vs A_restricted | +0.033 [−0.002, +0.056] | – | – | 0.11 | – | – |
| FX+ONI vs A_restricted | +0.020 [−0.023, +0.041] | – | – | 0.32 | – | – |
| T_step vs A_restricted | −0.043 [−0.079, −0.008] | – | – | 0.03 | – | – |
| FX vs T_step | +0.053 [−0.003, +0.098] | | | | | |
| ONI vs T_step | +0.076 [+0.022, +0.117] | | | | | |
| FX+ONI vs T_step | +0.062 [+0.002, +0.098] | | | | | |

## Placebos (pre-specified circular shifts, all reported; ΔMAE vs A_restricted)
FX: −150 −0.002, −110 +0.009, −70 +0.015, −30 +0.040, +30 +0.033, +70 −0.004, +110 −0.003, +150 +0.019 (real FX +0.011; 4 of 8 placebos as good or better, p = 0.56).
ONI: −100 +0.031, −50 +0.024, +50 −0.006, +100 +0.033 (real +0.033; 4 of 4 as good or better, p = 1.0).
FX+ONI: (−110,−50) +0.017, (−30,+50) +0.041, (+70,−100) +0.019, (+150,+100) +0.044 (real +0.020; 2 of 4 as good or better, p = 0.6).

## Promotion gate (existing non-inferiority gate, dry run)
`python training/m1_promotion.py --candidate 1.4.0 --baseline 1.3.0` → **all 9 criteria PASS** (overall MAE 1.729 ≤ 1.751; 2023-24 MAE 2.343 ≤ 2.377; RMSE 2.237 ≤ 2.299; coverage criteria pass). NOT promoted (no approval flag; pointer unchanged).
Non-inferiority is not improvement: the candidate is numerically worse than v1.3.0 on every headline metric.

## Pre-specified significance rule (as in experiment v2)
FX, ONI and FX+ONI each fail it: none beats its control with CI < 0, none beats the time-step control, placebo p > 0.2, none beats v1.3.0. **Statistically and practically meaningful improvement: NOT demonstrated.** The only arm that improves is the information-free time-step control (−0.043 vs control), reproducing the artefact found earlier: a regime/time proxy helps the synthetic series; real drivers do not.

## Conclusion
v1.4.0 is delivered as an integration-ready EXPERIMENTAL candidate that makes drivers usable by M3, not as a better forecaster. Keep v1.3.0 in production.
