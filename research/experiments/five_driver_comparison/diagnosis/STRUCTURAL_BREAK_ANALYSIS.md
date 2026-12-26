# Structural-break analysis (2014–2019 · 2020–2021 · 2022 · 2023–2026)

Read-only, descriptive/statistical tests on the 154-month target series and the verified four-driver features (`csv/` and `charts/06–08`; `scripts/d03_structural_validation.py`). In-sample diagnostics: they describe the history, they are **not** forecasting evidence. No observation was removed for any model; two checks drop four months (2020-03, 2020-04, 2020-05, 2021-04; values 13.3, 17.7, 22.0, 15.7) only as a robustness test.

## 1. Period descriptives (target, Mn kg/month)
| Period | n | mean | SD | CV % | trend / yr | seasonal-profile SD | seasonal-naive bias | seasonal-naive MAE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2014–2019 | 72 | 24.03 | 2.54 | 10.6 | −0.55 | 1.68 | −1.26 | 2.29 |
| 2020–2021 | 24 | 22.19 | 3.15 | 14.2 | +2.12 | 2.41 | −0.92 | 1.78 |
| 2022 | 12 | 20.14 | 1.84 | 9.2 | −0.97 | 1.84 | −2.40 | 2.58 |
| 2023–2026 | 46 | 19.38 | 1.94 | 10.0 | +0.16 | 1.48 | −1.82 | 2.10 |
(bias = actual − seasonal-naive forecast; negative ⇒ naive over-forecast.) Annual means: 26.5, 24.9, 23.4, 23.2, 22.7, 23.6 (2014–19) · 21.4, 23.0 (2020–21) · 20.1 · 19.3, 19.2, 19.8, 19.2 (2023–26).
Excluding those four months, the 2020–21 mean is 23.2, i.e. 2020–21 ≈ 2014–19 level, and the step-down occurs in **2022**.

## 2. Is there a level break? — **Yes, level non-stationarity is strongly supported; whether it is one abrupt break or a gradual decline cannot be separated**
Series = target minus its month-of-year mean (descriptive).
* Best single mean shift: **after 2021-12** (means +1.52 → −2.52, difference 4.0 Mn kg); sup-F = 143. Moving-block-bootstrap null 95 % points: 34 (block 6), 58 (block 12); bootstrap p ≈ 0.000 / 0.003 (400 resamples; resolution limit). Pettitt test also puts the change after 2021-12. The same break results with those four months removed (sup-F 199).
* Best **two** breaks (min 18 months): after **2016-04** and **2022-04**; segment means +3.5, +0.6, −2.6; the second split reduces residual SSE by a further 26 % over one break. Annual means (26.5 in 2014 → 22.7–23.6 in 2016–21 → 19.2–20.1 from 2022) suggest a **stepwise-and-gradual decline**; the tests detect any non-constant mean, including drift.
* **Since 2023 the level is stable** (mean 19.4, trend +0.16 Mn kg/yr; 2023 19.3, 2024 19.2, 2025 19.8, 2026 YTD 19.2). The test window is a stationary low-level regime that was never present in the 2021–23 training windows of the earliest origins.
* Variance: Levene test across the four periods p = 0.46 → **no evidence of a variance break** (the rolling-SD spike in 2020–21 coincides with the March–April 2020 collapse and the 2021-04 dip; cause not investigated).
* Seasonal profile: month-of-year profile correlation 2014–19 vs 2023–26 = 0.71 (vs 2020–21: 0.59) → seasonality is **moderately stable**, not identical.
* Cause of the level decline: **not investigated** here (production, area, price, demand, currency, policy are all candidates). The data do not identify it.

## 3. Are the driver–export relationships stable? — **Cannot be shown stable or broken; no relationship is established in any period**
Correlation of the target anomaly (y − seasonal-naive) with each of the eight driver features, per period (`csv/driver_anomaly_correlation_by_period.csv`):
* Only 2 of 32 feature-period cells reach p<0.05 (1.6 expected by chance): ONI-level in 2014–19 (−0.34) and price level in 2023–26 (+0.42).
* ONI level changes sign: −0.34 (2014–19) → +0.29 (2023–26), unadjusted p = 0.024 for the difference; with eight features compared this is not significant after correction (Bonferroni ≈ 0.19). The 36-month rolling correlation (chart 06) swings from −0.5 (2017) to +0.45 (2025), which is consistent with an unstable or spurious relationship, not proof of a changed one.
* FX, rainfall and price-change features: no significant difference between 2014–19 and 2023–26 (p ≥ 0.21), but they also show no significant relationship to begin with.
**Inference:** a *break in the driver relationship* is untestable when there is no robust relationship; evidence of structural change is established for the **target level**, not for driver coefficients.

## 4. Distribution shifts of the driver features (affects any model trained across periods)
`csv/driver_feature_distribution_by_period.csv`:
* FX 12-month log-change: mean +0.04 (2014–19), +0.07, +0.07, **+0.11 with SD 0.28 in 2023–26** (the 2022 currency crisis enters the features with a ~13-month lag). In the 2021-05…2023-10 training windows FX-12m mean +0.22; 2025–26 values are all (100 %) outside that range.
* ONI: training window (2021-05…2023-10) mean −0.50, max +0.57; 27–32 % of 2025–26 ONI features fall outside it.
* Price level (USD/kg): 3.49 (2014–19) → 3.24 → 3.14 → 3.89 (2023–26): the price regime moved up as exports moved down.
* Fractions of 2025–26 values outside the **2014–19** range: FX-12m 64 %, FX-3m 32 %, others ≤ 9 %.
These shifts are why a model trained only on 2021–2023 sees the 2025–26 drivers as out-of-distribution.

## 5. What this means
* **Supported:** a lower, stable level after 2022; drivers observed in 2021–23 differ in distribution from 2025–26.
* **Not supported:** that the drivers ever had a stable predictive relationship to the target at these lags, or that they changed. 
* **Not done / not to be done:** removing 2021–22 or the 2020–21 low months to improve scores. Any regime handling (windows, weights, level terms) must be pre-specified and tested out-of-sample (see `IMPROVEMENT_PROPOSALS.md`).

## 6. Caveats
In-sample tests on ≈154 autocorrelated points; block-bootstrap p-values are lower-bounded by the number of resamples; month-of-year demeaning uses the full sample (descriptive only); 2020–2021 contains the 2020 collapse and the 2021-04 dip (COVID-19 timing is plausible but was not tested); multiple-comparison correction was applied only qualitatively.
