# v1.4.0 candidate – driver data audit: provenance, quality, availability, leakage (Task 1)

Context (VERIFIED, see `../target_dataset_forensic_investigation/FINAL_DATA_ORIGIN_VERDICT.md`): the project dataset's monthly target and all columns except FX 2014–2024 are synthetic. Therefore every project driver column is audited for what it is, and the candidate takes external drivers only from independent, verifiable sources.

| Driver | Project column(s) – actual origin | Independent source used by v1.4.0 | In candidate? |
|---|---|---|---|
| LKR/USD | `FX_USD_LKR`: 132 months `real_cbsl` (2014–2024, equals user's CBSL file, 132/132), 168 months synthetic (2000–2013) | **Federal Reserve G.5 (FRED EXSLUS)**, whole history 2000-01→2026-11, one consistent source; verified against federalreserve.gov (6/6 values; monthly average of daily noon NY buying rates) | **Yes** (`fx_usd_lkr`) |
| ENSO/ONI | `ONI_season/total/anom`: synthetic (matches neither NOAA v5 nor v6; identical to synthetic combined file) | **NOAA CPC `oni.ascii.txt`** (ERSSTv6), 2000-01→latest centred month, sha256 recorded | **Yes** (`oni_anomaly`) |
| Rainfall | `RAIN_*` (3 stations): synthetic; cleaned file still has `-999` sentinels (5/1/3), unit `cm` rows (3/5/10), unharmonised values up to 3,247 | NASA POWER (MERRA-2 reanalysis, 3 grid points) exists as a separate experimental dataset, but it is gridded reanalysis not station rainfall, and the project columns cannot be mapped to it | **No** – safest alternative: keep POWER rainfall as a future experimental arm |
| Colombo auction price | `AUC_*`: synthetic; mixed USD/LKR rows (`AUC_n_rows_price_in_USD` > 0 in some months), price means 155–2,505, 1–2 NaN months | None verified (weekly broker reports exist; not collected/validated) | **No** – cannot be forced in; needs a licensed/verified weekly series and currency normalisation |
| Buyer-country demand | `CT_kg_<country>` and `CT_World_*`: Sri Lankan **exports to** destinations (synthetic Comtrade-like), 7 rows in tonnes; **not** buyer demand; also mechanically correlated with the target | UN Comtrade importer-reported monthly imports (HS 0902) – earlier validation found no monthly importer-side data for Russia, Iran, Iraq, UAE | **No** – no valid independent buyer-demand dataset; export volumes are NOT substituted |

## Missing / suspicious values (project columns, computed on the cleaned dataset)
FX: 0 NaN. ONI: 0 NaN (but synthetic). RAIN: NaN 13/13/8, `-999` 5/1/3, cm-unit rows 3/5/10. AUC: 1–2 NaN per price column. CT: unit `t` in 7 rows. Candidate sources: G.5 and ONI series have no gaps (asserted in code).

## Publication/availability delay and latest value at each forecast origin t
| Driver | Lag used | Rule | Example origin 2024-12 (target 2025-12) |
|---|---|---|---|
| fx_usd_lkr | 1 month | month m usable iff m ≤ t−1 (G.5 monthly average published in the first days of m+1) | latest FX = 2024-11 |
| oni_anomaly | 2 months | centred month m usable iff m ≤ t−2 (CPC updates around the 5th of m+2; values revised up to 2 months later → stored vintage retrieved 2026-12-24) | latest ONI = 2024-10 |
| rainfall (not used) | would be 1 month | – | – |
| auction (not used) | weekly, aggregated monthly → 1 month | – | – |
| buyer demand (not used) | importer reporting 1–3+ months | – | – |

## Leakage assessment
- Driver features read only values dated ≤ origin − lag (asserted in `driver_feature_row`; unit-tested by perturbing post-limit values).
- Vintage caveat (UNKNOWN residual leakage): G.5 and ONI are stored as final/current vintages, not as first-release vintages. ONI values can be revised by up to 2 months after first publication; the 2-month lag is chosen so revised values are used. G.5 values are not revised materially.
- The synthetic target was generated with FX/ONI/rainfall/auction effects *by construction* (README); a driver-aware model can look good on it for reasons unrelated to the real market. This is why gains are interpreted only through paired, placebo-controlled tests.
- CT_kg_* are components of the synthetic export total's mechanics → using them as "demand" would be a target-proxy leak. Not used.
