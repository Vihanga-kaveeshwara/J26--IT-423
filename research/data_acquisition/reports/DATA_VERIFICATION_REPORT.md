# Data verification report

| Variable | Months (2014-01..2026-10 = 154) | Independent check performed | Outcome | Final status |
|---|---|---|---|---|
| TEA_EXPORT_QTY_KG | 154 (151 published, 3 derived) | Forbes & Walker totals (130 months) vs Tea Board exports + re-exports; Tea Board sub-total sums | 0.021 percent mean abs diff, corr 0.99993; F&W is a republication, so this is transcription-level verification only | REAL_BUT_PARTIALLY_VERIFIED |
| USD_LKR (CBSL avg) | 154 (155 available) | Fed G.5 / FRED EXSLUS | 0.19 percent mean abs diff, max 1.43 percent (2021-05), corr 0.99995 | VERIFIED_REAL |
| ONI | 154 | none independent (single NOAA table; ONI-vs-RONI comparison is definitional) | - | VERIFIED_REAL (official source) |
| RONI | 154 | same | - | VERIFIED_REAL (official source) |
| RAINFALL_MM | 154 (155 available) | none (no station data obtained) | CHIRPS is a satellite+station blend; month-to-month plausibility only (37.8-684.7 mm/month, 592 pixels every month) | REAL_BUT_PARTIALLY_VERIFIED |
| TEA_AUCTION_PRICE_USD | 154 | Forbes & Walker (130 mo), Tea Board sub-district mean (154 mo) | corr 0.998 / 0.997; 2023-07 anomaly (WB 2.48 vs about 3.2) | REAL_BUT_PARTIALLY_VERIFIED |
| TEA_AUCTION_PRICE_LKR_FW | 130 | World Bank x FX | median diff 1.0 percent, one 27.7 percent outlier (2023-07) | REAL_BUT_PARTIALLY_VERIFIED |
| TEA_PRICE_SUBDISTRICT_MEAN_LKR | 154 | World Bank x FX | 0.94 ratio, corr 0.997 | REAL_BUT_PARTIALLY_VERIFIED (not a national price) |
| BUYER_DEMAND | see coverage table in MODELING_READINESS_REPORT | none | - | UNAVAILABLE / PARTIAL |

Correlation is never used alone: level differences (mean/median/max percent) are reported for each pair.

## What was NOT verified
- Raw Customs data (the common origin of Tea Board and F&W exports) was not accessed; UN Comtrade did not return Sri Lanka-reported monthly exports in the probe, so there is no truly independent check of the target.
- CHIRPS rainfall was not compared with station or other satellite rainfall.
- The FRED copy is dated 2026-12-24; it could not be refreshed on 2026-12-26.
- Months whose CHIRPS files were updated less than 90 days after month end are flagged `possibly_preliminary` in `processed/rainfall_monthly.csv`; this is a heuristic from HTTP Last-Modified, not a statement from the data provider.
