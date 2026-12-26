# Pre-training audit (M1 real-data candidate) - 2026-12-26

Scope: review of phase-1 outputs against raw sources, investigation of the six flagged issues, and construction of a leakage-checked experimental dataset. No model was trained or promoted. Production pointer and phase-1 files were not modified.

## 1. Verified (checks actually run)
1. Merged dataset vs each processed source (target, FX, ONI, rainfall), 154 months: 0 mismatches.
2. Tea Board export totals re-parsed from raw JSON with an independent regex: equal to processed values for all published months; only 2025-03/04/05 have a blank total row.
3. New parser (v2) reproduces all 154 phase-1 target values exactly and extends to 2011-08 (183 months).
4. Grand-total identity (exports + re-exports = grand total) holds within 1 kg for 126 of 127 months checked (2020-08: 10 kg).
5. F&W vs Tea Board totals (127 months): median diff 0.000 percent, max 1.371 percent (2022-02).
6. ONI raw spot-check (two rows) matches processed.
7. Leakage: poison test on 154 rows x all features: 0 failures (lag 3 and lag 6); negative control fails as it should; independent recomputation of 7 selected rows: 0 mismatches.
8. Publication lag of the Tea Board target measured on 26 monthly PDFs; CHIRPS final vs preliminary compared for 22 months.

## 2. Issues investigated
| Issue | Finding | Action |
|---|---|---|
| Target 2025-03..05 derived from package rows | Sum of published package rows; reproduces Tea Board/F&W grand totals when re-exports are added (<= 0.6 kg) | Kept; class DERIVED; flagged in `n_derived_target_inputs` |
| World Bank tea price 2023-07 (2.48 USD/kg) | Neighbours 3.23/3.58; F&W implies ~3.17; Tea Board sub-district mean is continuous; WB average-of-3 is consistent with the Colombo value, so the cause is unknown | Original kept; excluded from candidate (NaN) |
| F&W export 2016-11 | Malformed token `20,473.408`; Tea Board total 20,473,527.84 kg | Source typo; target unaffected; not used |
| Missing F&W LKR price | 14 months (2014 not published, 2016-05/06 N/A); 140 available (corrects 130) | F&W price not used in any config |
| Preliminary CHIRPS | Data used are FINAL; prelim differs by 18 percent mean | Final only, lag 1 |
| Feature availability at origin | Lags set per source with evidence | See FEATURE_AVAILABILITY_REPORT |

## 3. Corrected
See ERRATA_AND_CORRECTIONS.md (8 items), notably: the "no independent check" claim for the derived target, the F&W 2016 price row (10 more months), the mislabelled 2015 F&W file (contains 2025 data), the re-export parser, and the invalid `possibly_preliminary` heuristic. Old reports were not edited; they should be read together with the errata.

## 4. Remaining uncertainty
- Target publication lag of 3 months is inferred from 26 months of PDF upload dates (2021-08..2023-10); earlier years and true release of table data unknown. No vintages exist for any source, so real-time revisions cannot be assessed.
- The three derived target months are corroborated by Tea Board/F&W totals that share the same Customs origin, so this is consistency, not independent proof. They feed only rows 2026-09/10 (lag 3).
- 2023-07 WB price: cause undetermined (suspect, not proven wrong).
- CHIRPS tea-district mean (592 pixels in 9 districts) is a gridded satellite-station product, not estate-level rain.
- Rows before 2018 have fewer seasonal terms; 2020 and 2022 are regime breaks; only 154 rows and strongly autocorrelated targets.
- FRED cross-check for FX used a 2026-12-24 copy (FRED unreachable on 12-26). RONI was not analysed further.
- The F&W/Comtrade buyer-demand data are excluded; their absence may omit a real driver.
- I did not run any model, so I make no claim about predictive value; in-sample correlations of exogenous features with the target are weak (|r| < 0.2).

## 5. Readiness
**Ready for experimental training only** (rolling-origin comparisons of Baseline vs A/B/C, targeted at diagnosing whether FX/ONI/rain/price add skill). Not ready for promotion: no model evidence exists, the production default stays v1.3.0, and the lag and vintage assumptions above should be revisited before any production use.
