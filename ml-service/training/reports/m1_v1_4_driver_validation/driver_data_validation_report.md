# M1 v1.4.0 – Phase 2: External driver data validation and source verification

Date of verification: 2026-12-24. Project dataset: `training/dataset/M1_combined_monthly_cleaned.csv` (SHA-256 `216a4d25…2c`, unchanged).
Scope: read-only investigation. No production artifact, dataset, fixture or backtest report was modified; v1.3.0 stays the production default; nothing was trained or promoted.

Status legend: **VERIFIED** = confirmed against an independent primary/secondary source in this phase; **PARTIAL** = some aspects confirmed; **UNRESOLVED** = could not be established (nothing has been assumed).

## 0. Headline findings

| Driver | Verdict for v1.4.0 | Why (one line) |
|---|---|---|
| LKR/USD, 2014-01 → 2024-12 (`real_cbsl`) | **Safe to use** | Matches Federal Reserve G.5 monthly (corr 0.9999, mean deviation 0.13 %) and World Bank annual averages (ratio 1.000). |
| LKR/USD, 2000-01 → 2013-12 (`synthetic`) | **Do not use** | Deviates up to 6.2 % from independent monthly data and is smoother than reality. An independent real series exists (see §2.2). |
| ONI / ENSO | **Usable only after re-extraction** | Source and timing are verified (NOAA CPC), but the dataset's ONI cannot be reproduced from any current NOAA table (mean abs deviation 0.235 °C, max 0.86 °C). |
| Rainfall (3 stations) | **Not safe as-is – needs additional data collection** | Original source unidentified; `-999` is not a measurement; unit labels and two extreme values unverified. |
| Colombo auction prices | **Not safe as-is – needs additional data collection** | Currency/unit plausibly LKR per kg but unverified; the dataset's aggregates match no published average; USD-priced rows have unknown handling. |
| Buyer-country demand | **Not available in the repo – needs new data** | `CT_*` columns are Sri Lankan exports (target restatement). Independent importer-side monthly data exists only for some importers, with 2–6+ month lags, and not for Sri Lanka's largest markets. `GDP_*`/`INF_*` do not match World Bank series. |

## 1. Method and evidence

* Dataset profiled read-only (`scripts/verify_drivers.py`); outputs: `coverage_by_driver.csv`, `fx_vs_independent_sources.csv`, `oni_vs_noaa.csv`, `rainfall_checks.csv`.
* External sources downloaded as snapshots with SHA-256 (`evidence/`, `evidence/SHA256SUMS.txt`): NOAA CPC/PSL ONI tables, FRED/Federal Reserve G.5 `EXSLUS`, World Bank `PA.NUS.FCRF`, NASA POWER monthly precipitation for three station coordinates.
* UN Comtrade public-preview API probes (`scripts/comtrade_preview_*.py`, results in `comtrade_monthly_availability.csv`). The free preview allows one period per call, so this is a spot-check at selected months, not a full availability audit.
* The repo itself contains **no** extraction notes or provider URLs for any driver (the earlier `data_provenance_audit.csv` says the same). Every provenance statement below therefore comes from external verification, not from project documentation.
* Not reachable from this environment: CBSL website (HTTP 403 to scripted access), Irrigation Department hydrology annual (returned an HTML block page, not the PDF), Department of Meteorology data pages (no machine-readable rainfall table found).

## 2. Driver-by-driver findings

### 2.1 Rainfall (`RAIN_Badulla`, `RAIN_Nuwara_Eliya`, `RAIN_Ratnapura`) – UNRESOLVED source

