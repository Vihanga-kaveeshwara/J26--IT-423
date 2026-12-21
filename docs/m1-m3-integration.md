# M1 → M3 integration contract (Steps 1–4)

Applies to ML service `/api/ml/*` and the Express proxy `/api/demand-forecast/*`. All additions are optional/additive;
existing fields and forecast values are unchanged (guarded by `ml-service/tests/test_m1_baseline.py`).

## Prediction response additions (`POST /api/ml/predict-demand`)
Per prediction: `prediction_id`, `ensemble_weights`, `xgboost_inputs`
(`feature_names`, `raw_feature_values` (8), `transformed_feature_names`/`transformed_feature_values` (13 = 8 + 5 `missing_*` flags),
`preprocessing_version`). Top level: `dataset_cutoff`, `model_artifact_sha256`. Request: optional `model_version`.

## Prediction ID
`pred_` + first 32 hex of SHA-256 over canonical JSON (sorted keys) of: model version, **model artifact SHA-256**,
dataset SHA-256 + cutoff, preprocessing version, ensemble weights, horizon, target month, and the appended/overridden actuals
that can influence the forecast (dated <= forecast origin and differing from stored history). Identical requests → identical IDs.

## Explanation (`POST /api/ml/explain-demand`, proxy `POST /api/demand-forecast/explain`)
Request `{ "prediction_id", "model_version"?, "model_artifact_sha256"? }`. Optional fields are guards (409 on mismatch).
The explanation always loads **the version that produced the prediction** (never the default/latest) and re-verifies the artifact
SHA-256 and that the recomputed prediction equals the stored one; otherwise 409.

Response sections - these have DIFFERENT scopes:
| Field | Scope |
|---|---|
| `weighted_component_contributions` | Exact split of the ensemble: forecast = Σ weight × component. **Not** feature-level SHAP. |
| `components.xgboost` | TreeSHAP on the 13 transformed inputs; explains **only** the XGBoost component. `base + Σ shap = xgboost forecast` (tol 1e-3, float32). |
| `components.seasonal_mean_3yr` | Exact arithmetic terms (same month 12/24/36 months before target). |
| `components.ets` | Refit at the origin; `level + 12·trend + seasonal` reconstructs the forecast (tol 1e-6). If it ever fails, status becomes descriptive-only. Not feature importance. |

Errors: 404 unknown/expired ID (re-run predict with the original request; same ID is regenerated) · 409 version/artifact mismatch ·
422 malformed ID · proxy: 400 for malformed ID/version/sha before reaching the ML service.

## Storage limits
Records live in a bounded in-memory LRU (default 1000, env `M1_PREDICTION_STORE_SIZE`). They **do not survive a service restart** and
the store is **per process - not shared across workers/instances** (run one worker, or use sticky routing, or accept 404 + re-predict).

## Versioned artifacts
`trained_models/m1_demand_forecast_v<MAJOR>_<MINOR>_<PATCH>.joblib` + `_metadata.json` (the frozen baseline keeps `m1_demand_forecast_v1.*`).
`train_champion_model()` defaults to the next minor version and raises `FileExistsError` rather than overwrite. Metadata records
`artifact_sha256`, `cleaned_data_sha256`, `interval_source_sha256`. Default served version: env `M1_MODEL_VERSION`, else `1.0.0`.
Backtest metrics inside new-version metadata are inherited, not recomputed (flagged by `backtest_metrics_note`).
