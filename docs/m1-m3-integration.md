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

## Experimental driver what-if path (v1.4.0 candidate; NOT production)

Production default remains **v1.3.0** (`ml-service/trained_models/default_version.json`). v1.4.0 (FX + ONI driver-aware XGBoost)
is an un-promoted experimental candidate: in the backtest it did **not** outperform v1.3.0 (MAE 1.729 vs 1.701), and the
monthly target is synthetic, so its outputs are for testing driver plumbing only, not real-market forecasts.

Express proxy (`/api/demand-forecast`), all additions are optional and backward compatible:

| Endpoint | Change |
|---|---|
| `GET /` | optional `?model_version=x.y.z`; omitted => unchanged (served default, payload to M1 identical to before) |
| `POST /predict` | body `{target_months[] \| from,to, model_version?, driver_values?[{driver: fx_usd_lkr\|oni_anomaly, month: YYYY-MM, value}]}`; shape errors => 400, M1 validation errors (future month, out of range, non-driver model) => 422 passed through |
| `GET /model`, `GET /metrics` | optional `?model_version=` |
| `POST /explain` | unchanged request; response for driver-aware versions adds `components.xgboost.group_shap`, `feature_groups`, `feature_lags`, `driver_inputs` |

`driver_values` month limits: usable iff month <= forecast origin (target - 12) - lag (FX lag 1, ONI lag 2). Each forecast's
`driver_inputs[]` reports the value actually used and its `status`: `historical`, `user_scenario`, or
`unavailable_defaulted_to_training_median`. Group SHAP explains the **XGBoost component only** (weight 1/3 of the ensemble),
and is an association learned from a synthetic target, not a causal or full-ensemble explanation.

Reference UI: `/demand-forecast/driver-what-if` (`frontend/src/pages/DriverWhatIfPage.tsx`). No separate M3 frontend exists in this repo;
M3 can call the same proxy endpoints. Explicit-version requests use a 30 s proxy timeout (each forecast takes ~5 s).
