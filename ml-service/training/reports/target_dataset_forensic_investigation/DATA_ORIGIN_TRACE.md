# Data origin trace

## Timeline (VERIFIED from files/git unless marked)
| Date | Event | Evidence |
|---|---|---|
| 2026-10-11/13 | User collects real sources: Tea Board annual reports 2014–2024 (PDF), monthly transcription `14-15.xlsx`, CBSL FX workbook | `D:\Final Research\dataset\M1\` |
| 2026-10-13 | Real merged file `M1_Tea_Exports_USD_LKR_Merged_2014_2024.csv` (132 months; label "user transcribed; monthly unverified") | file; its monthly values = current Tea Board table exactly |
| 2026-10-17 16:43 | Synthetic package generated (`m1_synthetic_dataset.zip`): `generate_synthetic_data.py`, seed 20261017; reads the real CSV only for annual totals 2014–2024, FX 2014–2024 and price level; everything else synthetic | zip contents, README, generator source (`approx_mkg` includes 2012: 318, 2013: 317) |
| 2026-10-18 13:06 | `synthetic dataset\M1_combined_monthly_raw.csv` created (merge of the synthetic raw sources) | file (byte-identical to repo raw after LF normalisation) |
| 2026-10-19 | Repo commit `f677a55` adds `ml-service/training/dataset/M1_combined_monthly_raw.csv` | git |
| 2026-10-20/21 | `data_cleaning.py` produces `M1_combined_monthly_cleaned.csv` (`fa77065`); `target_corrections_log.csv` records 12 corrections matching the injected defects; adds `TB_Total_Exports_model_mn_kg` | git, log |
| 2026-10-21 → | All M1 models (v1.0.0–v1.3.0) trained/backtested on that cleaned file | metadata (below) |
Git author of dataset commits: `sasindu2003`. No commit message or doc in the repo mentions synthetic data; existing project reports (`data_validation_report.md`, `model_selection_audit.md`) call provenance "uncertain".

## Source → column mapping (cleaned dataset)
| Column(s) | Origin | Status |
|---|---|---|
| `TB_Total_Exports`, `TB_Total_Exports_model_mn_kg` (all months incl. 2014–2024) | synthetic `tea_board_exports_monthly.csv` → cleaned (typos fixed, blanks filled from components); equals the generator's hidden true series within ≤499 kg (2 kg for 2006+) | VERIFIED synthetic monthly values; annual sums 2014–2024 equal real data |
| `TB_Bulk_Tea`, `TB_Packets`, `TB_Tea_Bags`, `TB_Instant_Tea`, `TB_Green_Tea`, `TB_Export_Value_Rs_Mn` | synthetic (100% equal to synthetic file) | VERIFIED |
| `FX_USD_LKR`, `FX_origin=real_cbsl` 2014–2024 | real (132/132 equal to real CSV) | VERIFIED real |
| `FX_USD_LKR`, `FX_origin=synthetic` 2000–2013 | synthetic | VERIFIED (README/generator) |
| `ONI_*`, `RAIN_*`, `AUC_*`, `CT_*`, `COMP_*`, `CPI_*` | synthetic per README (ONI/RAIN/FX columns verified identical to the synthetic combined file; AUC/CT/CPI/COMP not individually compared, README lists them synthetic) | VERIFIED for ONI/RAIN/FX; INFERRED for the rest (identical combined file) |
Note: earlier work in this branch showed the project's ONI "matches neither NOAA v5 nor v6" – consistent with synthetic ONI.

## M1 v1.3.0 provenance
- Training/backtest data = `ml-service/training/dataset/M1_combined_monthly_cleaned.csv`, column `TB_Total_Exports_model_mn_kg` (`m1_backtest.load_series`). v1.3.0 metadata `cleaned_data_sha256` = `backtest_dataset_sha256` = `216a4d25…fac62c`, identical to the current file (v1.0.0 metadata has the same hash; all versions share one dataset). VERIFIED.
- Therefore the target history, features, backtest actuals, interval calibration and every reported metric of v1.0.0–v1.3.0 are computed on the synthetic monthly series. VERIFIED.
- The dataset hash differences seen in git (`f27dd727…` vs `216a4d25…`) are only CRLF/LF (core.autocrlf=true); content equal.

## Which of my earlier findings this explains
- Monthly mismatch vs Tea Board: the project monthly series is the generator's synthetic allocation scaled to the real annual totals; the Tea Board table (= the user's real CSV) is the real monthly data. Annual equality (2014–2024) is by construction; 2012/2013 = hard-coded 318/317; the "missing" 2017-01/2022-11 are injected blanks (real values exist).
- The v1/v2 driver experiments used the synthetic target; their conclusions concern the synthetic pipeline only.
