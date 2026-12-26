# Driver-level analysis

Read-only. Correlations use the dataset's own lags (source month = target − 13 for FX/rain/price, −14 for ONI, variable 14–21 for Buyer Demand). "Anomaly" = target − seasonal-naive (past-only seasonal mean, `y_seas_mean`); "d12" = 12-month change of the target vs 12-month change of the feature. p-values use an autocorrelation-adjusted effective n and are **not** corrected for the ≈10 features × several views examined. Tables: `csv/feature_target_association.csv`, `csv/cross_correlation_driver_lags.csv`, `csv/driver_coverage.csv`, `csv/driver_vs_target_history_oos_residual.csv`.

## 1. Summary table
| Driver (features) | coverage / delay assumed | r with level (154 / 54 rows) | r with anomaly (154 / 54) | r with d12 (154) | r with Ridge target-history OOS error (22) | verdict |
|---|---|---|---|---|---|---|
| **USD/LKR** (3m, 12m log-change) | 154/154 months, CBSL; lag 1 | −0.05/−0.11 (154) | −0.12, −0.14 / −0.22, −0.22 | 0.01, 0.04 | −0.04, −0.32 | weak; peak lag 8 (−0.24) not usable at h=12 |
| **ONI** (level, 3m change) | 154/154, NOAA CPC; lag 2 | 0.02, −0.12 | −0.09, −0.06 / +0.18, −0.31 | −0.19 (p=.06), −0.23 (p=.03) | +0.06, 0.00 | weak, unstable sign |
| **Rainfall** (latest, 3m mean) | 154/154, CHIRPS v3 aggregate; lag 1 | 0.00, −0.01 | −0.02, +0.06 | −0.12, −0.07 | +0.18, +0.28 | none detected |
| **Tea auction price** (USD level, 3m change) | 154/154, World Bank; 2023-07 masked ⇒ 2 rows lose features; lag 1 | −0.18, −0.09 | +0.11, −0.04 | **+0.32 (p=.001)**, +0.08 | −0.22, −0.07 | only candidate that survives a rough multiplicity allowance (≈8 tests: p≈.01) — a hypothesis to test, not a finding |
| **Buyer Demand B1** (log level, 3m change) | 92/154 months (2019-01…2026-08), Comtrade; 54 usable rows, delay 2–9 months; all 54 rows use revised values | +0.36, −0.07 (54 rows) | +0.30, −0.10 (54) | n/a | +0.11, +0.06 | level r≈0.3 (p≈0.12), no residual signal |

Notes: coverage of the four non-buyer drivers is complete on all 154 months; every feature gap in the four-driver candidate is the masked 2023-07 price (1 + 2 cells). Rainfall is a national CHIRPS aggregate (partially verified), price a single World Bank series (2023-07 suspect, unexplained).

