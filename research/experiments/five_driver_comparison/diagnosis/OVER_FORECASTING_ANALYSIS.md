# Over-forecasting analysis (22 test months, 2025-01 … 2026-10)

Read-only diagnosis. Everything below is computed from the **saved** `predictions.csv` and the verified 54-row dataset; no model was refitted.
Scripts: `scripts/d01_overforecast.py`. Tables: `csv/monthly_overforecast_diagnostic.csv`, `csv/test_feature_zscores_vs_training_window.csv`, `csv/error_by_season.csv`, `csv/error_by_calendar_month.csv`. Charts: `charts/01…03`.

## 1. How large and where
| Model | mean error (pred − actual), Mn kg | 2025 | 2026 (Jan–Oct) |
|---|---:|---:|---:|
| Seasonal naive | +0.71 | +1.04 | +0.31 |
| Ridge target-history | −0.02 | +0.44 | −0.57 |
| Ridge 4-driver | **+1.79** | **+3.20** | +0.10 |
| Ridge 5-driver | +1.22 | +2.18 | +0.06 |
| XGBoost 4-driver | +0.87 | +1.95 | −0.41 |
| XGBoost 5-driver | +0.69 | +1.82 | −0.67 |

The over-forecast is concentrated in **2025** (Jan–Aug and Nov–Dec). In 2026 the four- and five-driver Ridge are essentially unbiased on average (but with large offsetting monthly errors, e.g. 2026-04 +1.0, 2026-05 −2.8).

## 2. Exact decomposition (valid for StandardScaler + Ridge)
With centred/standardised features the Ridge intercept equals the **training-window mean of the target**. Therefore, exactly,

error = (training mean − actual) **[level offset]** + (prediction − training mean) **[feature contribution]**.

| Model | level offset | feature contribution | total |
|---|---:|---:|---:|
| Ridge target-history | +1.35 | −1.37 | −0.02 |
| Ridge 4-driver | +1.35 | **+0.44** | +1.79 |
| Ridge 5-driver | +1.35 | −0.13 | +1.22 |

* **75 % of the 4-driver bias is the level offset** (training mean 21.5 → 20.6 Mn kg vs. a test-window mean of ≈19.5).
* The target-history model suffers the *same* level offset but its lag/seasonal features pull the forecast down by −1.37 and cancel it. The driver models do not: relative to the target-history model, adding the four drivers raises forecasts by **+1.81 Mn kg on average (+2.76 in 2025, +0.67 in 2026)**. Adding Buyer Demand lowers the forecast by 0.57 on average (hence the 16 % MAE gain).
* Predicting the training mean alone would give MAE 1.92 (bias +1.35), i.e. the driver models' MAE (2.32 / 1.94) is no better than "always predict the training mean".

## 3. Do the 2021–2022 high values dominate the training distribution? — **Yes (supported)**
For the first test month the training window is 2021-05 … 2023-10 (20 rows): 8 rows from 2021 (mean **24.1**), 5 from 2022 (**19.7**), 7 from 2023 (**19.9**). The 2021 rows are 40 % of the window and 4.3 Mn kg above the other rows; the window mean (21.5) is ~1.7 above the 2025 actual level (19.8). 2021 is still 21 % of the window at the last test month. Annual means of the whole series: 2021 23.0, 2022 20.1, 2023 19.3, 2024 19.2, 2025 19.8, 2026 19.2 (`csv/annual_target_mean_2014_2026.csv`).
The offset therefore **decays as the window absorbs 2022–24** (training mean 21.55 → 20.57), which matches the improvement from 2025 to 2026.

## 4. Extrapolation: test features are far from the training window (supported, association only)
Standardised distance of each test row from its own training window (`csv/test_feature_zscores_vs_training_window.csv`):
* 2025 mean z: **ONI level +3.15**, FX 12-month change −1.34, Buyer 3-month change +1.57, price level +1.19, seasonal-mean −1.18.
  The training ONI is La-Niña-dominated (mean −0.50, SD 0.43, max +0.57); 2025 origins are around +0.8. A window SD of 0.43 turns a +1.3 gap into z≈3 (with the 2014–19 SD of 0.83 it would be ≈1.6) — a 20-row scaler is itself a source of instability.
