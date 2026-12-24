# M1 v1.4.0 – proposed feature specification (PROPOSAL, nothing implemented or trained)

Status: for your review. Uses only drivers that passed validation in Phase 2. Specs below would be versioned as `origin_features/3` + `driver_spec/1`. v1.3.0 stays the production default; v1.0.0–v1.3.0 artifacts are untouched; ETS and the seasonal mean stay target-only; ensemble weights stay 1/3 each; only the XGBoost component gains driver inputs.

## 1. Validated driver set

| Driver | Source file (candidate dataset `m1_v1_4_0_drivers/v1`) | Lag L | Eligible rows | Role |
|---|---|---|---|---|
| FX LKR/USD (project real segment) | `fx_project_real_2014_2024.csv` | 1 | 2014-01 → 2024-12 only | Primary |
| ONI (NOAA CPC, ERSSTv6-based) | `oni_noaa_cpc_2000_2026.csv` | 2 | 2000-01 → 2026-10 | Primary |
| Rainfall (NASA POWER, 3 points) | `rainfall_nasa_power_2000_2026.csv` | 1 | 2000-01 → 2026-11 | Optional arm (separately labelled; never combined with the station data) |

Not used: auction prices, buyer-country demand (`CT_*`, `GDP_*`, `INF_*`), the project's old ONI column, the project's rainfall station columns, synthetic FX, G.5 FX (only if you approve it as a separate arm).

Rule for every feature: let `t` = origin month (last observed target month) and `a = t − L`. Only observations dated ≤ `a` may enter. A value that is NaN, a fill value, or from a non-eligible row is NaN. Nothing is interpolated, forward-filled or back-filled. No value from a month after `a` is ever read, in training or in serving.

## 2. Features (all computed by one shared function used for training frames and serving)

| Feature | Definition at origin `t` | Notes |
|---|---|---|
| `fx_logchg_3m` | ln(FX[a] / FX[a−3]), a = t−1 | First non-NaN origin: 2014-05 |
| `fx_logchg_12m` | ln(FX[a] / FX[a−12]), a = t−1 | First non-NaN origin: 2015-02 |
| `oni_latest` | ONI anomaly of centred month t−2 | °C |
| `oni_chg_3m` | ONI[t−2] − ONI[t−5] | °C |
| `rain_3m_anom` (optional arm) | (sum of POWER mm/month over t−3..t−1, mean of the 3 points) minus the same-calendar-window climatology computed from months ≤ t−1 only (expanding, ≥ 5 prior years else NaN) | mm |
| `rain_6m_anom` (optional arm) | same with a 6-month window | mm |

The existing eight target-history features are unchanged (same definitions as `origin_features/2`). Levels of FX are deliberately not used: the series has structural breaks (2022 float) and trends, which makes level features spurious.

## 3. Missing-data handling and training windows

* The existing pipeline (median imputer fitted on the training fold + missing indicators) is reused; indicator columns are added for every driver feature.
* FX features are NaN before 2014/2015 because only real data may be used. To avoid the model learning "indicator = pre-2014 era", the backtest compares three arms on the same 152 origins: **A** all rows with NaN/indicators; **B** drivers only where available with training restricted to rows where FX is present (origins ≥ 2015-02); **C** target-only (reproduces v1.3.0 exactly, as a control).
* The median imputer is fitted per training window inside the backtest, never on the full sample.

## 4. Training / serving identity

* One function `driver_features(origin, driver_history, spec) -> dict` used by `build_training_frame` and by prediction; unit tests assert byte-identical feature rows for the same origin from both paths and that perturbing any value dated after the availability cutoff leaves features and forecasts unchanged (leakage canary).
* The bundle stores the driver history used (hash), the availability rule per driver, and `driver_spec/1`; the prediction ID hashes the effective driver inputs; the model version, driver dataset version (`m1_v1_4_0_drivers/v1`) and artifact SHA are returned in the response.

## 5. Forecast semantics (the 12-month question)

