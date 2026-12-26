# Diagnosis folder (read-only investigation)

Reports: `MODEL_DIAGNOSIS.md`, `OVER_FORECASTING_ANALYSIS.md`, `STRUCTURAL_BREAK_ANALYSIS.md`, `DRIVER_LEVEL_ANALYSIS.md`, `VALIDATION_METHODOLOGY_REVIEW.md`, `IMPROVEMENT_PROPOSALS.md`.
Scripts (`scripts/`): `dcommon.py`, `d01_overforecast.py`, `d02_features_drivers.py`, `d03_structural_validation.py`. Run in this order with the project venv; they read existing outputs/datasets and write only into this folder. No forecasting model is fitted (only saved predictions, design-matrix SVDs, correlations and break tests).
Outputs: `csv/` (diagnostic tables, `d0*_results.json`), `charts/` (8 PNG).
Random seed for the bootstrap/block-permutation steps: 20261226.