## 2. Per-driver diagnosis
### USD/LKR
* Relevance: an LKR-priced cost base and a USD-priced product make depreciation plausibly supportive of export volume; but the 2022 crisis is a single event, and its sign/magnitude depends on lags (peak association at 8 months: −0.24, wrong sign for a simple "depreciation boosts exports" story).
* Why weak: only one large episode in 154 months; 12-month change has SD 0.28 in 2023–26 vs 0.04 in 2014–19 (distribution shift); at the h=12 lag (13) r≈−0.12.
### ONI
* Relevance: ENSO affects Sri Lankan rainfall/yields with several-month lags — a plausible but indirect channel (ONI → rainfall → crop → exports).
* Why weak: the correlation with the target anomaly changes sign across periods (−0.34 → +0.29); training windows contain only a La-Niña-dominated stretch (mean −0.50, SD 0.43), so 2025 values are z≈+3; the rolling correlation swings between −0.5 and +0.45.
### Rainfall
* Relevance: the most direct agronomic driver, but a national aggregate of 592 pixels averaged over months hides regional (up-country/low-country) and seasonal timing effects, and the crop response lags by weeks to months; no lag has |r| above 0.22 and the largest values sit at lags 23–24, where chance is plausible.
### Tea auction price
* Relevance: price reflects supply shortages/demand strength and influences producers' selling; it also reflects currency (USD price of LKR-denominated sales).
* Evidence: level and anomaly correlations are small, but the **year-on-year change** of the feature correlates +0.32 with the year-on-year change of exports at the h=12 lag (p≈.001). With the level shift (price up, exports down after 2022) the level association is negative; the change association is positive. The two views differ, which indicates the Ridge level features and the change relationship are not capturing the same thing. A candidate for a *changes-based* design (pre-registered), not a result.
* Data issue: 2023-07 value (2.48 USD/kg) suspect and excluded; the two affected rows are the 2024-08 and 2024-11 targets, which are therefore absent from the 54-row sample.
### Buyer Demand (B1 = Türkiye + Azerbaijan imports from Sri Lanka)
* **Coverage:** Türkiye and Azerbaijan 92 usable months (2019-01…2026-08); the 54-row sample is limited by the as-of release rule (delay 2–9 months; 13/54 rows at 2 months, 16 at 3; 13 rows ≥ 6 months stale). Comtrade batches in 2021–22 caused the 12 dropped months (see `DATASET_VERIFICATION_REPORT.md`).
* **Size:** B1 direct imports average **9.2 %** (4.2–18.4 %) of Tea Board exports. Per-country means (% of Sri Lanka's total exports, where data exist): Türkiye 4.1, Azerbaijan 2.9, Russia 12.5 (96 months; no 2022+ usable data), China 5.0, UAE 4.5; Iraq and Iran 0 months.
* **Missing Iraq/Iran:** Iraq and Iran are not observed at all; the earlier buyer-demand reports estimated them at 30–38 % of exports to the candidate markets vs 22–30 % for B1 (estimates not re-verified here). The index therefore reflects two secondary markets, and a weak result **must not be read as "buyer demand is unimportant"**.
* **Recorded imports ≠ buyer demand:** the series measures reporter-declared import quantities (HS 0902), which include re-exports/transit, stock building, timing of shipments (a month or two after Sri Lankan export), mixed origin blends, and reporter/partner classification issues. Türkiye reports only 30–55 % of Sri Lanka's own export figures for it (unexplained). 
* **Sanity check against the target:** same-month B1 imports vs Tea Board total exports: level r = 0.27 (p≈.04), but **12-month-change r = −0.03** (p=.81), with 1- and 2-month lags similar. B1 neither tracks nor leads total-export *variations* in this period, even without any forecast horizon.
* **Comtrade revisions:** all 54 rows use the *latest revised* values (every row has a revised component); no first-release vintages exist; the size of the revisions is unknown. Revised values can differ from what a real forecaster would have seen, so the test is optimistic about data quality if anything, and cannot be improved without vintage snapshots.
* **Predictive role in the experiment:** r(level) ≈ +0.36 and anomaly ≈ +0.30 on 54 rows (p≈0.12); no association with the target-history error. The F4→F5 improvement is therefore best read as a **correction of other features' over-prediction** (buyer increment −0.57 Mn kg on average), not demonstrated demand information. Short-lag association is higher (best lag 5: +0.36, n=87, p=.004) but, as with the other drivers, not usable at 14–21 months.

## 3. Possible reasons for weak predictive performance (cross-driver)
1. Horizon: associations peak at 1–10-month lags, but the design requires information ≥13 months old.
2. Aggregation: national monthly means for rainfall/price; two of ≥5 buyer markets.
3. Sample: 20–39 training rows; VIF up to ~100s in the smallest window.
4. Regime change in the level and in driver distributions (2022).
5. Possible non-linearity/threshold effects (not tested here; XGBoost with 160 depth-2 trees did not rescue the drivers in the earlier run).
6. Data quality limits: suspect price month, derived targets (3 months), revised Comtrade values.

## 4. What is not concluded
No driver is declared useless: evidence is limited to one horizon (12), one sample (54 rows), one window (22 months) and simple lag features. The weak/strong labels above describe *this evidence*, not the drivers' real-world importance.
