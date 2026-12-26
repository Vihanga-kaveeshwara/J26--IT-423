# Observation provenance report

Mechanism: `processed/observation_provenance.csv` (1,069 rows, one per variable x month, 2011-08..2026-11) produced by `scripts/build_provenance.py`; summary in `processed/provenance_summary.csv`. Original source files in `raw/` and original processed files are untouched. The candidate dataset reads only observations with `usable_in_candidate = True` from this table.

Columns: `variable, month, value` (always the source/aggregated value, never edited), `provenance_class`, `usable_in_candidate`, `exclusion_reason`, `source_ref`, `method`, `corroboration`, `flags`, `provider_modelled`.

Classes: ORIGINAL (value exactly as published) - DERIVED (computed by us from published components/pixels) - MANUALLY_TRANSCRIBED (a person copied it from a document; requires source document and page in `processed/provenance_manual_overrides.csv`, currently empty) - ESTIMATED (imputed/estimated by us) - UNAVAILABLE.

## Counts (from `provenance_summary.csv`)
| Variable | ORIGINAL | DERIVED | MANUALLY_TRANSCRIBED | ESTIMATED | UNAVAILABLE | excluded from candidate |
|---|---:|---:|---:|---:|---:|---|
| TEA_EXPORT_QTY_KG (2011-08..2026-10) | 180 | 3 (2025-03..05) | 0 | 0 | 1 (2026-11 not yet published) | none |
| USD_LKR (CBSL) | 184 | 0 | 0 | 0 | 0 | none |
| ONI | 183 | 0 | 0 | 0 | 1 (2026-11) | none |
| RAINFALL_MM (2012-01..2026-11) | 0 | 179 | 0 | 0 | 0 | none (all pixel means of the CHIRPS FINAL product; `provider_modelled=True`) |
| TEA_AUCTION_PRICE_USD | 184 | 0 | 0 | 0 | 0 | 1 (2023-07, suspect, value kept in the table, masked in the candidate) |
| TEA_AUCTION_PRICE_LKR_FW (2014-01..2026-10) | 140 | 0 | 0 | 0 | 14 | all (variable not used) |

- **No value is ESTIMATED or MANUALLY_TRANSCRIBED.** PDF values were read by code, not by hand. CHIRPS rainfall is a satellite-station estimate made by the data provider; we label it `provider_modelled` and DERIVED (our spatial aggregation), not ESTIMATED.
- **Derived target months (2025-03..05):** Tea Board left the total row blank; value = sum of published package rows; corroborated by the grand-total identity (see ERRATA #1). They feed the lagged target features of rows 2026-09 and 2026-10 only (3-month lag) and are flagged in `n_derived_target_inputs`; rows 2026-06..08 would also be affected with a zero lag.
- **Suspect observation:** WB 2023-07 (2.48 USD/kg). Neighbours 3.23 (06) and 3.58 (08), Forbes & Walker national average 1,011 LKR/kg (implies about 3.17 USD/kg), Tea Board sub-district mean 932 LKR/kg. Affects candidate rows 2024-08 (`price_usd_latest`, `price_usd_logchg_3m`) and 2024-11 (`price_usd_logchg_3m`).
- **Corroboration column:** per-month check performed where possible (F&W vs Tea Board for exports; Fed G.5 vs CBSL for FX). ONI and rainfall have none.
- Known provenance limits: no revision history/vintages exist for any source, so each value is "as currently published" (retrieved 2026-12-26), not "as known at the time".