| Item | Finding | Status |
|---|---|---|
| Original source | Not documented in the repo. The values are **not** NASA POWER (Pearson vs POWER 0.18 / 0.44 / 0.23, no exact matches). Candidate original sources (Sri Lanka Department of Meteorology; Irrigation Department "Hydrology Annual" tables of principal-station monthly rainfall) could not be opened, so the dataset's source is **not identified**. | UNRESOLVED |
| Unit | Dominant label `mm` (NE 295 rows, Badulla 297, Ratnapura 290); `cm` labels on 5 / 3 / 10 rows. Implied annual means from `mm` rows: NE 2,583 mm, Badulla 1,757 mm, Ratnapura 3,777 mm, plausible for these wet/hill-country stations. | PARTIAL |
| `cm` rows | Values ×10 fall inside each station's normal monthly range (e.g. Ratnapura 2007-05: 73.3 → 733 mm; 2002-06: 56.3 → 563 mm), whereas read as mm they would be implausibly low for wet months. This supports the labels but does not verify them against the source. | PARTIAL |
| `-999` | 9 rows (Badulla 5, NE 1, Ratnapura 3). Negative rainfall is physically impossible, so `-999` **cannot be a measurement**; it is a missing-value code. For reference, NASA POWER documents `-999` as its fill value and uses it for months not yet published (its December 2026 value is `-999.0` on 2026-12-24). That is only an analogy: the dataset is not POWER, so the exact origin of the code is **unconfirmed**. Safe handling is therefore to treat it as missing (NaN), never as a number and never interpolated. | Semantics: logically safe; provenance UNRESOLVED |
| Outliers | Nuwara Eliya 2017-11 = 3,247 mm and 2021-05 = 2,816 mm (z ≈ 16 vs the rest of the station; every other NE month ≤ 636 mm). Likely recording or transcription errors, but not verifiable. | UNRESOLVED |
| Coverage / missing | 2000-01 → 2024-12. Missing + sentinel: NE 14, Badulla 18 (longest run 7 months), Ratnapura 11. | VERIFIED (dataset) |
| Independent cross-check | NASA POWER (0.5° grid) agrees weakly: Spearman 0.23 / 0.53 / 0.32; mean ratio station/POWER 1.44 / 0.95 / 2.03. Large ratios at the wet stations are expected for a coarse grid, so this neither validates nor refutes the station data. | PARTIAL |
| Availability / lag | Station source unknown, so its publication lag is **unknown**. For the POWER alternative: the November 2026 value was available on 2026-12-24 (lag < 1 month). | UNRESOLVED (station) / VERIFIED (POWER) |

Recommendation: do not use the three station columns as drivers until the source is identified and the outliers resolved. If the original stations cannot be re-sourced, a documented gridded product (e.g. NASA POWER, API `https://power.larc.nasa.gov/api/temporal/monthly/point`) can be added as a **separate, clearly labelled** rainfall driver; it is not the same variable as station rainfall.

### 2.2 LKR/USD exchange rate (`FX_USD_LKR`, `FX_origin`) – VERIFIED for 2014+

