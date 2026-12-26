# Missing-data report

No value was interpolated, imputed, averaged-in or filled. Empty cells mean "not available from the source".

| Variable | Missing in merged file | Reason | Treatment | Effect on interpretation |
|---|---:|---|---|---|
| TEA_EXPORT_QTY_KG | 0 of 154 | 3 months (2025-03..05) had a blank Tea Board total row | derived as the sum of the published package-level rows (labelled `derived_...`, not imputed) | small risk: derived totals are not independently confirmed; use `target_basis` to drop or flag them in sensitivity runs |
| TEA_REEXPORT_QTY_KG (not merged) | 22 of 154 | Tea Board table absent/empty/duplicated | left blank | none, variable not used |
| USD_LKR, ONI, RONI, RAINFALL_MM, TEA_AUCTION_PRICE_USD, TEA_PRICE_SUBDISTRICT_MEAN_LKR | 0 | - | - | - |
| TEA_AUCTION_PRICE_LKR_FW | 24 of 154 | 2014 (no F&W summary published), 2016 (price row has 11 numbers, alignment unprovable) | left blank | variable unusable as a full-period feature; WB USD price or Tea Board sub-district mean cover all months |
| Buyer demand | see coverage table | API rate limit; several importers do not report monthly | left blank | excluded from merged dataset |
| FW_EXPORT_TOTAL_KG (verification only) | 2014-2015 | 2015 row has 10 numbers, 2014 PDF not published | left blank | none |

2026-11 exists for FX, WB price and rainfall but the Tea Board target ends 2026-10, so the common window stops at 2026-10.
