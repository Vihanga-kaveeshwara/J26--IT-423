# M1 v1.4.0 driver-aware candidate – deliverables index (EXPERIMENTAL, not promoted; v1.3.0 remains production)

| # | Deliverable | Location (under `ml-service/`) |
|---|---|---|
| 1 | Candidate implementation | `training/m1_drivers.py` (new), `training/m1_driver_backtest.py` (new), `training/m1_train_drivers.py` (new), `training/m1_paired_stats.py` (new); branch-guarded additions in `training/m1_train.py` (`predict_direct_12m`), `training/m1_explain.py` (`group_shap`), `app/services/m1_registry.py`, `app/routers/m1_demand.py`; artifact `trained_models/m1_demand_forecast_v1_4_0.joblib` + `_metadata.json`; backtest `training/reports/backtest/m1_demand_forecast_v1_4_0/` |
| 2 | Data provenance and driver availability | `DRIVER_PROVENANCE_AND_AVAILABILITY.md` |
| 3 | Feature engineering documentation | `FEATURE_ENGINEERING.md` |
| 4 | Backtest comparison vs v1.3.0 | `BACKTEST_COMPARISON.md`, `backtest_metrics_all_arms.csv`, `paired_analysis.json` (script `training/m1_driver_candidate_report.py`) |
| 5 | Updated API contract | `API_CONTRACT_v1_4_0.md` |
| 6 | M3 integration test results | `TEST_RESULTS.md` (tests in `tests/test_m1_v1_4_0_drivers.py`) |
| 7 | 2025–2026 data acquisition plan | `DATA_ACQUISITION_PLAN_2025_2026.md` |
| 8 | Remaining limitations | `REMAINING_LIMITATIONS.md` |
