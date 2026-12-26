# Source discrepancy report

All numbers come from `validate_dataset.py` (`validation_results.json`) and the CSVs in `reports/`.

## 1. Exports: Tea Board vs Forbes & Walker (130 overlapping months, 2016-01..2026-10)
- Definitions differ: F&W "TOTAL" = Tea Board **exports + re-exports** (= "Grand Total (Without RTD)"). Tea Board `TEA_EXPORT_QTY_KG` is own-origin exports only (mean 5 percent lower than F&W total).
- Like-for-like (Tea Board exports + published re-exports vs F&W total, 108 months where both exist): mean absolute difference 0.021 percent, median 0.000 percent, max 1.37 percent (2022-02), correlation 0.99993. 2021-08 differs 0.57 percent. Agreement is exact to within 0.001 percent in most months (median difference 0.000 percent), so the two are **not independent**: F&W republishes Customs/Tea Board figures. Agreement therefore verifies transcription, not accuracy of the underlying Customs data.
- 2016-11: F&W prints "20,473.408" (decimal point for thousands separator, i.e. 20,473,408); Tea Board 20,473,527.84. Source typo, not used.
- F&W 2015 export row has 10 numbers instead of 12 and the 2016 price row 11 instead of 13; positional alignment cannot be proven, so those rows were **rejected**, not guessed.
- Tea Board Reexport query returns the Export table in 2022-08 (and is empty/absent in 21 other months: 2016-08, 10, 11; 2017-06, 07; 2018-12; 2019-08, 09; 2020-02, 04, 12; 2021-01, 12; 2022-04, 06; 2023-11, 12; 2024-01..03; 2026-01). `TEA_REEXPORT_QTY_KG` is blank there, never derived.

## 2. Tea Board internal consistency
- Published total vs sum of category sub-totals: exact in all months where all three sub-totals exist, except 2020-08 (10 kg). Package-row sum vs published total differs in 7 months (2015-07 35,386 kg, 2022-09 72,637 kg (a row missing from the printed table), 2020-08/09, 2022-07, 2024-09, 2025-01 small).
- 2025-03, 04, 05: total row blank; target = sum of the published package rows (labelled `derived_...`). For 2025-03 the F&W total (23,433,044) equals the Tea Board's published grand total (23,433,044.46); the derived export total itself has no independent check.
- The tables are monthly, not cumulative: no calendar year increases monotonically Jan to Dec (0 of 12 years).
- The Tea Board publishes no preliminary/final flag; values were queried 2026-12-26 and may be revised later.

## 3. Exchange rate (155 months)
CBSL monthly average vs Fed G.5 (FRED): mean absolute difference 0.19 percent (0.47 LKR), median 0.07 percent, max 1.43 percent (2021-05), correlation 0.99995. Both are monthly averages but sources/definitions differ (official CBSL series vs Fed's compilation of market rates), so CBSL is primary and G.5 only a check. End-of-month rates are a different definition and are stored separately.

## 4. Tea auction price
- World Bank Colombo (USD/kg) x CBSL FX vs Tea Board unweighted sub-district mean (LKR/kg), 154 months: correlation 0.997, Tea Board is on average 6.6 percent lower (ratio 0.94, range 0.86-1.18). Different definitions (all-tea Colombo auction vs unweighted sub-district prices), so only the level and co-movement are consistent.
- Forbes & Walker national average (LKR/kg) vs World Bank x FX, 130 months: median absolute difference 1.0 percent, correlation 0.998, **but 2023-07 differs 27.7 percent** (F&W 1,011 LKR vs 792 LKR from WB 2.48 USD/kg; neighbours are 3.2-3.6 USD/kg and the Tea Board sub-district mean is 932). The World Bank 2023-07 value looks anomalous; it was **not corrected**.
- The Tea Board "COLOMBO" sub-district row (33,000 in 2024-06) is a non-comparable placeholder and is excluded.
- World Bank "Tea, avg 3 auctions" is an international reference and is stored under a different name.

## 5. ONI vs RONI (154 months)
Different definitions: mean absolute difference 0.38 deg C, max 0.76 deg C, correlation 0.986. Not an error, a methodological choice (ONI selected).

## 6. Earlier project dataset vs real target
Annual totals of the project dataset equal the Tea Board annual totals for 2014-2016, 2018-2021, 2023, 2024 (2017 and 2022 have 11 months in the project file); the project's **monthly allocation is synthetic** (see the forensic reports), so monthly values in the old dataset do not match the real monthly series produced here.
