# M1 v1.4.0 – Phase 2 data preparation: revised driver validation report (v2)

Supersedes nothing: the first report (`driver_data_validation_report.md`) is kept unchanged. This revision records the decisions you made and the work done under them.
Verification date: 2026-12-24 (retrieval timestamps are in `dataset_candidates/m1_v1_4_0_drivers_v1/MANIFEST.json`).

## 0. Scope, restrictions and what was (not) touched

* No model was trained. v1.3.0 artifacts, the production pointer (`default_version.json` → 1.3.0), the existing datasets, golden fixtures and backtest reports were not modified. Project cleaned dataset SHA-256 still `216a4d254de68640…` (raw `cc1b3dab621543e1…`).
* New, separate material only: `training/dataset_candidates/m1_v1_4_0_drivers_v1/` (candidate datasets, raw downloads, manifest, build script) and this report folder. The build script refuses to overwrite any output.
* Status legend: **VERIFIED** (independently confirmed here), **PARTIAL**, **UNRESOLVED** (not established; nothing assumed).

## 1. Summary of outcomes

| Item | Outcome |
|---|---|
| FX 2014-01→2024-12 | Use the project's real segment; independently corroborated; separate labelled G.5 series prepared; **not merged**. |
| FX 2000–2013 | Project values are synthetic and excluded. G.5 is comparable (see §2.1) but remains a separate, labelled column pending your approval of any use. |
| ONI | Re-extracted from one NOAA CPC table (ONI, not RONI); source, retrieval time, version evidence and hash recorded. Lag 2 months confirmed by the file's own update date. |
| Rainfall | NASA POWER prepared as a separate labelled dataset (3 points). Not combined with the unidentified station data. Representativeness caveats documented. |
| Auction prices | Excluded (unchanged). |
| Buyer-country demand | Excluded (unchanged). `CT_*`, `GDP_*`, `INF_*` not used. |
| Target 2025–2026 | Tea Board publishes monthly export totals through **2026-10**. **New finding:** the project's monthly target does not reproduce the Tea Board's monthly figures (annual totals match exactly, monthly allocation differs ~10 %). This is the main open risk (§2.6). |

## 2. Findings

### 2.1 Exchange rate

