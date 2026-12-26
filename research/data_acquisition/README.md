# M1 real-data acquisition (research/data_acquisition)

Created 2026-12-26. Separate from production: no existing dataset, model, fixture, pointer or test was modified.

**Primary output:** `processed/m1_real_data_merged.csv` - 154 monthly rows (2014-01..2026-10), columns `TEA_EXPORT_QTY_KG, USD_LKR, ONI, RONI, RAINFALL_MM, TEA_AUCTION_PRICE_USD, TEA_AUCTION_PRICE_LKR_FW (130 of 154), TEA_PRICE_SUBDISTRICT_MEAN_LKR`. Empty cell = not available (never filled). Buyer demand is **not** merged (incomplete).

Start with `reports/MODELING_READINESS_REPORT.md`, then `DATA_SOURCE_AUDIT.md`, `SOURCE_DISCREPANCY_REPORT.md`, `DATA_VERIFICATION_REPORT.md`, `DATA_QUALITY_REPORT.md`, `MISSING_DATA_REPORT.md`. `data_dictionary.csv` gives definitions and per-variable status; `source_manifest.csv` lists URLs, retrieval times and hashes; `raw/SHA256SUMS.txt` hashes every raw file.

Reproduce: `python scripts/download_data.py` (stdlib only; FRED may time out; Comtrade is slow, add `--skip-comtrade`), then `python scripts/run_pipeline.py` using an interpreter with `pypdf` for the Forbes & Walker step (e.g. `ml-service/.venv`). Rebuilding the processed files from `raw/` is deterministic (merged file hash identical on rebuild) except `process_rainfall.py`, which re-reads CHIRPS over HTTP, and `process_buyer_demand.py`, which reads the Comtrade cache. `validate_dataset.py` writes `reports/validation_results.json` and exits 1 on a hard failure. No API keys are used or stored.

Status vocabulary: VERIFIED_REAL, REAL_BUT_PARTIALLY_VERIFIED, MANUALLY_TRANSCRIBED, ESTIMATED, SYNTHETIC, UNAVAILABLE. No SYNTHETIC, ESTIMATED or MANUALLY_TRANSCRIBED data are included.
