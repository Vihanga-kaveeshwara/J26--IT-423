"""FastAPI APIRouter for M1 Tea Export Demand Forecasting.

Endpoints:
- POST /api/ml/predict-demand: Direct 12-month ahead demand forecasts with empirical intervals
- GET  /api/ml/metrics: Verified backtest evaluation benchmarks, calibration, and limitations
- GET  /api/ml/model: Champion architecture, hyperparameters, and feature metadata
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from app.services.m1_registry import (
    LoadedModel,
    ModelIntegrityError,
    ModelRegistry,
    ModelVersionNotFound,
    PredictionRecord,
    PredictionStore,
    canonical_driver_overrides,
    compute_prediction_id,
    effective_appended_actuals,
)
from training.m1_backtest import (
    PREDICTIONS_FILE,
    bias_summary,
    coverage_summary,
    load_predictions,
    resolve_backtest_dir,
)
from training.m1_drivers import DRIVERS, DriverInputError
from training.m1_explain import (
    ets_decomposition,
    group_shap,
    merged_history,
    seasonal_mean_terms,
    weighted_component_contributions,
    xgboost_tree_shap,
)
from training.m1_train import (
    DriverNotSupportedError,
    InsufficientHistoryError,
    MissingForecastOriginError,
    SELECTED_FEATURES,
    predict_direct_12m,
)

router = APIRouter(prefix="/api/ml", tags=["M1 Demand Forecasting"])

# Model registry (loads versioned artifacts by version string only) and bounded in-memory prediction store.
# NOTE: the store is per-process and is lost on restart; see docs/m1-m3-integration.md.
_REGISTRY = ModelRegistry()
_STORE = PredictionStore()

MONTH_REGEX = r"^\d{4}-(0[1-9]|1[0-2])$"



def get_loaded_model(version: str | None = None) -> LoadedModel:
    """Resolve a model version through the registry, mapping failures to HTTP errors."""
    try:
        return _REGISTRY.load(version)
    except ModelVersionNotFound as exc:
        # Unknown explicit version is a client error; a missing default model is a service problem (as before).
        code = status.HTTP_422_UNPROCESSABLE_ENTITY if version else status.HTTP_503_SERVICE_UNAVAILABLE
        raise HTTPException(status_code=code, detail=str(exc))
    except ModelIntegrityError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))


def get_model_bundle() -> dict[str, Any]:
    return get_loaded_model().bundle


def get_metadata() -> dict[str, Any]:
    return get_loaded_model().metadata


def _backtest_frame(version: str | None = None) -> tuple[pd.DataFrame, Path]:
    """Backtest predictions that belong to the given model version (never another version's results)."""
    loaded = get_loaded_model(version)
    bt_dir = resolve_backtest_dir(loaded.metadata)
    if bt_dir is None or not (bt_dir / PREDICTIONS_FILE).exists():
        raise HTTPException(
            status_code=404,
            detail=f"No stored backtest results exist for model version {loaded.version}.",
        )
    return load_predictions(bt_dir), bt_dir


def get_backtest_bias_summary(version: str | None = None) -> dict[str, float]:
    """Backtest bias statistics computed from the version-specific stored predictions."""
    df, _ = _backtest_frame(version)
    return bias_summary(df)


def get_backtest_coverage_summary(version: str | None = None) -> dict[str, Any]:
    """Observed interval coverage computed from the version-specific stored predictions."""
    df, _ = _backtest_frame(version)
    return coverage_summary(df)


def get_coverage_disclaimer(version: str | None = None) -> str:
    """Disclaimer generated from the version's own backtest so numbers never drift or leak across versions."""
    try:
        b = get_backtest_bias_summary(version)
        c = get_backtest_coverage_summary(version)
    except HTTPException as exc:
        if exc.status_code != 404:
            raise
        return (
            "No backtest has been stored for this model version, so its interval coverage and bias are not "
            "documented here; the interval quantiles shown were not evaluated against this version's own backtest "
            "and realized coverage may differ from nominal targets."
        )
    return (
        "Empirical prediction intervals were calibrated on historical backtests (2018–2024). "
        f"Observed backtest coverage: nominal 80% achieved ~{c['nominal_80_overall_pct']:.0f}% overall "
        f"(~{c['nominal_80_test_phase_pct']:.0f}% during 2023–2024 test phase); "
        f"nominal 90% achieved ~{c['nominal_90_test_phase_pct']:.0f}% in 2023–2024; "
        f"nominal 50% achieved ~{c['nominal_50_overall_pct']:.0f}% overall (~{c['nominal_50_test_phase_pct']:.0f}% in 2023–2024). "
        f"Systemic over-forecast bias: point forecasts show a mean bias of +{b['pooled_bias']:.2f} mn kg overall "
        f"(+{b['test_2324_bias']:.2f} mn kg during 2023–2024), "
        f"with {b['share_below_pooled']:.1f}% of historical actuals falling below the point forecast "
        f"({b['share_below_test']:.1f}% in 2023–2024). "
        "Consequently, prediction intervals are calibrated asymmetrically around the point forecast. "
        "During structural supply shocks or severe macroeconomic disruption, realized coverage may fall below nominal targets."
    )


# -----------------------------------------------------------------------------
# Pydantic Schemas with Robust Input Validation
# -----------------------------------------------------------------------------

class MonthlyActualInput(BaseModel):
    date: str = Field(..., pattern=MONTH_REGEX, description="Month in YYYY-MM format")
    total_mn_kg: float = Field(..., ge=0.0, description="Monthly export volume in million kg (must be non-negative)")
    unit: str = Field(default="mn_kg", description="Unit of measurement; must be 'mn_kg'")

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, v: str) -> str:
        clean = v.strip().lower().replace(" ", "_")
        if clean not in {"mn_kg", "million_kg"}:
            raise ValueError(f"Export volume unit must be 'mn_kg' (million kilograms). Received: '{v}'.")
        return "mn_kg"


