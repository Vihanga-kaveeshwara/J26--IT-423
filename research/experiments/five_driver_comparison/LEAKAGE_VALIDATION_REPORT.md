# Leakage validation (script `03_leakage_tests.py`; results `leakage_test_results.json`) - ALL PASSED

| Test | Method | Result |
|---|---|---|
| (a) Future-corruption of the experiment | for each of the 22 test origins: set the target of every row with month > t-15 to 1e9 (including the test row's own target), set all features of every row after t to 1e9, and the features of rows t-14..t-1 to 1e9; refit and predict with NAIVE_SEASONAL, RIDGE_BASE/F4/F5/F5_FULL, XGB_F4/F5 | max absolute prediction difference **0.0** (identical) |
| (a) negative control 1 | add 5 Mn kg to the last legitimate training target | prediction changed in 22 of 22 origins |
| (a) negative control 2 | wrongly admit rows up to t-14 (violating the 3-month publication lag) with corrupted targets | prediction changed in 20 origins (the other 2, 2025-10 and 2026-01, have no row to admit because 2024-08 and 2024-11 are absent) |
| (b) Buyer-release corruption | for all 54 rows: set every Turkiye/Azerbaijan observation first released by Comtrade after the end of the origin month to 1e9, re-derive the buyer features independently | 0 mismatches in 54 rows |
| (b) negative control | allow releases up to 4 months after the origin | 44 of 54 rows changed |
| (c) Scaling/preprocessing | `StandardScaler` mean inside each Ridge refit compared with the mean of the training rows only | 0 mismatches in 22 origins |
| (d) Static code check | no `train_test_split`, `KFold`, shuffle, cross-validation, feature-selector or grid-search in the scripts | none present; features and hyperparameters are fixed lists/values |
| (d) Chronology | rows sorted by month; every training month <= t-15 (asserted at each refit) | holds |
Upstream, the acquisition step's own leakage tests for the buyer and the four-driver features were run earlier (0 failures; negative controls failed as intended) and the verification script re-checked the source-month timing of every feature in the 54 rows.

## What the tests do not cover
- **Revisions (vintage):** values are the latest revisions of Comtrade, Tea Board, CHIRPS, NOAA and World Bank data; real-time vintages were not available, so results may be optimistic or pessimistic by an unknown amount.
- **Publication-lag assumptions** (target 3 months, FX 1, ONI 2, rain 1, price 1) are inferred, not measured for all history.
- Design choices (the 9-month staleness cap, the 3-month windows, 20-row minimum, Ridge as primary) were fixed before modelling, but I examined exploratory variants afterwards; their results are labelled exploratory.