| Item | Finding |
|---|---|
| Real period | `real_cbsl` = **2014-01 → 2024-12 (132 months)**. Synthetic = **2000-01 → 2013-12 (168 months)**. The label changes exactly at 2014-01. |
| Unit | LKR per 1 USD (monthly average). |
| Independent check (monthly) | Federal Reserve G.5 `EXSLUS` (FRED, https://fred.stlouisfed.org/series/EXSLUS): real segment corr **0.9999**, mean deviation 0.13 %, max 1.43 %, 87 % of months within 0.5 %, 100 % within 2 %. The March 2022 float shows up in both series. |
| Independent check (annual) | World Bank `PA.NUS.FCRF` (https://api.worldbank.org/v2/country/LKA/indicator/PA.NUS.FCRF): dataset annual mean ÷ World Bank = 1.000 for 2014, 2018, 2022, 2024 (e.g. 2022: 322.63 vs 322.63). |
| Synthetic segment | corr 0.987 with G.5, but deviations up to **6.16 %**, only 24 % of months within 0.5 %, annual means off by up to 4.4 % (2000: 80.4 vs World Bank 77.0), and month-to-month volatility 25 % smaller than the real series over the same period (log-change sd 0.0092 vs 0.0122). Consistent with smoothed/interpolated annual data. Confirmed as **not real month-level observations**. |
| Original CBSL page | https://www.cbsl.gov.lk/en/rates-and-indicators/exchange-rates/usd-lkr-indicative-rate-chart returned HTTP 403 to scripted access; CBSL daily-indicator PDFs exist but were not parsed. That the real segment is CBSL's own series is **inferred** from the agreement with G.5 and the World Bank, not directly confirmed. |
| Alternative for 2000–2013 | G.5 `EXSLUS` is real monthly data back to 1973 and is available through 2026-11 on 2026-12-24 (https://fred.stlouisfed.org/graph/fredgraph.csv?id=EXSLUS). Usable only if you approve adding a new, separately labelled column; the existing column is not to be edited. |
| Availability / lag | G.5 published the November 2026 value before 2026-12-24, so lag ≤ about 1 month. CBSL publishes daily rates. Recommended lag: **1 month** (0 if forecasts are issued after month-end and the monthly mean is recomputed). |

### 2.3 Colombo auction prices (`AUC_*`) – UNRESOLVED currency/unit and aggregation

| Item | Finding | Status |
|---|---|---|
| Source | Not documented. Colombo weekly sale results are published by the brokers (Ceylon Tea Brokers, Forbes & Walker; the Tea Traders Association) and reported in the press, e.g. https://www.dailymirror.lk/print/business-news/Tea-auction-sees-improved-offering-demand-and-prices/273-278445. The dataset's exact source is not identified. | UNRESOLVED |
| Currency / unit | Magnitude (≈ 1,250–1,900 in 2024) matches rupees per kg, not USD (published USD average 2024 = $4.08/kg). The 2022 step-up is consistent with the LKR devaluation. So **LKR/kg is the likely unit**, but it is inferred from magnitude only. | PARTIAL |
| Match to published figures | Forbes & Walker (https://www.ft.lk/agriculture/Tea-industry-performance-in-2024-and-outlook-for-2025/31-771654): national average 2024 = **Rs 1,225.17**/kg, Q1 2024 = Rs 1,286.99, USD average $4.08 (implies ≈ 300 LKR/USD, consistent with the dataset's 2024 FX of 302). Dataset 2024: Medium-grade mean ≈ 1,303, High ≈ 1,700, Low ≈ 1,800, quantity-weighted all-grade ≈ 1,727. March 2024 weekly figures cited by Ceylon Tea Brokers/EconomyNext (High 1,301.52, Medium 1,217.39, Low 1,387.38; second-hand through a search result, article not opened) also differ from the dataset's March values (1,768 / 1,347 / 1,884). The **dataset aggregates are not the published averages**; the aggregation method (probably an unweighted mean of catalogue rows) is undocumented. | VERIFIED mismatch |
| Grade columns | The ordering Low > High > Medium agrees with the published elevation classes, suggesting High/Medium/Low = High/Medium/Low-grown, but this is an inference. | PARTIAL |
| USD-priced rows | `AUC_n_rows_price_in_USD` is non-zero in 21 of 25 years (0–5 rows a year). How those rows were treated (converted, excluded, or averaged in raw) is unknown, and a mixed-currency mean would be biased. Quantity rows labelled MT (`AUC_n_rows_qty_in_MT`) show the same issue for quantity. | UNRESOLVED |
| Coverage / missing | 2000-01 → 2024-12; missing: High 1 (2020-04), Medium 2 (2007-09, 2020-04), Low 1 (2020-04); 52 months contain at least one no-sale week; 1 month with zero sale weeks. | VERIFIED (dataset) |
| Availability / lag | Weekly results are published by the brokers on or just after sale day (press reports appear within the same week, e.g. a report dated 2026-11-15 covers the preceding sale). A complete calendar-month aggregate is available at month-end. Recommended lag: **1 month** (conservative). | PARTIAL |

Recommendation: collect sale-level or weekly broker data with explicit currency and unit, and re-aggregate with a documented, quantity-weighted method before using price features.

### 2.4 ONI / ENSO (`ONI_anom`, `ONI_total`, `ONI_season`) – source VERIFIED, dataset values NOT reproducible

| Item | Finding |
|---|---|
| Source | NOAA Climate Prediction Center, Oceanic Niño Index: 3-month running mean of SST anomalies in Niño 3.4 (5°N–5°S, 120°–170°W). Pages: https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/oni/v6/ (ERSSTv6), https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/ONI_v5.php, table https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt, PSL copy https://psl.noaa.gov/data/correlation/oni.data. |
| Unit | °C anomaly (`ONI_anom`) and absolute 3-month SST (`ONI_total`). |
| Alignment | The dataset row for month m carries the season *centred* on m (DJF → January); labels match NOAA's convention in all 300 rows. |
| Reproducibility | Same-month correlation with the current NOAA table 0.93; mean absolute difference **0.235 °C**, max **0.86 °C**; only 16 of 300 months equal NOAA to 0.01. The difference has a systematic drift (+0.13 °C mean in 2000–2004, −0.17 °C in 2015–2019), the signature of a different base period or ERSST version. Shifting by ±1–3 months worsens the match, so it is not an alignment error. `ONI_total` differs by up to 1.2 °C. The exact NOAA vintage used is **unidentified**. |
| Publication | The CPC page states the table "will continue to be updated by the 5th of each month". Because the value for month m needs month m+1's SST, the centred-m value first appears about the 5th of month m+2 (on 2026-12-24 the latest season in the table is SON, centred October). |
| Revisions | The CPC page states ONI values "may change up to two months after the initial real-time value is posted", and base periods are re-centred every five years, so past values also change slightly. |
| Status of the product | Per NWS Public Information Statement 26-05 (cited on the CPC page) the **Relative ONI (RONI)** is now used for official ENSO monitoring; the ONI table continues to be updated. Choice of index (ONI vs RONI) and ERSST version must be fixed and recorded. |
| Coverage / missing | 2000-01 → 2024-12, no missing months. |
| Recommended lag | **2 months** (latest usable centred month at origin t is t−2; t−1 only if the forecast is issued after the 5th of the following month). Use final-vintage values only with this lag; treat revisions as a documented backtest limitation (optionally test lag 4). |

Recommendation: re-extract ONI from one named NOAA table version (record URL, retrieval date and hash), keep the existing columns untouched, and add the re-extracted series as a new column.

### 2.5 Buyer-country demand – no independent dataset in the repo

**What the existing columns are.** `CT_World_netWgt` correlates 0.976 with the target (median ratio 0.98) and `CT_kg_<country>` columns sum to about 67 % of the target: they are Sri Lanka's own export quantities, i.e. restatements/components of the dependent variable, not buyer demand. Their origin is unresolved: the UN Comtrade public preview returned no monthly rows for Sri Lanka as reporter (2024-01, export, world and Russia) even though the dataset has values for that month, so they are probably not Comtrade-reported-by-Sri-Lanka data. Importer-side figures are also not equal to them: Türkiye's own report of imports from Sri Lanka for 2024-01 is 0.74 million kg versus 2.84 million kg in the dataset (a 26 % ratio; mirror data differ through timing, re-exports and classification).

**Independent importer-side monthly data (UN Comtrade public preview, HS 0902, partner Sri Lanka, importer-reported, spot checks).** Raw results: `comtrade_monthly_availability.csv`.

| Importer | Months returned (of 6 probes 2020-01 … 2025-10, plus 2026 probes) | Latest month seen on 2026-12-24 | Implied lag |
|---|---|---|---|
| Germany, USA, UK, Azerbaijan | every probed month up to the latest | 2026-09 | ≈ 3 months |
| Japan, Chile | every probed month up to the latest | 2026-10 | ≈ 2 months |
| Türkiye | all through 2026-06 | 2026-06 or later (2026-09 empty) | ≥ 3, up to ~6 months |
| Egypt | 2020 → 2025-10 only | ≤ 2025-10 | > 12 months |
| Saudi Arabia | 2020 → 2025-06 | 2025-06 or later | > 12 months |
| Pakistan | 2020-01 … 2024-06 | 2024-06 | > 24 months |
| **Russia** | only 2020-01 | 2020-01 | monthly reports absent since at least 2022-12 |
| **Iran, Iraq, UAE, Libya, Syria** | none in any tested period | – | no monthly data found |

Russia, Iran, Iraq and UAE are among the dataset's partner columns (and, to my knowledge, major buyers of Ceylon tea; the share of each is not established here), so a demand index built from public monthly importer data would not cover them. Absence in the free preview is not proof that the data do not exist in the authenticated API, national statistics offices, or ITC Trade Map; it is only what could be verified without credentials.

**Annual macro columns.** `GDP_*` and `INF_*` are annual values repeated for the 12 months of a year. Checked against World Bank annual series (`NY.GDP.MKTP.KD.ZG`, `FP.CPI.TOTL.ZG`): Japan and Chile inflation match for 2022–2024 (e.g. Japan 2024: 2.7 vs 2.74), but not for earlier years, and GDP growth does not match at all (Japan 2023: 2.43 vs 0.72; Chile 2023: 3.30 vs 0.68; Azerbaijan inflation 2023: 15.31 vs 8.79). Azerbaijan and Iran are NaN for 2024. The vintage (actual, estimate or forecast) is unidentified, which also makes them a leakage risk. Status: **UNRESOLVED**.

**Recommended lag** for any importer-side series: per-reporter availability masks, with a minimum of **3 months** (2–6+ observed). Annual macro series: at least **12 months** (published after year-end and revised).

## 3. Recommended availability lags (rule: a value for month m may be used at origin t only if m ≤ t − L)

| Driver | L (months) | Basis | Confidence |
|---|---|---|---|
| FX (G.5/CBSL monthly average) | 1 | G.5 Nov 2026 present by Dec 24; CBSL daily | Verified (G.5) |
| ONI | 2 | CPC: updated by the 5th; centred 3-month mean needs m+1; revisions ≤ 2 months | Verified (CPC text) |
| Rainfall (POWER, if used) | 1 | Nov 2026 present, Dec 2026 = fill value on Dec 24 | Verified (POWER) |
| Rainfall (station) | Unknown; use ≥ 2 until the source is known | – | Unresolved |
| Auction prices | 1 | Weekly broker reports; month complete at month-end | Partial |
| Importer-side trade data | ≥ 3, per reporter | Comtrade preview, §2.5 | Partial (spot checks) |
| Annual macro (GDP/INF) | ≥ 12 | Annual publication plus revisions | Not verified for this dataset |

All stored values are final/revised vintages, not real-time snapshots; no source gives vintage history for these series. This must be disclosed as a backtest limitation.

## 4. Recommendation for v1.4.0

**Safe to use now (existing data, no new collection):**
* LKR/USD exchange rate, **2014-01 → 2024-12 only** (`FX_origin = real_cbsl`), lag 1 month, never the synthetic rows, NaN before 2014.

**Usable after a limited, well-defined data task:**
* ONI/ENSO: re-extract from one recorded NOAA table version (lag 2). Low expected signal (earlier exploratory screen ≈ 0) but low risk.
* FX 2000–2013: optional, only if you approve adding the Federal Reserve G.5 series as a new labelled column.

**Requires additional data collection before use:**
* Rainfall: identify the original station source (or approve a documented gridded product) and resolve the two Nuwara Eliya outliers; treat `-999` as missing.
* Auction prices: obtain sale-level or broker weekly data with explicit currency/unit and a documented, quantity-weighted monthly aggregation.
* Buyer-country demand: no valid independent series exists in the repo. Needs a decision on the definition (importer-side import volumes from the authenticated Comtrade API / ITC Trade Map / national statistics, or a macro index with a documented vintage). Do **not** use `CT_*` as demand.

**Consequence for scope:** with only real FX and (re-extracted) ONI immediately usable, v1.4.0 could start as a two-driver candidate (FX 2014+, ONI) while rainfall, auction and buyer demand are collected. The usable FX history is 132 months, so the backtest and gate need a clear plan for the pre-2014 rows (NaN with missing indicators, or a restricted training window), and expectations for improvement over v1.3.0 should stay modest.

## 5. Unresolved items needing your input

1. Where did the original rainfall, auction and `CT_*` data come from (provider, files, extraction scripts)? The repo has nothing.
2. Approve or reject adding Federal Reserve G.5 as the independent FX source for 2000–2013.
3. Approve or reject a gridded rainfall product as a labelled alternative (NASA POWER or similar).
4. Definition of "buyer-country demand" in the proposal, and whether authenticated Comtrade/ITC access is available.
5. ONI vs RONI, and which ERSST version to freeze.
6. Source for 2025–2026 target actuals and driver values (the target source is also undocumented in the repo).

## 6. Source URLs

* NOAA CPC ONI (v6): https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/oni/v6/ · (v5): https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/ONI_v5.php · table: https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt · PSL: https://psl.noaa.gov/data/correlation/oni.data
* FRED / Federal Reserve G.5, Sri Lanka rupees per USD: https://fred.stlouisfed.org/series/EXSLUS · https://fred.stlouisfed.org/graph/fredgraph.csv?id=EXSLUS
* World Bank official exchange rate: https://api.worldbank.org/v2/country/LKA/indicator/PA.NUS.FCRF · GDP growth `NY.GDP.MKTP.KD.ZG`, CPI inflation `FP.CPI.TOTL.ZG` (same API pattern)
* CBSL USD/LKR page (403 to scripted access): https://www.cbsl.gov.lk/en/rates-and-indicators/exchange-rates/usd-lkr-indicative-rate-chart
* NASA POWER monthly point API: https://power.larc.nasa.gov/api/temporal/monthly/point
* Forbes & Walker 2024 review (via Daily FT): https://www.ft.lk/agriculture/Tea-industry-performance-in-2024-and-outlook-for-2025/31-771654
* Weekly Colombo auction reports (press): https://www.dailymirror.lk/print/business-news/Tea-auction-sees-improved-offering-demand-and-prices/273-278445
* UN Comtrade public preview API: https://comtradeapi.un.org/public/v1/preview/C/M/HS
* Not retrievable: Irrigation Department Hydrology Annual 2021-22 (https://irrigation.gov.lk/web/images/Publications/Hydrologyical_Annual_2021-22.pdf returned an HTML block page); Department of Meteorology bulletins (https://www.meteo.gov.lk/) contain no machine-readable monthly rainfall table that I could locate.
