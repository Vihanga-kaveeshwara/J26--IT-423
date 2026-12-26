# Data source audit (retrieved 2026-12-26 unless noted)

Status vocabulary: VERIFIED_REAL, REAL_BUT_PARTIALLY_VERIFIED, MANUALLY_TRANSCRIBED, ESTIMATED, SYNTHETIC, UNAVAILABLE. Nothing in `processed/` is SYNTHETIC, ESTIMATED or MANUALLY_TRANSCRIBED; nothing was interpolated or imputed.

## Repository inspection (before any acquisition)
- The existing project monthly dataset `ml-service/training/dataset/M1_combined_monthly_cleaned.csv` was **not** reused. Earlier forensic work (`ml-service/training/reports/target_dataset_forensic_investigation/`) found its monthly target, categories, rainfall, auction and 2000-2013 FX/ONI columns are SYNTHETIC; only annual totals 2014-2024 and 2014-2024 FX are real. No file in the repository was modified; all new work is under `research/data_acquisition/`.
- A file literally named `M1_Tea_Exports_USD_LKR_Merged_2014_2024.csv` does not exist in the repository.
- Reused as **prior downloads** (not re-downloadable today): the FRED EXSLUS CSV retrieved 2026-12-24 by an earlier session (`raw/exchange_rate/fred_EXSLUS_retrieved_2026-12-24.csv`). FRED/fred.stlouisfed.org timed out from this machine on 2026-12-26 (three attempts, urllib and curl).

## Per variable
| Variable | Source actually downloaded | Result | Status |
|---|---|---|---|
| TEA_EXPORT_QTY_KG (target) | Sri Lanka Tea Board Tea Statistics (WordPress admin-ajax `ajaxteaprice`, Export category 1692): 154 monthly JSON files, 2014-01..2026-10; Reexport 1789: 154 files | 154/154 months; 151 published totals + 3 derived (2025-03..05, Tea Board left the total row blank) | REAL_BUT_PARTIALLY_VERIFIED |
| Target cross-check | Forbes & Walker "Sri Lanka Tea Exports Summary" PDFs (12) + monthly reports (34 PDFs downloaded, not parsed) | 130 months 2016-01..2026-10 parsed | verification |
| USD_LKR | CBSL xlsx: monthly average, end-of-month, buy/sell (official) | 2014-01..2026-11, no gaps | VERIFIED_REAL (Fed G.5 agrees) |
| FX verification | FRED EXSLUS (prior download) | 155 overlapping months | verification |
| ONI / RONI | NOAA CPC `oni.ascii.txt`, `RONI.ascii.txt` | 154/154 each | VERIFIED_REAL (single source) |
| RAINFALL_MM | CHIRPS v3.0 monthly global GeoTIFFs via HTTP Range (91 rows each) + geoBoundaries LKA ADM2 polygons | 155 months, 592 pixels every month | REAL_BUT_PARTIALLY_VERIFIED |
| TEA_AUCTION_PRICE_USD | World Bank Pink Sheet (Colombo auctions, Sri Lankan origin) | 155 months | REAL_BUT_PARTIALLY_VERIFIED |
| TEA_AUCTION_PRICE_LKR | Forbes & Walker National Tea Sale Averages Summary PDFs (12) | 130 months (2015, 2017-2026; 2016 rejected, 2014 absent) | REAL_BUT_PARTIALLY_VERIFIED |
| TEA_PRICE_SUBDISTRICT_MEAN_LKR | Tea Board Sub District Price (1982) | 154 months, unweighted mean | REAL_BUT_PARTIALLY_VERIFIED (not a national auction price) |
| BUYER_DEMAND | UN Comtrade public preview API (no key) | **INCOMPLETE**, see `MODELING_READINESS_REPORT.md` | PARTIAL / UNAVAILABLE |

## Blocked or not obtainable
- FRED: unreachable today (timeouts). CBSL main site root returned 403 to curl but the statistical xlsx files downloaded fine with a browser user-agent.
- CHIRPS v2.0 URL pattern given in many tutorials returns 404; v3.0 (`products/CHIRPS/v3.0/monthly/global/tifs/`) is the live product.
- UN Comtrade: public preview allows one period per call and rate-limits aggressively (HTTP 429, about 1 successful call/minute with back-off). Iraq and Iran return no monthly records; Russia and UAE only a few periods; China, Azerbaijan and Türkiye report monthly. A free subscription key would remove the one-period and rate limits (not obtained; no key is stored anywhere).
- Sri Lanka's own Comtrade monthly exports (reporter 144) returned no records in the probe, so Comtrade could not serve as an independent check of the Tea Board total.
- CBSL tea export tables were not located; the Tea Board remains the primary target source and Forbes & Walker the independent cross-check.
