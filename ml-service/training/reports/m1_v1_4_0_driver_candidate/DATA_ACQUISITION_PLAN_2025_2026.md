# 2025–2026 data gap – acquisition plan (Task 6). No 2025–2026 observation was generated.

The project dataset ends 2024-12; the candidate bundle's driver history extends to the latest REAL values I retrieved on 2026-12-24 (G.5 to 2026-11, ONI to the latest centred month) – these are real observations, stored with hashes.

## Export actuals
| Source | What | Delay | Notes |
|---|---|---|---|
| Sri Lanka Tea Board, "Tea Statistics > Export" monthly tables (public AJAX form on srilankateaboard.lk) | monthly export quantity/value by category; "Total Exports (Without RTD)" | ≈ 1 month (data to 2026-10 retrieved 2026-12-24) | 22 months 2025-01…2026-10 retrieved earlier; 2025-03/04/05 total row blank (Grand Total exists); no preliminary/final flag |
| Tea Board monthly PDFs ("Tea Exports Volume") | same | ≈ 1–2 months | Aug-2021 → Oct-2023 only |
| Forbes & Walker annual/monthly summaries; Tea Exporters' Association | headline (Grand Total ≈ 8% above Total Exports) | month-end + weeks | different definition |
| Customs/Comtrade (HS 0902) | exports by destination | 1–3 months | not the Tea Board series |
**Critical caveat:** the project's historical monthly series is synthetic and does NOT equal the Tea Board series (0 of 130 months equal). Appending real 2025–2026 actuals to the synthetic history (via `recent_monthly_totals`) would splice two different series. Recommendation: rebuild the target from the verified Tea Board monthly table (real CSV 2014–2024 = Tea Board, 132/132) BEFORE appending real actuals – needs your approval; not done here.

## Driver values
| Driver | Source | Delay | Status |
|---|---|---|---|
| FX | Federal Reserve G.5 monthly release (also CBSL monthly average) | first days of next month | available to 2026-11 |
| ONI | NOAA CPC `oni.ascii.txt` | ~5th of month+2 (revisions up to 2 months) | available |
| Rainfall | NASA POWER monthly API (MERRA-2, `PRECTOTCORR`, fill −999) | days after month end | candidate for a future arm |
| Auction | broker weekly reports (e.g., Forbes & Walker, Asia Siyaka) | weekly | needs licensing/validation |
| Buyer demand | UN Comtrade importer-reported imports; national statistics | 1–3+ months, gaps | not usable as-is |

## System behaviour when data are unavailable (implemented)
- Target months beyond data end + 12 months: 422 (unchanged behaviour).
- Missing actuals: no forecast origin → 422; existing guards for appended actuals remain.
- Missing driver value at an origin: median imputation with explicit `unavailable_defaulted_to_training_median` status and a warning; never invented. User scenario values accepted only for months ≤ origin − lag.
- Drivers newer than the stored history cannot be used until the bundle's `driver_history` is refreshed by a new versioned artifact (no silent runtime downloads).