class DriverValueInput(BaseModel):
    """Optional what-if value of a raw external driver for one month (never a future value: see availability lags)."""
    driver: str = Field(..., description=f"One of {sorted(DRIVERS)}")
    month: str = Field(..., pattern=MONTH_REGEX, description="Month of the driver value, YYYY-MM")
    value: float = Field(..., description="fx_usd_lkr: LKR per USD (monthly average); oni_anomaly: deg C")

    @field_validator("driver")
    @classmethod
    def validate_driver(cls, v: str) -> str:
        if v not in DRIVERS:
            raise ValueError(f"Unknown driver '{v}'. Supported drivers: {sorted(DRIVERS)}.")
        return v


class PredictDemandRequest(BaseModel):
    target_months: list[str] = Field(
        ...,
        min_length=1,
        max_length=12,
        description="List of target months in YYYY-MM format, in strictly increasing chronological order",
    )
    recent_monthly_totals: list[MonthlyActualInput] | None = Field(
        default=None,
        description="Optional recent monthly actuals in mn kg to append to the historical baseline before forecasting",
    )
    override_existing: bool = Field(
        default=False,
        description="Must be set to True to override observations that already exist in historical dataset",
    )
    model_version: str | None = Field(
        default=None,
        description="Optional explicit model version; defaults to the configured default model (baseline 1.0.0).",
    )
    driver_values: list[DriverValueInput] | None = Field(
        default=None,
        description=("Optional what-if driver values (only for driver-aware versions such as 1.4.0). A value for month m is "
                     "accepted only if m <= forecast origin - publication lag of that driver; otherwise the request is rejected."),
    )

    @field_validator("driver_values")
    @classmethod
    def validate_driver_values(cls, v: list[DriverValueInput] | None) -> list[DriverValueInput] | None:
        if v:
            keys = [(x.driver, x.month) for x in v]
            if len(keys) != len(set(keys)):
                raise ValueError("driver_values contains duplicate (driver, month) entries.")
        return v

    @field_validator("target_months")
    @classmethod
    def validate_target_months(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("target_months list cannot be empty.")
        for m in v:
            if not re.match(MONTH_REGEX, m):
                raise ValueError(f"Invalid month format: '{m}'. Expected YYYY-MM.")
        for i in range(len(v) - 1):
            if v[i] >= v[i + 1]:
                raise ValueError("target_months must be strictly increasing chronological order with no duplicates.")
        return v


class IntervalInfo(BaseModel):
    lower_mn_kg: float
    upper_mn_kg: float
    width_mn_kg: float
    nominal_coverage_pct: int


class ComponentForecasts(BaseModel):
    seasonal_mean_3yr_mn_kg: float
    ets_mn_kg: float
    xgboost_mn_kg: float


class XGBoostInputs(BaseModel):
    """Exact inputs of the XGBoost component, from the same fitted pipeline used for prediction."""
    feature_names: list[str]
    raw_feature_values: list[float | None]
    transformed_feature_names: list[str]
    transformed_feature_values: list[float]
    preprocessing_version: str
    # Additive, driver-aware versions only
    feature_groups: dict[str, str] | None = None
    feature_lags: dict[str, Any] | None = None
    explanation_scope: str | None = None


class DriverSourceValue(BaseModel):
    month: str
    value: float | None
    status: str


class DriverFeatureInfo(BaseModel):
    """Actual driver input behind one driver feature, with its availability status."""
    feature: str
    driver: str
    value: float | None
    status: str  # historical | user_scenario | unavailable_defaulted_to_training_median
    availability_limit_month: str
    source_values: list[DriverSourceValue]


class SeasonalTerm(BaseModel):
    month: str
    value_mn_kg: float


class MonthForecast(BaseModel):
    target_month: str
    forecast_origin_month: str
    data_cutoff_used: str
    horizon_months: int
    point_forecast_mn_kg: float
    uses_appended_data: bool
    interval_50: IntervalInfo
    interval_80: IntervalInfo
    component_forecasts: ComponentForecasts
    # Additive, optional fields (backward compatible)
    ensemble_weights: dict[str, float] | None = None
    xgboost_inputs: XGBoostInputs | None = None
    prediction_id: str | None = None
    seasonal_mean_terms_used: list[SeasonalTerm] | None = None
    seasonal_mean_terms_missing: list[str] | None = None
    driver_inputs: list[DriverFeatureInfo] | None = None


class OverrideInfo(BaseModel):
    date: str
    old_val_mn_kg: float
    new_val_mn_kg: float


class PredictDemandResponse(BaseModel):
    success: bool
    model_version: str
    latest_actual_month: str
    disclaimer: str
    warnings: list[str] = Field(default_factory=list)
    overrides_applied: list[OverrideInfo] = Field(default_factory=list)
    predictions: list[MonthForecast]
    # Additive, optional fields (backward compatible)
    dataset_cutoff: str | None = None
    model_artifact_sha256: str | None = None


# -----------------------------------------------------------------------------
# Endpoints
# -----------------------------------------------------------------------------

@router.get("/model")
def get_model_info(model_version: str | None = None) -> dict[str, Any]:
    """Retrieve M1 model metadata, architecture, features, and training info (default: the served default version)."""
    meta = get_loaded_model(model_version).metadata
    return {
        "success": True,
        "model_name": meta.get("model_name"),
        "model_version": meta.get("model_version"),
        "model_architecture": meta.get("model_architecture"),
        "training_date_utc": meta.get("training_date_utc"),
        "data_cutoff_date": meta.get("data_cutoff_date"),
        "cleaned_data_sha256": meta.get("cleaned_data_sha256"),
        "features": meta.get("features"),
        "hyperparameters": meta.get("hyperparameters"),
        "protocol": "Direct 12-month-ahead forecasting: target T is forecast from origin T - 12 months.",
        "status": "ready",
    }


@router.get("/metrics")
def get_metrics_info(model_version: str | None = None) -> dict[str, Any]:
    """Backtest benchmarks, empirical coverage, bias and limitations of ONE model version (default: served default).

    Every number is derived from that version's own stored backtest predictions.
    """
    loaded = get_loaded_model(model_version)
    meta = loaded.metadata
    df, bt_dir = _backtest_frame(model_version)
    b = bias_summary(df)
    cov = coverage_summary(df)
    cal = meta.get("interval_calibration", {})
    quantiles = cal.get("empirical_signed_error_quantiles", {})
    return {
        "success": True,
        "model_version": meta.get("model_version"),
        "backtest_source": str(bt_dir.name),
        "backtest_metrics": meta.get("backtest_metrics"),
        "interval_calibration": cal,
        "observed_backtest_coverage": {
            "n_origins": cov["n_origins"],
            "n_test_origins": cov["n_test_origins"],
            "nominal_80_overall_pct": cov["nominal_80_overall_pct"],
            "nominal_80_test_phase_pct": cov["nominal_80_test_phase_pct"],
            "nominal_90_overall_pct": cov["nominal_90_overall_pct"],
            "nominal_90_test_phase_pct": cov["nominal_90_test_phase_pct"],
            "nominal_50_overall_pct": cov["nominal_50_overall_pct"],
            "nominal_50_test_phase_pct": cov["nominal_50_test_phase_pct"],
        },
        "bias_and_asymmetry": {
            "n_pooled_origins": b["n_origins"],
            "n_test_origins": cov["n_test_origins"],
            "n_fixed_offset_errors": b["n_origins"],
            "pooled_bias_mn_kg": b["pooled_bias"],
            "test_phase_2023_2024_bias_mn_kg": b["test_2324_bias"],
            "share_actuals_below_point_forecast_pooled_pct": b["share_below_pooled"],
            "share_actuals_below_point_forecast_test_phase_pct": b["share_below_test"],
            "interval_symmetry": "asymmetric (calibrated via empirical error quantiles to adjust for positive over-forecast bias)",
            "sign_convention": "point forecast + offset: lower_bound = max(0, point_pred + lower_offset_mn_kg), upper_bound = point_pred + upper_offset_mn_kg (where signed error e = actual - forecast)",
            "asymmetry_offsets": {
                "nominal_50": {
                    "lower_offset_mn_kg": round(float(quantiles.get("q25", -1.97)), 2),
                    "upper_offset_mn_kg": round(float(quantiles.get("q75", 0.56)), 2),
                },
                "nominal_80": {
                    "lower_offset_mn_kg": round(float(quantiles.get("q10", -3.25)), 2),
                    "upper_offset_mn_kg": round(float(quantiles.get("q90", 1.86)), 2),
                },
                "nominal_90": {
                    "lower_offset_mn_kg": round(float(quantiles.get("q05", -4.16)), 2),
                    "upper_offset_mn_kg": round(float(quantiles.get("q95", 2.35)), 2),
                },
            },
            "protocol_note": "Direct h=12 forecasting: target T is forecast from data up to T-12 only. Recently appended actuals only affect target months >= appended_date + 12 months.",
        },
        "known_limitations": meta.get("known_limitations"),
    }


@router.post("/predict-demand", response_model=PredictDemandResponse)
def predict_demand(payload: PredictDemandRequest) -> PredictDemandResponse:
    """Produce direct 12-month-ahead demand forecasts with 50% and 80% empirical prediction intervals.

    Direct Forecasting Semantics:
    - Target T is forecast strictly from data up to origin T - 12 months.
    - With baseline data through 2024-12, target months up to 2025-12 are forecastable.
    - When new actuals are appended up to date_end, target months up to date_end + 12 months become forecastable.
    """
    loaded = get_loaded_model(payload.model_version)
    bundle = loaded.bundle
    # Guarantee strict immutability: always work on a fresh copy of historical series
    base_history = bundle["history_series"].copy()
    latest_base_date = base_history.index[-1]

    # Compute reference median over trailing 12 months in baseline data
    last_12m_vals = base_history.iloc[-12:].to_numpy(float)
    median_12m = float(np.median(last_12m_vals))
    lower_bound_guard = 0.5 * median_12m
    upper_bound_guard = 2.0 * median_12m

    recent_series: pd.Series | None = None
    warnings_list: list[str] = []
    overrides_list: list[OverrideInfo] = []

    # Step 4 Input Guards: validate appended monthly totals
    if payload.recent_monthly_totals:
        items = sorted(payload.recent_monthly_totals, key=lambda x: x.date)

        # Check duplicates in payload
        dates = [it.date for it in items]
        if len(dates) != len(set(dates)):
            raise HTTPException(status_code=422, detail="recent_monthly_totals contains duplicate dates.")

        prev_dt: pd.Timestamp | None = None
        for it in items:
            cur_dt = pd.Timestamp(f"{it.date}-01")
            val = float(it.total_mn_kg)

            # Check if month already exists in stored dataset
            if cur_dt in base_history.index:
                old_val = float(base_history.loc[cur_dt])
                if not payload.override_existing:
                    raise HTTPException(
                        status_code=422,
                        detail=(
                            f"Month {it.date} already exists in historical dataset with volume {old_val:.4f} mn kg. "
                            f"Set override_existing=true in request to override stored baseline."
                        ),
                    )
                overrides_list.append(
                    OverrideInfo(date=it.date, old_val_mn_kg=round(old_val, 4), new_val_mn_kg=round(val, 4))
                )
                pct_diff = abs(val - old_val) / old_val if old_val > 0 else 0.0
                if pct_diff > 0.10:
                    warnings_list.append(
                        f"Overridden actual for {it.date} ({val:.4f} mn kg) differs by {pct_diff * 100:.1f}% "
                        f"(>10%) from stored historical value ({old_val:.4f} mn kg)."
                    )

            # Unit / 10x Typo Guard: check plausible range [0.5x, 2.0x]
            if val < lower_bound_guard or val > upper_bound_guard:
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"Appended monthly total for {it.date} ({val:.2f} mn kg) is outside plausible range "
                        f"[0.5x, 2.0x] of the last 12-month median ({lower_bound_guard:.2f} to {upper_bound_guard:.2f} mn kg). "
                        f"Suspected transcription error (e.g. 10x typo or raw kg submitted instead of mn kg)."
                    ),
                )

            # Check consecutive contiguous months
            if prev_dt is not None:
                expected_next = prev_dt + pd.DateOffset(months=1)
                if cur_dt != expected_next:
                    raise HTTPException(
                        status_code=422,
                        detail=(
                            f"recent_monthly_totals months must be strictly contiguous. "
                            f"Expected {expected_next.strftime('%Y-%m')} after {prev_dt.strftime('%Y-%m')}, but received {it.date}."
                        ),
                    )
            else:
                # If appending strictly beyond baseline, verify first month is contiguous with baseline end
                if cur_dt > latest_base_date:
                    expected_first = latest_base_date + pd.DateOffset(months=1)
                    if cur_dt != expected_first:
                        raise HTTPException(
                            status_code=422,
                            detail=(
                                f"Appended actuals beyond baseline must be contiguous with baseline data end ({latest_base_date.strftime('%Y-%m')}). "
                                f"Expected first month {expected_first.strftime('%Y-%m')}, got {it.date}."
                            ),
                        )
            prev_dt = cur_dt

        recent_dict = {pd.Timestamp(f"{it.date}-01"): it.total_mn_kg for it in items}
        recent_series = pd.Series(recent_dict)

        # Delayed impact warnings
        for app_dt in recent_series.index:
            min_affected_target_dt = app_dt + pd.DateOffset(months=12)
            has_affected_target = any(
                pd.Timestamp(f"{tgt}-01") >= min_affected_target_dt for tgt in payload.target_months
            )
            if not has_affected_target:
                warnings_list.append(
                    f"Appended actual for {app_dt.strftime('%Y-%m')} only affects target months >= "
                    f"{min_affected_target_dt.strftime('%Y-%m')} under direct 12-month forecasting."
                )

    driver_overrides: dict[tuple[str, pd.Timestamp], float] = {
        (d.driver, pd.Timestamp(f"{d.month}-01")): float(d.value) for d in (payload.driver_values or [])
    }
    if driver_overrides and bundle.get("feature_spec") != "origin_features/3":
        raise HTTPException(status_code=422, detail=(
            f"Model version {loaded.version} does not use external drivers, so driver_values cannot be applied. "
            f"Use a driver-aware version (e.g. 1.4.0) or omit driver_values."))

    effective_end_dt = latest_base_date if recent_series is None else max(latest_base_date, recent_series.index[-1])
    max_allowed_target_dt = effective_end_dt + pd.DateOffset(months=12)

    predictions: list[MonthForecast] = []
    for tgt_str in payload.target_months:
        tgt_dt = pd.Timestamp(f"{tgt_str}-01")
        origin_dt = tgt_dt - pd.DateOffset(months=12)

        # Validate origin month availability
        if origin_dt > effective_end_dt:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Target month {tgt_str} requires forecast origin {origin_dt.strftime('%Y-%m')}, "
                    f"which exceeds the available historical data cutoff ({effective_end_dt.strftime('%Y-%m')}). "
                    f"Maximum forecastable target month with available data is {max_allowed_target_dt.strftime('%Y-%m')}."
                ),
            )

        try:
            pred_res = predict_direct_12m(bundle, tgt_str, recent_series, driver_overrides or None)
        except (MissingForecastOriginError, InsufficientHistoryError, DriverInputError, DriverNotSupportedError) as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Forecast error for target month {tgt_str}: {str(exc)}",
            )

        # Determine if this specific prediction utilized any appended data
        uses_appended = False
        if recent_series is not None:
            # Under direct 12m forecasting, target T uses history up to origin T - 12
            if any(app_d <= origin_dt for app_d in recent_series.index):
                uses_appended = True

        pred_res["uses_appended_data"] = uses_appended

        # Content-addressed prediction ID + bounded in-memory record for later explanation
        appended = effective_appended_actuals(base_history, recent_series, origin_dt)
        used_overrides = {k: v for k, v in driver_overrides.items()}
        pid = compute_prediction_id(loaded, tgt_str, appended, canonical_driver_overrides(used_overrides))
        _STORE.put(PredictionRecord(
            prediction_id=pid,
            model_version=loaded.version,
            model_artifact_sha256=loaded.artifact_sha256,
            target_month=tgt_str,
            appended_actuals=tuple((d, float(v)) for d, v in appended),
            point_forecast_mn_kg=pred_res["point_forecast_mn_kg"],
            component_forecasts=dict(pred_res["component_forecasts"]),
            transformed_feature_values=tuple(pred_res["xgboost_inputs"]["transformed_feature_values"]),
            driver_overrides=tuple(tuple(x) for x in canonical_driver_overrides(used_overrides)),
        ))
        pred_res["prediction_id"] = pid
        if len(pred_res["seasonal_mean_terms_used"]) < 3:
            n_used = len(pred_res["seasonal_mean_terms_used"])
            warnings_list.append(
                f"Seasonal mean for {tgt_str} used {n_used} of 3 terms (missing months: "
                f"{', '.join(pred_res['seasonal_mean_terms_missing'])}). "
                + ("The mean of the available terms is used; no values are interpolated."
                   if n_used else "No same-month history exists; the seasonal component falls back to the last observed origin value.")
            )
        for di in pred_res.get("driver_inputs") or []:
            if di["status"] == "unavailable_defaulted_to_training_median":
                warnings_list.append(
                    f"Driver feature {di['feature']} for target {tgt_str} is unavailable at origin {pred_res['forecast_origin_month']} "
                    f"(no value for the required month(s) <= {di['availability_limit_month']}); the training median was used. "
                    f"No driver value was invented.")
        if driver_overrides:
            used_months = {(d, sv["month"]) for di in (pred_res.get("driver_inputs") or []) for sv in di["source_values"]
                           for d in [di["driver"]] if sv["status"] == "user_scenario"}
            for (d, m), _v in sorted(driver_overrides.items()):
                if (d, m.strftime("%Y-%m")) not in used_months:
                    warnings_list.append(
                        f"driver_values entry {d} {m.strftime('%Y-%m')} is not an input of any model feature for target {tgt_str} "
                        f"(the model reads specific lags only); it had no effect.")
        predictions.append(MonthForecast(**pred_res))

    return PredictDemandResponse(
        success=True,
        model_version=loaded.version,
        latest_actual_month=effective_end_dt.strftime("%Y-%m"),
        disclaimer=get_coverage_disclaimer(loaded.version),
        warnings=warnings_list,
        overrides_applied=overrides_list,
        predictions=predictions,
        dataset_cutoff=loaded.dataset_cutoff or None,
        model_artifact_sha256=loaded.artifact_sha256,
    )


