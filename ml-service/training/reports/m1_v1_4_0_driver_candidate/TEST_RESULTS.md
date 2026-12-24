# Test results (run 2026-12-25; all executed, none assumed)

New: `tests/test_m1_v1_4_0_drivers.py` – 36 tests (17 unit tests need no artifact; 19 model/API tests use the v1.4.0 artifact), covering: temporal leakage (perturbing post-limit driver values leaves features unchanged), lag/availability rules (FX 1, ONI 2), train/serve parity, missing driver values (NaN, flagged, median-imputed, never invented), optional/invalid API inputs (future month, unknown driver, out-of-range, duplicates, non-driver model → 422), backward compatibility (requests without `driver_values`, unchanged prediction IDs, v1.3.0 responses without driver fields), returned `xgboost_inputs` (12 raw + transformed names/values, groups, lags, scope), M3 what-if (only the XGBoost component changes; scenario values returned with `user_scenario` status; scenario history not mutated), SHAP compatibility (group SHAP sums to total SHAP; weight scaling; scope text), production protection (v1.3.0 artifact sha, pointer still 1.3.0, default registry version 1.3.0).

Full `ml-service/tests` suite (unittest, `discover -s tests`), 149 tests = 113 existing + 36 new:
| Environment | Result |
|---|---|
| `M1_MODEL_VERSION` unset | 149 tests OK |
| `M1_MODEL_VERSION=1.0.0` | 149 tests OK |
| `M1_MODEL_VERSION=1.3.0` | 149 tests OK |
`ml-service/training/tests` (40 tests): with `M1_MODEL_VERSION=1.0.0` **40 OK**; with the real default (1.3.0) **5 fail** (`test_api_serving`: disclaimer, metrics, model info, predict semantics, served components). These five assert v1.0.0 as the served default (e.g. `'1.3.0' != '1.0.0'`, MAE 1.734) and were already stale after the approved v1.3.0 promotion; they are unrelated to this work (not caused by v1.4.0 changes) and were NOT modified (existing tests must stay unchanged). Needs your decision if they should be updated like the earlier 13.
Backend: `tsc --noEmit` clean after the interface additions (the backend has no test script). Frontend not touched.
Dry-run promotion gate `--candidate 1.4.0 --baseline 1.3.0`: 9/9 non-inferiority criteria pass; not promoted.