* 16 of 22 test rows have at least one feature outside the training min–max (mean 2.3 features).
* Mean |z| by group, 2025 vs 2026: ONI 2.36 vs 0.28; Buyer 1.90 vs 0.99; rain 1.46 vs 0.95; FX 0.96 vs 0.53; price 0.94 vs 0.60; target-history 0.87 vs 0.80.
* |error| of the 4-driver model correlates with group |z|: ONI 0.57, FX 0.56, rain 0.49, Buyer 0.37, price 0.08, target-history 0.17 (22 autocorrelated months; descriptive only).
**What this does not show:** which driver's coefficient produced the +2.76 shift. That needs per-origin coefficients (a refit), which this read-only phase does not do.

## 5. Has the driver–export relationship changed (so that the model "mis-weights" regime change)? — **Not demonstrable**
See `STRUCTURAL_BREAK_ANALYSIS.md`: the level of exports fell (strong evidence), but no driver shows a stable, significant relationship to the target anomaly in *any* period, so there is no established relationship that could have "changed". The models cannot anticipate a level change because nothing in the feature set carries level information except the target lags; the driver features of 2025 simply lie outside the 2021–23 regime they were trained on.

## 6. Months, seasons, conditions
| Season (test months) | Seasonal naive bias | Ridge target-history | Ridge 4-driver | Ridge 5-driver |
|---|---:|---:|---:|---:|
| NE monsoon Dec–Feb (5) | +1.43 | +0.92 | **+3.08** | +2.52 |
| 1st inter-monsoon Mar–Apr (4) | +0.14 | −0.33 | +1.93 | +1.84 |
| SW monsoon May–Sep (10) | +0.44 | −0.58 | +1.12 | +0.45 |
| 2nd inter-monsoon Oct–Nov (3) | +1.15 | +0.71 | +1.69 | +0.77 |
Small cells (3–10 months, 1–2 years): seasonal patterns of error are **indicative, not established**. Each calendar month appears twice (Nov, Dec once).

Month-level highlights (`csv/monthly_overforecast_diagnostic.csv`):
* **2025-11 and 2025-12** (actual 17.7, 16.1): *every* model over-forecasts (naive +3.6/+4.5, target-history +2.5/+3.25, 4-driver +3.8/+4.5). These are shortfalls that no feature in the set anticipates; the cause is **unexplained** here (domestic disruption, shipping or price events were not investigated and should not be assumed).
* **2025-04, 2025-06…08**: 4-driver errors +3.2 to +4.5 while target-history is within ±0.6 — pure driver-contribution errors (+4.3 to +4.6 in Jun–Aug).
* **2026-05** (actual 21.7): all models under-forecast (target-history −3.5, 4-driver −2.8): an upside surprise.
* **2025-03** (actual 21.8, a *derived* target month) is the one 2025 month where the 4-driver model is close.

## 7. Answers
1. *Why over-forecast?* ≈¾ from a training-window mean ≈1.35 above the test level (2021 values); the rest from driver features pushing forecasts up (+2.8 in 2025) where test-time driver values (esp. ONI, FX 12-month change) lie outside the training regime.
2. *Do 2021–22 values dominate?* Yes in the early windows (40 % of rows at +4.3 Mn kg).
3. *Regime-change underestimation?* The models carry no level/trend mechanism; the target-history model compensates through lags, the driver models do not.
4. *Month/season association?* Larger in NE-monsoon months and Nov–Dec 2025, but with 1–2 observations per month this is not established.

## 8. Limits
Decomposition is exact; the "z-score" evidence is correlational; attribution to individual drivers needs coefficients (not available without refitting); 22 months, one window.