# -----------------------------------------------------------------------------
# Explanation endpoint
# -----------------------------------------------------------------------------

PREDICTION_ID_REGEX = r"^pred_[0-9a-f]{32}$"


class ExplainDemandRequest(BaseModel):
    prediction_id: str = Field(..., pattern=PREDICTION_ID_REGEX)
    model_version: str | None = Field(
        default=None, description="Optional guard: 409 if it differs from the version that produced the prediction.",
    )
    model_artifact_sha256: str | None = Field(
        default=None, description="Optional guard: 409 if it differs from the artifact that produced the prediction.",
    )


def _overrides_from_record(rec: PredictionRecord) -> dict[tuple[str, pd.Timestamp], float] | None:
    if not rec.driver_overrides:
        return None
    return {(d, pd.Timestamp(f"{m}-01")): float(v) for d, m, v in rec.driver_overrides}


def _series_from_record(rec: PredictionRecord) -> pd.Series | None:
    if not rec.appended_actuals:
        return None
    return pd.Series({pd.Timestamp(f"{d}-01"): v for d, v in rec.appended_actuals})


@router.post("/explain-demand")
def explain_demand(payload: ExplainDemandRequest) -> dict[str, Any]:
    """Explain a stored prediction, component by component, with the exact model that produced it.

    Scopes (never conflated):
    - weighted_component_contributions: exact split of the ensemble forecast (NOT feature-level SHAP).
    - components.xgboost: TreeSHAP over the 13 transformed inputs; explains the XGBoost component only.
    - components.seasonal_mean_3yr: exact arithmetic terms.
    - components.ets: state decomposition (level + h*trend + seasonal), or descriptive states if not exact.
    """
    rec = _STORE.get(payload.prediction_id)
    if rec is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Prediction '{payload.prediction_id}' not found. Records are kept in a bounded in-memory store and are "
                "lost on service restart or LRU eviction. Re-run /predict-demand with the original request to regenerate it "
                "(identical inputs yield the identical prediction_id)."
            ),
        )
    if payload.model_version is not None and payload.model_version != rec.model_version:
        raise HTTPException(status_code=409, detail=(
            f"Model version mismatch: prediction was made with {rec.model_version}, request expects {payload.model_version}."))
    if payload.model_artifact_sha256 is not None and payload.model_artifact_sha256 != rec.model_artifact_sha256:
        raise HTTPException(status_code=409, detail="Model artifact fingerprint mismatch for this prediction.")

    # Always the version that produced the prediction - never silently the latest/default.
    try:
        loaded = _REGISTRY.load(rec.model_version)
    except (ModelVersionNotFound, ModelIntegrityError) as exc:
        raise HTTPException(status_code=409, detail=(
            f"The model artifact that produced this prediction (version {rec.model_version}) is no longer available: {exc}"))
    if loaded.artifact_sha256 != rec.model_artifact_sha256:
        raise HTTPException(status_code=409, detail=(
            f"Artifact fingerprint changed since the prediction was made (version {rec.model_version}); refusing to explain."))

    bundle = loaded.bundle
    recent = _series_from_record(rec)
    pred = predict_direct_12m(bundle, rec.target_month, recent, _overrides_from_record(rec))
    # Consistency: the recomputed prediction must equal what was returned to the caller.
    if (pred["point_forecast_mn_kg"] != rec.point_forecast_mn_kg
            or pred["component_forecasts"] != rec.component_forecasts
            or tuple(pred["xgboost_inputs"]["transformed_feature_values"]) != rec.transformed_feature_values):
        raise HTTPException(status_code=409, detail="Recomputed prediction differs from the stored prediction; refusing to explain.")

    target_date = pd.Timestamp(f"{rec.target_month}-01")
    origin_date = target_date - pd.DateOffset(months=12)
    history = merged_history(bundle, recent)
    origin_history = history.loc[:origin_date]

    seasonal = seasonal_mean_terms(history, target_date, origin_history)
    ets = ets_decomposition(origin_history, seasonal["prediction_mn_kg"], bundle.get("ets_spec", "legacy"))
    xin = pred["xgboost_inputs"]
    xgb = xgboost_tree_shap(
        loaded.tree_explainer(), bundle["xgb_pipeline"],
        xin["transformed_feature_names"], xin["transformed_feature_values"],
        pred["component_forecasts"]["xgboost_mn_kg"],
    )
    xgb["raw_feature_names"] = xin["feature_names"]
    xgb["raw_feature_values"] = xin["raw_feature_values"]
    xgb["preprocessing_version"] = xin["preprocessing_version"]
    if xin.get("feature_groups"):
        xgb["feature_groups"] = xin["feature_groups"]
        xgb["feature_lags"] = xin.get("feature_lags")
        xgb["group_shap"] = group_shap(xin["transformed_feature_names"], xgb["shap_values"], xin["feature_groups"],
                                       float(loaded.ensemble_weights["xgboost"]))
        xgb["driver_inputs"] = pred.get("driver_inputs")

    weights = loaded.ensemble_weights
    unrounded = {
        "seasonal_mean_3yr": seasonal["prediction_mn_kg"],
        "ets": ets["prediction_mn_kg"],
        "xgboost": xgb["prediction_mn_kg"],
    }
    contrib = weighted_component_contributions(weights, unrounded)
    contrib["ensemble_forecast_mn_kg"] = pred["point_forecast_mn_kg"]
    contrib["abs_difference_vs_ensemble_forecast"] = abs(
        contrib["sum_contributions_mn_kg"] - pred["point_forecast_mn_kg"])
    contrib["note"] = "Differences up to ~1e-4 come from rounding of the returned forecast to 4 decimals."

    return {
        "success": True,
        "prediction_id": rec.prediction_id,
        "model_version": loaded.version,
        "model_artifact_sha256": loaded.artifact_sha256,
        "dataset_cutoff": loaded.dataset_cutoff,
        "target_month": rec.target_month,
        "forecast_origin_month": pred["forecast_origin_month"],
        "point_forecast_mn_kg": pred["point_forecast_mn_kg"],
        "ensemble_weights": weights,
        "weighted_component_contributions": contrib,
        "components": {
            "xgboost": xgb,
            "seasonal_mean_3yr": seasonal,
            "ets": ets,
        },
    }
