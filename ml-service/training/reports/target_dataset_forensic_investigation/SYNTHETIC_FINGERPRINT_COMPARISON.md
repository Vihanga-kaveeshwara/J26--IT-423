# Synthetic-fingerprint comparison (READ-ONLY; numbers from `forensic_compare.py`, full output `forensic_numbers.json`, month table `SYNTHETIC_ROW_MATCH_REPORT.csv`)

## 1. Files located (searched repo + whole of D:\ + user folders)
| Role | Path | sha256 |
|---|---|---|
| Project cleaned (training) | `ml-service/training/dataset/M1_combined_monthly_cleaned.csv` | `216a4d25…` (working tree; LF-normalised `f27dd727…`) |
| Project raw | `ml-service/training/dataset/M1_combined_monthly_raw.csv` | `cc1b3dab…` (working tree CRLF; LF-normalised `f35a9cde…`) |
| **Real CSV** | `D:\Final Research\dataset\M1\without colombo auction data set\M1_Tea_Exports_USD_LKR_Merged_2014_2024.csv` (132 rows; **outside the repo**) | `05042a66…` |
| **Synthetic package** | `D:\Final Research\dataset\M1\synthetic dataset\m1_synthetic_dataset.zip` (README, `generate_synthetic_data.py`, `reference/` copy of the real CSV, `data/raw_sources/tea_board_exports_monthly.csv`, `data/answer_key/…`) | `3c757666…` |
| Synthetic combined raw | `D:\Final Research\dataset\M1\synthetic dataset\M1_combined_monthly_raw.csv` | `f35a9cde…` |
`tea_board_exports_monthly.csv` exists only inside that zip (extracted by me to the scratchpad, outside the repo; originals untouched). Git: raw first committed `f677a55` (2026-10-19), cleaned `fa77065` (2026-10-21), both by `sasindu2003`.
The README in the zip states verbatim: "Status: SYNTHETIC", "Monthly values are NOT your transcribed monthly figures. Only the annual totals match them", annual 2000–2013 "Synthetic, approximate (round-million-kg anchors)", USD/LKR 2000–2013 synthetic, everything else (monthly split, categories, auction, rainfall, ONI, macro, competitors, Comtrade, CPI) synthetic; and "432 logged defects" injected.

## 2. Fingerprint checks (actual values)
| Fingerprint | Synthetic dataset | Real CSV | Project dataset |
|---|---|---|---|
| 2012 annual total | anchor 318 mn kg (generator `approx_mkg`); answer key 318,000,000 | n/a (starts 2014) | cleaned **317,999,999** (raw 291.7 mn only because 2012-12 total is blank) |
| 2013 annual total | anchor 317 mn kg; answer key 317,000,001 | n/a | cleaned **317,000,000** (raw 558.9 mn because of an injected ×10 typo in 2013-11) |
| 2003-12, 2017-01, 2022-11 | all quantities and value blank | present (2017-01, 2022-11 are in the real 2014–2024 range: real Tea Board = 19.56 / 18.54 mn kg) | blank in raw **and** cleaned (all 7 TB columns) |
| 2000–2005 units | `mn_kg` (injected unit mismatch) | n/a | `TB_Quantity_Unit = mn_kg` 2000–2005, `kg` 2006+ |
| Duplicate rows | 2007-02, 2009-10 | none | same 2 duplicates in raw (302 rows) |
| Category shares | generated | no categories | 2014–2024 shares Bulk 48.8 / Packets 34.8 / Bags 12.9 / Instant 2.5 / Green 1.05 %, with month-to-month sd of only 1.35 / 0.91 / 0.70 / 0.14 / 0.04 pp (implausibly stable for real data) |
| Injected defects | listed in `injected_issues_log.csv` (×10/×0.1 total typos 2013-11, 2023-10, 2020-09, 2009-08; Packets +6% 2005-01, 2012-06, 2023-04; blank totals 2020-06, 2022-09, 2012-12) | – | the project's own `target_corrections_log.csv` "corrects" exactly these months (2009-08, 2013-11, 2020-09, 2023-10 typos; 2020-06, 2022-09, 2012-12 nan-fills; 2005-01, 2012-06, 2023-04 component flags) |

## 3. Exact row-level comparisons (not rounded)
**Project RAW vs synthetic `tea_board_exports_monthly.csv`** (300 months, duplicates collapsed to first): Bulk, Packets, Bags, Instant, Green, Total, Value — **100% exact equality of every month where both are present** (297, 297, 297, 297, 297, 294, 292 months), **identical missing-value pattern in 300/300 months**, max abs diff 0.0, unit column 100% equal, same duplicate months.
**Project RAW vs `D:\…\synthetic dataset\M1_combined_monthly_raw.csv`**: after line-ending normalisation the files are byte-identical; every one of 19 compared TB/ONI/RAIN/FX columns equal in 100% of months, no differing columns.
**Project CLEANED target vs synthetic answer-key "True_Total_Exports_kg"** (`TB_Total_Exports_model_mn_kg`×1e6, 297 non-missing months): all 297 within 499 kg; 2006–2024 max difference 2 kg (2008-12: −2, 2020-04: +1; rest exact to ≤0.5 kg rounding); 2000–2005 differences ≤499 kg = 3-decimal mn_kg rounding.
**Project CLEANED vs REAL CSV monthly (2014–2024, 130 comparable months)**: **0 exact matches**, mean abs diff 1,491,061 kg (6.9%), max 37.8%, corr 0.81. Real-CSV annual totals vs project annual totals: equal within ±3 kg in 9 of 11 years (the other two have a blank month: 2017, 2022).
**REAL CSV vs current official Tea Board monthly table (my AJAX download, "Total Exports (Without RTD)")**: **132/132 months exactly equal, corr 1.0** – the user's transcription is genuine and verified against the official source.
**FX**: project `FX_USD_LKR` 2014–2024 equals the real CSV's `USD_LKR_Monthly_Average` in 132/132 months (`FX_origin = real_cbsl`); 2000–2013 `FX_origin = synthetic`.
Annual table: `annual_totals_comparison.csv`.
