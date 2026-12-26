# Leakage & Robustness Validation (script `04_leakage_tests.py`, results `leakage_test_results.json`)

Final run: **ALL_PASS = true** (all checks below executed on 2026-12-27; h=12, 22 origins, 8 models: A/B Ridge, A/B Elastic Net, A/B XGBoost, four-driver residual long, four-driver direct long).

| Test | Result |
|---|---|
| Future-target corruption (targets of rows beyond t−15 set to 1e9, baselines recomputed) | max prediction difference 0.0 for all models — PASS |
| Future-driver corruption | 0.0 — PASS |
| All future data corrupted | 0.0 — PASS |
| Hyperparameter selection under future corruption | selected α/l1 unchanged at 22/22 origins — PASS |
| **Negative control**: target lag 0 instead of 3 (forbidden rows corrupted) | predictions changed at 22/22 origins for all 8 models → the test can detect a wrong availability rule |
| Negative control: test-row drivers corrupted | prediction changed at 22/22 origins (test is sensitive) |
| Buyer release poison: 54 rows | 0 mismatches; 0 first-release-after-origin violations — PASS |
| **Negative control**: relaxed 3-month release rule | buyer features change in 46/54 rows → a wrong rule would be detected |
| Poisoned-buyer-rebuild prediction difference | 0.0 |
| Scaler fit on training rows only | scaler mean = training-row mean at 66/66 checks, 0 mismatches — PASS |
| Baseline OOS residual targets: corrupting later targets | 0 changes (rows 2014-01..2019-06) — PASS |
| **Negative control**: in-sample (fitted-value) residuals | MAE 1.996 < rolling-OOS residual MAE 2.297 → leaky construction is detectable and was not used |
| No silent zero-fill / no NaN buyer in complete rows | static scan of scripts 01–03 and `fd_lib.py` clean; rows used = 54 complete rows — PASS |

Dataset checks (script 01): dates continuous and unique; origin = month − 12; target equals the Tea Board merged series (max diff 3.6e-15); buyer released ≤ origin end for every row; lags FX/ONI/rain/price/target = 13/14/13/13/15 months before the target; independent builder reproduces the primary dataset exactly.

Caveats: (1) Buyer values are *latest revisions* of Comtrade (all 54 rows flagged revised) — release dates are respected, but revisions are not point-in-time vintages; this can make results look slightly better than a live system would be. (2) The 3-month Tea Board publication lag is an assumption. (3) Passing these tests shows no detected leakage via the tested channels, not proof of absence.
