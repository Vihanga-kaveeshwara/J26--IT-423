# Updated candidate API contract – `POST /api/ml/predict-demand` (v1.4.0 candidate; additive, backward compatible)

Selecting the candidate requires `"model_version": "1.4.0"`; the served default stays **1.3.0** (pointer unchanged).

## Request (new optional field)
```json
{
  "target_months": ["2025-07"],
  "model_version": "1.4.0",
  "driver_values": [ {"driver": "fx_usd_lkr", "month": "2024-06", "value": 450.0},
                     {"driver": "oni_anomaly", "month": "2024-05", "value": 1.2} ]
}
```
| Field | Rules |
|---|---|
| `driver` | `fx_usd_lkr` (LKR per USD, monthly average, plausible 20–2000) or `oni_anomaly` (°C, −4…4); others → 422 |
| `month` | `YYYY-MM`; must be ≤ forecast origin (target − 12) − publication lag (FX 1, ONI 2). A later month → **422 "Future driver values are not accepted"** (never silently used or dropped) |
| duplicates | duplicate (driver, month) → 422 |
| model without drivers (e.g. 1.3.0, 1.0.0) | `driver_values` → 422 "does not use external drivers" |
| omitted / empty | identical behaviour and identical `prediction_id`s as before |
| entry not read by any feature of that target | accepted, no effect, response `warnings` says so |

## Response (all additive, only for driver-aware versions)
- `predictions[].xgboost_inputs`: `feature_names` (12), `raw_feature_values`, `transformed_feature_names`, `transformed_feature_values`, `preprocessing_version` (`median-imputer-add-indicator/3`) **plus** `feature_groups` (`target_history` | `calendar` | `driver:<name>`), `feature_lags`, `explanation_scope`.
- `predictions[].driver_inputs[]`: per driver feature `{feature, driver, value, status, availability_limit_month, source_values[{month, value, status}]}`. `status` ∈ `historical` | `user_scenario` | `unavailable_defaulted_to_training_median`. These are the actual values used by the model.
- `warnings[]`: one entry per driver feature that had to be defaulted ("training median used. No driver value was invented").
- `prediction_id` includes the what-if values (only when given), so scenarios have distinct IDs; v1.3.0/no-driver IDs are unchanged.
- v1.3.0 responses contain no new keys except `driver_inputs: null` (Pydantic optional field; additive).

## `POST /api/ml/explain-demand` (driver-aware predictions)
Recomputes with the stored what-if values. `components.xgboost` gains `feature_groups`, `feature_lags`, `driver_inputs` and `group_shap`:
`xgboost_group_shap_mn_kg` (sum of TreeSHAP by group; missing-indicator columns follow their feature), `xgboost_weight_in_ensemble` (1/3) and `ensemble_scaled_mn_kg` (= weight × group SHAP).

**Scope statement (also in the payload):** SHAP/TreeSHAP explains the **XGBoost component only**. The ensemble is the equal-weight mean of seasonal mean, ETS and XGBoost; only the XGBoost term depends on the drivers, so `ensemble_scaled_mn_kg` is the exact contribution of that group to the ensemble forecast relative to the XGBoost base value – it is not a SHAP decomposition of the whole ensemble, and driver-level statements about the ensemble must not be made from SHAP alone.

## M3 / FR11 what-if usage
1. Call predict-demand for the baseline and for each scenario (same target months, different `driver_values`).
2. Read `driver_inputs`/`xgboost_inputs` to show exactly which driver values (historical vs scenario) were used.
3. Call explain-demand for each `prediction_id` for group-level (driver vs target-history) attribution.
Only past-or-available driver months can be changed; "what if FX is X next quarter" for months after the availability limit is rejected by design (direct forecasting reads the drivers as of the origin).

## Express proxy / TypeScript
`backend/src/services/m1DemandService.ts` interfaces extended (optional fields, `DriverFeatureInfo`, `DriverValueInput`); `GET /api/demand-forecast` still calls the production default without `model_version`/`driver_values` (not changed; passing them through the proxy is a follow-up). `tsc` clean.