* **Real segment:** project `FX_origin = real_cbsl`, 2014-01 → 2024-12, 132 months, copied unchanged to `fx_project_real_2014_2024.csv`. Synthetic rows (2000-01 → 2013-12, 168 months) are not carried over and are never labelled as CBSL.
* **Independent series prepared:** Federal Reserve G.5 `EXSLUS` via FRED (https://fred.stlouisfed.org/series/EXSLUS; units: Sri Lankan rupees to one US dollar; monthly; not seasonally adjusted; history Jan 1973 – Nov 2026), written to `fx_fed_g5_exslus_2000_2026.csv` (2000-01 → 2026-11, 323 rows).
* **Comparability (132 overlapping months, `fx_comparability_summary.json`):** level correlation 0.99994; mean difference +0.131 % (sd 0.354 %, max 1.43 %, 87 % of months within 0.5 %); log-change agreement: 1-month corr 0.995 (mean abs gap 0.19 pp), 3-month corr 0.998 (0.28 pp), 12-month corr 0.9997 (0.28 pp). Largest gaps (1.0–1.4 %) occur in 2021–2022.
* **Conclusion:** the two sources are consistent enough for change-based features but **not identical**, so they are not spliced. Whether the G.5 monthly figure is a monthly average or an end-of-period quote was not verified here; the small, systematic +0.13 % offset suggests a definitional difference. Any use of G.5 for 2000–2013 requires your approval and should be a separate feature arm.
* **Lag:** 1 month (G.5 had Nov 2026 by 24 Dec 2026). CBSL's own site returned HTTP 403 to scripted access, so the real segment is corroborated, not confirmed against CBSL directly.

### 2.2 ONI (NOAA, not RONI)

* **Source of record:** `https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt` (CPC), retrieved 2026-12-24T13:40:56Z, HTTP `Last-Modified` 2026-12-03 19:31:56 GMT, SHA-256 `437ecb9a1775e895…`, 23,075 bytes. Output: `oni_noaa_cpc_2000_2026.csv` (322 rows, centred-month alignment, DJF = January).
* **Table version:** the CPC page for ERSSTv6 (`…/enso/oni/v6/`) and the file agree within the page's 1-decimal rounding (max diff 0.05 over 912 months), while the ERSSTv5 page differs by up to 0.44 °C; the PSL copy is v5-based. So `oni.ascii.txt` is the **ERSSTv6-based ONI** (inferred empirically; the file itself carries no version label). v6 and v5 differ by up to 0.40 °C (mean 0.07 °C), so the version must stay frozen.
* **Project's old ONI column:** matches neither table (mean abs diff 0.23 °C vs v6, 0.23 vs v5). It is not used.
* **Lag evidence:** the file was last modified 2026-12-03 and ends at SON 2026 (centred October). The October value therefore appeared in the first days of December, i.e. **2 months** after the centred month, matching the CPC statement "updated by the 5th of each month". Lag L = 2: `first_usable_origin_month` = centred month + 2.
* **Revisions:** CPC states values "may change up to two months after the initial real-time value is posted"; this is a documented limitation because the stored table is a single final-ish vintage.
* **RONI:** not used, as instructed. CPC now uses RONI for official ENSO monitoring (NWS PIS 26-05); the ONI table is still maintained.

### 2.3 Rainfall (NASA POWER, separate dataset)

* **Dataset:** `rainfall_nasa_power_2000_2026.csv`, 972 rows = 3 points × 324 months (2000-01 → 2026-12); 2026-12 is the API fill value `-999` (month not yet complete) and is stored as NaN with `is_fill_value_minus999 = True`. Every other month 2000-01 → 2026-11 has a value (0 missing).
* **Product (verified from the API itself):** POWER Monthly and Annual API v2.10.1, "Source Native Resolution", source `MERRA2`, parameter `PRECTOTCORR` = "average MERRA-2 bias corrected total precipitation at the surface of the earth", unit **mm/day**, time standard LST.
* **Aggregation:** the monthly value is POWER's monthly mean of the daily rate; `prectotcorr_mm_month` = mm/day × days in month (calendar-correct, 29 days for leap Februaries). No other smoothing; no gap filling.
* **Spatial coverage:** three point requests at approximate town coordinates, **not** at the unknown original stations: Nuwara Eliya (6.9497 N, 80.7891 E), Badulla (6.9934 N, 81.0550 E), Ratnapura (6.6828 N, 80.3992 E). POWER reports grid elevations of 681 m, 400 m and 317 m for these points; Nuwara Eliya town lies far higher (about 1,900 m, general knowledge, not verified here), so the gridded value smooths orographic rainfall. Earlier comparison against the station data gave only weak agreement (Spearman 0.23 / 0.53 / 0.32), which is expected for coarse reanalysis versus point stations and means the two must never be mixed.
* **Not verified:** the exact MERRA-2 grid spacing (documented as roughly 0.5° × 0.625°, not confirmed in this phase) and whether the most recent months are later revised.
* **Lag:** 1 month (Nov 2026 present, Dec 2026 = fill value on 24 Dec 2026).
* **Original station data:** unchanged and still unresolved (source, `-999` provenance, `cm` rows, two Nuwara Eliya outliers). `-999` remains a missing-value code.

### 2.4 Auction prices – excluded

Remains excluded: no reliable source, currency or aggregation method documented. Reference points collected for the future source search: Forbes & Walker reports a 2024 national average of Rs 1,225.17/kg ($4.08/kg) – the project's columns do not reproduce published averages.

### 2.5 Buyer-country demand – excluded

Remains excluded pending the research definition and an independent importer-side source. `CT_*` (Sri Lankan export restatement) and the unverified `GDP_*`/`INF_*` columns are not used.

### 2.6 Target data (official Tea Board export statistics)

* **Official source:** Sri Lanka Tea Board "Tea Statistics > Export" (https://srilankateaboard.lk/tea-statistics/), reached through the page's own public query form (`admin-ajax.php`, action `ajaxteaprice`, category 1692). The static "Tea Exports Volume" page lists monthly PDFs only through October 2023, so the query form is the current source. Retrieval 2026-12-24; 183 monthly responses (2011-08 → 2026-10) saved verbatim in `raw/tea_board_export_json/`; parsed into `target_tea_board_monthly_exports_2011_2026.csv`.
* **Which months exist:** 2025-01 → 2025-12 (12) and 2026-01 → 2026-10 (10). **Nothing is published for 2026-11 or 2026-12.** Do not assume a full 2026.
* **Totals:** for 19 of these 22 months the row "Total Exports (Without RTD)" is present; **2025-03, 2025-04 and 2025-05 have a blank total row** (their "Grand Total (Without RTD)" is present). These three are not derived and stay missing.
* **Two different totals:** "Total Exports (Without RTD)" and "Grand Total (Without RTD)" differ by roughly 1.4–2.0 million kg per month (Dec 2024: 20.86 vs 22.57). The Forbes & Walker 2025 summary equals the Tea Board *Grand Total* in all 12 months (max difference 0.5 kg), and the Tea Exporters Association's October 2026 figure (20.44 million kg) equals the Tea Board's 2026-10 grand total. Headline "exports" quoted in the press are therefore the **grand total**, not the quantity matching the project's target.
* **Finalization:** the Tea Board publishes no preliminary/final flag, and some months carry the note "Data Source – Dept of Customs". Stability evidence: the 12 months of 2025 as published in January 2026 (Forbes & Walker) are identical to what the Tea Board shows in December 2026, so 2025 months did not change over 11 months. For 2026 there is no earlier vintage to compare, so **finalization of 2026 months cannot be established**; the latest months (2026-09, 2026-10) should be treated as provisional.
* **Target definition check (important):** comparing the project's `TB_Total_Exports_model_mn_kg` with the Tea Board "Total Exports (Without RTD)" for 2012–2024 (`target_project_vs_tea_board_*.csv`):
  * annual totals match exactly (ratio 1.000) in every full year 2014–2016, 2018–2021, 2023 and 2024; the other years differ only where the project has a missing month (2017: 0.984, 2022: 0.997) or earlier (2012: 1.039, 2013: 1.019);
  * **monthly values do not match** (all overlapping months, 2011-08 to 2024-12): mean absolute month-level gap 1.66 million kg (the target's own s.d. is 3.4); only 8 % of months are within 1 % and 77 % within 10 %. For 2014–2024 the monthly correlation is 0.81, and 0.61 for within-year deviations.
  * So the project's monthly target has the same annual totals as the Tea Board but a different monthly allocation. The reason (different reporting-month convention, earlier vintage, redistribution of annual totals, or another source) is **unresolved**.
  * Consequence: continuing the series with current Tea Board monthly values would introduce a definitional/allocation break at 2025-01, and 2025–2026 evaluation on official values is not like-for-like with how v1.0–v1.3 were trained. Needs your decision (§5, items 1–2).
* The Tea Board also has values for two months the project lacks (2017-01 = 19.56 million kg, 2022-11 = 18.54). They are recorded but **not used to fill the project dataset**.

## 3. Candidate dataset inventory (`training/dataset_candidates/m1_v1_4_0_drivers_v1/`, version `m1_v1_4_0_drivers/v1`)

| File | Rows | SHA-256 (first 16) |
|---|---|---|
| `fx_project_real_2014_2024.csv` | 132 | `78c339e8393423d6` |
| `fx_fed_g5_exslus_2000_2026.csv` | 323 | `2dd3078b66452555` |
| `fx_comparability_2014_2024.csv` | 132 | `75ca6e2793ba13ff` |
| `fx_comparability_summary.json` | – | `bbc7130eaf08a38e` |
| `oni_noaa_cpc_2000_2026.csv` | 322 | `b7fa4b5c9917866a` |
| `rainfall_nasa_power_2000_2026.csv` | 972 | `4a071814e5cdccb3` |
| `target_tea_board_monthly_exports_2011_2026.csv` | 183 | `7c0cd7a281989f51` |
| `target_project_vs_tea_board_monthly.csv` | 154 | `156c68f48e33c543` |
| `target_project_vs_tea_board_annual.csv` | 13 | `6669255c804b4a06` |

`MANIFEST.json` holds the full SHA-256 of every candidate file, the project dataset hash, and the hashes of 196 raw files (verbatim downloads: NOAA ONI table and pages, FRED CSV and series page, NASA POWER JSON and parameter definition, Tea Board JSON responses and pages, Forbes & Walker PDF).

Source URLs and retrieval: NOAA CPC ONI `https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt`; FRED `https://fred.stlouisfed.org/graph/fredgraph.csv?id=EXSLUS`; NASA POWER `https://power.larc.nasa.gov/api/temporal/monthly/point` (parameters PRECTOTCORR, community AG); Tea Board `https://srilankateaboard.lk/wp-admin/admin-ajax.php` (action `ajaxteaprice`), page `https://srilankateaboard.lk/tea-statistics/`; Forbes & Walker 2025 summary `https://www.forbestea.com/pdf/SRI LANKA TEA EXPORTS SUMMARY 2025_1769136367.pdf`. All retrieved 2026-12-24.

## 4. Availability rule for v1.4.0 (value for month m usable at origin month t only if m ≤ t − L)

| Driver | L | Evidence |
|---|---|---|
| FX (project real 2014+, G.5 separately) | 1 | G.5 Nov 2026 present on 24 Dec |
| ONI (CPC table, v6-based) | 2 | File modified 3 Dec 2026 includes centred October; CPC "by the 5th" |
| Rainfall (POWER) | 1 | Nov 2026 present, Dec 2026 = fill on 24 Dec |
| Target (Tea Board) | monthly total published after month end; lag not measured | Data for 2026-10 present on 24 Dec; 2026-11 absent |

All stored values are final-vintage snapshots, not real-time vintages.

## 5. Unresolved issues

1. **Target allocation mismatch (highest priority):** why the project's monthly target differs from the Tea Board's monthly totals while annual totals agree. Decide the target for v1.4.0: keep the project series through 2024 and score 2025–26 on Tea Board "Total Exports (Without RTD)" with an explicit break caveat, or approve rebuilding the target from the official monthly series (which would change the target definition for all training and make v1.4.0 not directly comparable to v1.3.0).
2. **Which Tea Board total is "the target":** "Total Exports (Without RTD)" reproduces the project's annual totals; the broker/press headline is the Grand Total (about 8 % larger). Mixing them would corrupt the series.
3. **Missing official totals:** 2025-03, 2025-04, 2025-05 (blank total row). Cannot be derived without the category rows being complete; needs the Tea Board or a corrected response.
4. **Finalization of 2026 months** (no flag; 2025 months stable for 11 months). Latest months should be treated as provisional.
5. **2026-11 and 2026-12 targets** do not exist yet.
6. **FX:** G.5 definition (monthly average vs period quote) unverified; CBSL primary page inaccessible; 2000–2013 use of G.5 needs your explicit approval and would remain a separately labelled arm.
7. **ONI:** the CPC file carries no version label (v6 inferred); values are revised for up to two months and base periods shift every five years.
8. **Rainfall:** POWER is a different variable from the original station data; exact grid spacing and revision behaviour of recent months unverified; original station source, `-999` origin, `cm` rows and Nuwara Eliya outliers still unresolved.
9. **Auction prices:** source, currency and aggregation undocumented (excluded).
10. **Buyer-country demand:** definition and an independent importer-side source (excluded).
11. **Real-time vintages:** none of the series keeps vintage history; backtests use final values and are mildly optimistic.