1. **Historical observations at the origin:** the only driver input to the headline forecast.
2. **Future values supplied through an explicit scenario:** not part of the headline forecast. A scenario means "the readings available at the origin had been different" (overrides to the last available driver values); it is computed through the same serving path, clearly marked, and never stored as the baseline forecast. A scenario endpoint was not approved earlier and is **not** proposed for implementation without a new approval.
3. **Genuinely unknown future values:** never supplied, imputed or assumed.

## 6. Proposed API contract (additive; nothing changes for existing versions)

* Request: optional `driver_observations: [{driver: "fx_usd_lkr"|"oni"|"rainfall_power", month: "YYYY-MM", value, unit, source, published_at?}]`, accepted only for models whose spec lists that driver. Months after `t − L` are rejected (422); duplicates, wrong units and fill values (`-999`) are rejected; a month that already exists in the stored history is rejected unless an explicit override flag is set (same rule as `recent_monthly_totals`). Sending driver fields to v1.0.0–v1.3.0 returns an explicit 422 rather than being ignored.
* Response: `driver_inputs_used` (per driver: month used, value, lag, origin of value = stored/supplied/missing), `drivers_missing`, and a warning when drivers are unavailable; driver-level explanation fields (below). Missing drivers are never fabricated.

## 7. Explanation design

* TreeSHAP stays on the transformed XGBoost inputs; values are summed into groups (target history, FX, ONI, rainfall) including their missing-indicator columns, preserving additivity (group sums + base = XGBoost prediction). In ensemble units each group is multiplied by 1/3. ETS and seasonal-mean components keep their existing exact explanations.
* What-if (if approved later): re-predict with overridden origin driver values, report per-component and ensemble deltas (only XGBoost moves), clearly labelled as scenario output.

## 8. Target for 2025–2026 (decision required before any training)

* Training target through 2024-12: the project series (`TB_Total_Exports_model_mn_kg`), unchanged.
* The Tea Board publishes "Total Exports (Without RTD)" for 2025-01 → 2026-10 (19 months have a total; 2025-03/04/05 totals are blank; 2026-11/12 do not exist). Its monthly values do **not** reproduce the project's monthly series although annual totals do (see report v2 §2.6), and the press headline uses the larger Grand Total.
* Options for your decision: **(1)** score 2025–26 on the Tea Board "Total Exports (Without RTD)" with an explicit break caveat and report results separately; **(2)** approve rebuilding the whole target from the official monthly series (changes the target definition; v1.4.0 would no longer be directly comparable to v1.3.0 and every earlier fixture/backtest). I recommend (1) for a first candidate and treating the allocation question as a prerequisite to option (2).

## 9. Backtest, gate and tests (unchanged framework)

* Same 152 origins, expanding window, version-specific pipeline output in `reports/backtest/m1_demand_forecast_v1_4_0/`, manifest + metadata consistency checks, promotion gate against **v1.3.0** as the explicitly named baseline with the agreed tolerances (non-inferiority only; a significant-improvement criterion is your decision).
* Ablations: control (v1.3.0 reproduction), FX only, ONI only, FX+ONI, FX+ONI+rainfall.
* Tests: availability-mask unit tests per driver, leakage canary, training/serving parity, no-fabrication tests (missing stays NaN), API validation tests (lag, duplicates, fill values, unsupported versions), group-SHAP additivity, regression of all existing suites; v1.0.0–v1.3.0 hashes and fixtures verified unchanged.
* Expectation: the exploratory screen showed weak signal (ONI ≈ 0, FX change ρ ≈ −0.3 on 2014+), only 132 months of real FX history; v1.4.0 may legitimately end as a candidate that is not promoted.

## 10. Open decisions needed from you before implementation

1. Target policy for 2025–26 (§8, option 1 or 2) and approval to investigate the monthly-allocation mismatch further.
2. Include the POWER rainfall arm, or start with FX + ONI only?
3. Approve or reject G.5 as a separately labelled FX arm for 2000–2013.
4. Whether the gate should also require a measurable improvement over v1.3.0.
