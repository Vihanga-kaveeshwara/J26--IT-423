"""Training script for M1 Tea Export Demand Forecast Champion Model.

Champion Architecture:
- Ensemble mean of:
  1. Seasonal Mean (3-year same-month average)
  2. Statsmodels ETS(A, A, A, 12)
  3. Direct 12-month XGBoost with 8 frozen pre-2012 features
- Direct 12-month forecasting protocol: target T is forecast from data up to origin T - 12 months.
- Trained on verified cleaned dataset through 2024-12
- Saves m1_demand_forecast_v1.joblib and m1_demand_forecast_v1_metadata.json
"""

from __future__ import annotations

import datetime
import hashlib
import json
import warnings
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from statsmodels.tsa.exponential_smoothing.ets import ETSModel
from xgboost import XGBRegressor

BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "dataset" / "M1_combined_monthly_cleaned.csv"
BACKTEST_PREDS_PATH = BASE_DIR / "reports" / "backtest_cleaned_v2" / "backtest_predictions.csv"
MODELS_DIR = BASE_DIR.parent / "trained_models"
MODEL_FILE = MODELS_DIR / "m1_demand_forecast_v1.joblib"
METADATA_FILE = MODELS_DIR / "m1_demand_forecast_v1_metadata.json"

HORIZON = 12
# Point forecast = np.mean of the three components (equal weights). Exposed for API/explainability;
# the calculation in predict_direct_12m is unchanged.
ENSEMBLE_WEIGHTS = {
    "seasonal_mean_3yr": 1.0 / 3.0,
    "ets": 1.0 / 3.0,
    "xgboost": 1.0 / 3.0,
}
try:
    from training.m1_features import (  # shared feature semantics
        FEATURE_SPEC_LEGACY,
        FEATURE_SPEC_V2,
        PREPROCESSING_VERSION_LEGACY,
        PREPROCESSING_VERSION_V2,
        build_training_frame_v2,
        calendar_series,
        legacy_origin_features,
        origin_feature_row,
    )
except ImportError:  # executed as a script from inside training/
    from m1_features import (  # type: ignore[no-redef]
        FEATURE_SPEC_LEGACY,
        FEATURE_SPEC_V2,
        PREPROCESSING_VERSION_LEGACY,
        PREPROCESSING_VERSION_V2,
        build_training_frame_v2,
        calendar_series,
        legacy_origin_features,
        origin_feature_row,
    )

try:
    from training import m1_drivers as _drv  # driver-aware candidate (feature spec origin_features/3); additive
except ImportError:  # executed as a script from inside training/
    import m1_drivers as _drv  # type: ignore[no-redef]

PREPROCESSING_VERSION = PREPROCESSING_VERSION_LEGACY
ETS_SPEC_LEGACY = "legacy"
ETS_SPEC_STATESPACE = "statespace_nan/1"
MIN_HISTORY_MONTHS = 36
SELECTED_FEATURES = [
    "target_lag_1",
    "target_lag_12",
    "target_rolling_std_6",
    "target_change_1",
    "target_pct_change_1",
    "target_month",
    "target_month_sin",
    "target_month_cos",
]


BASELINE_VERSION = "1.0.0"
_ARTIFACT_PREFIX = "m1_demand_forecast_"


def artifact_stem(version: str) -> str:
    """File stem for a model version. The frozen v1 baseline keeps its legacy name."""
    if version == BASELINE_VERSION:
        return "m1_demand_forecast_v1"
    return _ARTIFACT_PREFIX + "v" + version.replace(".", "_")


def artifact_paths(version: str, models_dir: Path = MODELS_DIR) -> tuple[Path, Path]:
    stem = artifact_stem(version)
    return models_dir / f"{stem}.joblib", models_dir / f"{stem}_metadata.json"


def _parse_version(v: str) -> tuple[int, int, int]:
    major, minor, patch = (int(x) for x in v.split("."))
    return major, minor, patch


def existing_versions(models_dir: Path = MODELS_DIR) -> list[str]:
    versions: list[str] = []
    for meta_path in sorted(models_dir.glob(_ARTIFACT_PREFIX + "*_metadata.json")):
        try:
            versions.append(json.loads(meta_path.read_text(encoding="utf-8"))["model_version"])
        except (OSError, KeyError, ValueError):
            continue
    return sorted(set(versions), key=_parse_version)


def next_version(models_dir: Path = MODELS_DIR) -> str:
    """Next minor version after the highest existing one (baseline is 1.0.0)."""
    found = existing_versions(models_dir)
    if not found:
        return BASELINE_VERSION
    major, minor, _ = _parse_version(found[-1])
    return f"{major}.{minor + 1}.0"


def xgb_transformed_feature_names(xgb_pipeline: Any, features: list[str]) -> list[str]:
    """Names of the columns the XGBoost model actually receives, in model order.

    SimpleImputer(add_indicator=True) outputs the (kept) input columns first, then one
    ``missing_<feature>`` flag per feature that had missing values at fit time.
    """
    imputer = xgb_pipeline.named_steps["imputer"]
    kept = list(features)  # no all-NaN column was dropped at fit time (verified by length check below)
    indicator = getattr(imputer, "indicator_", None)
    flags = [f"missing_{features[i]}" for i in indicator.features_] if indicator is not None else []
    names = kept + flags
    n_in = xgb_pipeline.named_steps["model"].n_features_in_
    if len(names) != n_in:
        raise ValueError(f"Transformed feature names ({len(names)}) do not match model inputs ({n_in}).")
    return names


class InsufficientHistoryError(ValueError):
    """Not enough observed history through the forecast origin to produce a forecast."""

    def __init__(self, message: str, required: int, available: int):
        super().__init__(message)
        self.required = required
        self.available = available


def ets_statespace_forecast(origin_history: pd.Series, steps: int = 12) -> float:
    """Calendar-aligned state-space exponential smoothing (additive trend + additive seasonality, period 12).

    Missing calendar months stay NaN (handled by the Kalman filter); no value is ever fabricated.
    """
    from statsmodels.tsa.statespace.exponential_smoothing import ExponentialSmoothing as _SSES

    cal = calendar_series(origin_history)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = _SSES(cal.to_numpy(float), trend=True, seasonal=12, initialization_method="estimated").fit(
            disp=False, maxiter=200)
        return float(np.asarray(res.forecast(steps))[-1])


class MissingForecastOriginError(ValueError):
    """The forecast origin (T-12) has no observed value in the available history."""


def _ets_legacy_forecast(origin_history: pd.Series, fallback: float) -> float:
    """Frozen v1 behaviour: ETS(A,A,A,12) on the gap-collapsed array; fallback to the seasonal mean on failure."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            local_ets = ETSModel(
                origin_history.to_numpy(float),
                error="add",
                trend="add",
                seasonal="add",
                seasonal_periods=12,
            ).fit(disp=False, maxiter=100)
            ets_forecasts = np.asarray(local_ets.forecast(steps=12))
            return float(ets_forecasts[-1])
    except Exception:
        return fallback


class DriverNotSupportedError(ValueError):
    """Driver values were supplied for a model version that does not use drivers."""


def predict_direct_12m(
    bundle: dict[str, Any],
    target_month_str: str,
    recent_history: pd.Series | None = None,
    driver_values: dict[tuple[str, pd.Timestamp], float] | None = None,
) -> dict[str, Any]:
    """Generate direct 12-month-ahead point forecast and intervals for target month T.

    Under direct 12-month forecasting:
    - Forecast origin = T - 12 months.
    - Historical data cutoff used = T - 12 months.
    """
    target_date = pd.Timestamp(f"{target_month_str}-01")
    forecast_origin_date = target_date - pd.DateOffset(months=12)
    forecast_origin_str = forecast_origin_date.strftime("%Y-%m")

    history_series = bundle["history_series"]
    ets_model_fit = bundle["ets_model_fit"]
    xgb_pipeline = bundle["xgb_pipeline"]
    empirical_quantiles = bundle["empirical_quantiles"]
    features = bundle["features"]

    # Merge recent observations if provided
    history = history_series.copy()
    if recent_history is not None and len(recent_history) > 0:
        for dt, val in recent_history.items():
            history.loc[pd.Timestamp(dt)] = float(val)
    history = history.sort_index()

    # Verify origin date is available in history
    if forecast_origin_date not in history.index and forecast_origin_date < history.index[-1]:
        # Origin lies inside the observed span but that month has no value (a gap in the source data).
        raise MissingForecastOriginError(
            f"Target month {target_month_str} requires forecast origin {forecast_origin_str}, but no actual value "
            f"exists for {forecast_origin_str} in the historical data (the source series has a missing month there). "
            f"No forecast is produced rather than guessing the missing value. "
            f"Supply the missing month via recent_monthly_totals (with a verified value) or choose a different target month."
        )
    if forecast_origin_date not in history.index:
        latest_avail = history.index[-1].strftime("%Y-%m")
        max_target = (history.index[-1] + pd.DateOffset(months=12)).strftime("%Y-%m")
        raise ValueError(
            f"Forecast origin {forecast_origin_str} (for target {target_month_str}) is not present in data history. "
            f"Latest available data is {latest_avail}; maximum forecastable target month without updating model is {max_target}."
        )

    # Slice history strictly up to forecast origin date (T - 12 months)
    origin_history = history.loc[:forecast_origin_date]
    if len(origin_history) < MIN_HISTORY_MONTHS:
        raise InsufficientHistoryError(
            f"Insufficient history to forecast target {target_month_str}: the forecast origin {forecast_origin_str} has only "
            f"{len(origin_history)} observed monthly values up to that month, but at least {MIN_HISTORY_MONTHS} are required. "
            f"No forecast is produced rather than guessing.",
            required=MIN_HISTORY_MONTHS,
            available=len(origin_history),
        )

    # 1. Component 1: Seasonal Mean 3-year (same month in T-12, T-24, T-36)
    same_dates = [
        target_date - pd.DateOffset(months=12),
        target_date - pd.DateOffset(months=24),
        target_date - pd.DateOffset(months=36),
    ]
    same_vals = [history.loc[d] for d in same_dates if d in history.index and pd.notna(history.loc[d])]
    # Additive transparency (does not affect the calculation): which same-month terms exist for this target
    seasonal_terms_used = [
        {"month": d.strftime("%Y-%m"), "value_mn_kg": float(history.loc[d])}
        for d in same_dates if d in history.index and pd.notna(history.loc[d])
    ]
    seasonal_terms_missing = [
        d.strftime("%Y-%m") for d in same_dates if not (d in history.index and pd.notna(history.loc[d]))
    ]
    if len(same_vals) > 0:
        pred_s_mean3 = float(np.mean(same_vals))
    else:
        pred_s_mean3 = float(origin_history.iloc[-1])

    # 2. Component 2: ETS 12-step forecast from origin T - 12
    if bundle.get("ets_spec", ETS_SPEC_LEGACY) == ETS_SPEC_STATESPACE:
        try:
            pred_ets = ets_statespace_forecast(origin_history)
        except Exception:
            pred_ets = pred_s_mean3
    else:
        pred_ets = _ets_legacy_forecast(origin_history, pred_s_mean3)

    # 3. Component 3: XGBoost with 8 frozen features constructed at origin T - 12
    feature_spec = bundle.get("feature_spec", FEATURE_SPEC_LEGACY)
    driver_info: list[dict[str, Any]] | None = None
    if driver_values and feature_spec != _drv.FEATURE_SPEC_V3:
        raise DriverNotSupportedError(
            f"Model version {bundle.get('version')} does not use external drivers; driver_values cannot be applied.")
    if feature_spec == _drv.FEATURE_SPEC_V3:
        # Driver-aware candidate: target-history/calendar features as in origin_features/2 + lagged driver features.
        feat_row = origin_feature_row(calendar_series(origin_history), forecast_origin_date, HORIZON)
        _drv.validate_driver_overrides(driver_values or {}, forecast_origin_date, target_month_str)
        drv_feats, driver_info = _drv.driver_feature_row(bundle["driver_history"], forecast_origin_date, driver_values)
        feat_row.update(drv_feats)
    elif feature_spec == FEATURE_SPEC_V2:
        # Same per-origin function used to build the training frame; calendar-aware, NaN for missing months.
        feat_row = origin_feature_row(calendar_series(origin_history), forecast_origin_date, HORIZON)
    else:
        feat_row = legacy_origin_features(origin_history, forecast_origin_date, target_date)
    feat_df = pd.DataFrame([feat_row])[features]

    pred_xgb = float(xgb_pipeline.predict(feat_df)[0])

    # Exact XGBoost inputs (additive; does not affect any forecast value)
    transformed = xgb_pipeline.named_steps["imputer"].transform(feat_df)[0]
    xgb_inputs = {
        "feature_names": list(features),
        "raw_feature_values": [None if pd.isna(v) else float(v) for v in feat_df.iloc[0].to_numpy(float)],
        "transformed_feature_names": xgb_transformed_feature_names(xgb_pipeline, list(features)),
        "transformed_feature_values": [float(v) for v in transformed],
        "preprocessing_version": bundle.get("preprocessing_version", PREPROCESSING_VERSION),
    }
    if driver_info is not None:  # additive, driver-aware versions only
        xgb_inputs["feature_groups"] = _drv.feature_groups(list(features))
        xgb_inputs["feature_lags"] = _drv.feature_lag_table(list(features))
        xgb_inputs["explanation_scope"] = (
            "SHAP/TreeSHAP values explain the XGBoost component only. The ensemble forecast is the equal-weight mean of "
            "seasonal mean, ETS and XGBoost; only the XGBoost term depends on the drivers.")

    # Champion Point Forecast: Simple Mean of the 3 components
    point_pred = float(np.mean([pred_s_mean3, pred_ets, pred_xgb]))

    # Empirical Prediction Intervals (signed error quantiles from backtest)
    q10 = empirical_quantiles["q10"]
    q25 = empirical_quantiles["q25"]
    q75 = empirical_quantiles["q75"]
    q90 = empirical_quantiles["q90"]

    pi_50_low = max(0.0, point_pred + q25)
    pi_50_high = max(0.0, point_pred + q75)
    pi_80_low = max(0.0, point_pred + q10)
    pi_80_high = max(0.0, point_pred + q90)

    return {
        "target_month": target_month_str,
        "forecast_origin_month": forecast_origin_str,
        "data_cutoff_used": forecast_origin_date.strftime("%Y-%m-%d"),
        "horizon_months": 12,
        "point_forecast_mn_kg": round(point_pred, 4),
        "interval_50": {
            "lower_mn_kg": round(pi_50_low, 4),
            "upper_mn_kg": round(pi_50_high, 4),
            "width_mn_kg": round(pi_50_high - pi_50_low, 4),
            "nominal_coverage_pct": 50,
        },
        "interval_80": {
            "lower_mn_kg": round(pi_80_low, 4),
            "upper_mn_kg": round(pi_80_high, 4),
            "width_mn_kg": round(pi_80_high - pi_80_low, 4),
            "nominal_coverage_pct": 80,
        },
        "component_forecasts": {
            "seasonal_mean_3yr_mn_kg": round(pred_s_mean3, 4),
            "ets_mn_kg": round(pred_ets, 4),
            "xgboost_mn_kg": round(pred_xgb, 4),
        },
        "ensemble_weights": dict(ENSEMBLE_WEIGHTS),
        "xgboost_inputs": xgb_inputs,
        "seasonal_mean_terms_used": seasonal_terms_used,
        "seasonal_mean_terms_missing": seasonal_terms_missing,
        **({"driver_inputs": driver_info} if driver_info is not None else {}),
    }


def _fit_legacy_ets_full(series: pd.Series) -> Any:
    """Frozen v1 behaviour for the stored full-series ETS fit (additive trend, falling back to no trend)."""
    try:
        return ETSModel(series.to_numpy(float), error="add", trend="add", seasonal="add", seasonal_periods=12).fit(
            disp=False, maxiter=100)
    except Exception:
        return ETSModel(series.to_numpy(float), error="add", trend=None, seasonal="add", seasonal_periods=12).fit(
            disp=False, maxiter=100)


def train_champion_model(
    dataset_path: Path = DATASET_PATH,
    models_dir: Path = MODELS_DIR,
    version: str | None = None,
    ets_spec: str = ETS_SPEC_LEGACY,
    feature_spec: str = FEATURE_SPEC_LEGACY,
    backtest_predictions_path: Path | None = None,
    backtest_summary: dict[str, Any] | None = None,
    run_backtest: bool = False,
    backtest_dir: Path | None = None,
) -> tuple[Path, Path]:
    """Train the champion model and write a NEW versioned joblib + metadata.

    ``version`` defaults to the next minor version after the highest existing one. An existing
    artifact is never overwritten (the frozen v1 baseline is protected by this rule).

    Candidate experiments change exactly one thing at a time:
    - ``ets_spec="statespace_nan/1"``: calendar-aligned state-space ETS (missing months kept as NaN).
    - ``feature_spec="origin_features/2"``: training and serving share ``m1_features.origin_feature_row``.
    ``backtest_predictions_path`` / ``backtest_summary`` supply the candidate's own backtest (interval quantiles and
    metrics); without them the legacy v1 backtest file is used and the metadata says the metrics are inherited.
    ``run_backtest=True`` runs the version-specific rolling-origin backtest (training/m1_backtest.py) and stores it under
    reports/backtest/<artifact stem>/ with a manifest; metadata, quantiles and coverage then derive from it.
    Training NEVER changes the served default version (only an approved promotion does).
    """
    if ets_spec not in (ETS_SPEC_LEGACY, ETS_SPEC_STATESPACE):
        raise ValueError(f"Unknown ets_spec {ets_spec!r}")
    if feature_spec not in (FEATURE_SPEC_LEGACY, FEATURE_SPEC_V2):
        raise ValueError(f"Unknown feature_spec {feature_spec!r}")
    backtest_predictions_path = Path(backtest_predictions_path) if backtest_predictions_path else BACKTEST_PREDS_PATH
    models_dir.mkdir(parents=True, exist_ok=True)
    version = version or next_version(models_dir)
    _parse_version(version)  # validates "MAJOR.MINOR.PATCH"
    model_file, metadata_file = artifact_paths(version, models_dir)
    if model_file.exists() or metadata_file.exists():
        raise FileExistsError(f"Refusing to overwrite existing artifact for model version {version}: {model_file.name}")
    
    if run_backtest:
        try:
            from training import m1_backtest as _bt
        except ImportError:
            import m1_backtest as _bt  # type: ignore[no-redef]
        bt_dir = _bt.BACKTEST_ROOT / artifact_stem(version)
        bt_df = _bt.run_backtest("statespace" if ets_spec == ETS_SPEC_STATESPACE else "legacy",
                                 "v2" if feature_spec == FEATURE_SPEC_V2 else "frame", dataset_path)
        backtest_summary, _manifest = _bt.write_backtest_outputs(
            bt_dir, bt_df, version, "statespace" if ets_spec == ETS_SPEC_STATESPACE else "legacy",
            "v2" if feature_spec == FEATURE_SPEC_V2 else "frame", dataset_path)
        backtest_predictions_path = bt_dir / _bt.PREDICTIONS_FILE
        backtest_dir = bt_dir

    # 1. Hash cleaned dataset
    sha256_hash = hashlib.sha256(dataset_path.read_bytes()).hexdigest()
    
    # 2. Load dataset
    raw = pd.read_csv(dataset_path, low_memory=False)
    raw["_date"] = pd.to_datetime(raw["Date"], format="mixed")
    raw = raw.sort_values("_date").reset_index(drop=True)
    raw["_target_model_mn_kg"] = raw["TB_Total_Exports_model_mn_kg"]
    
    series = raw.set_index("_date")["_target_model_mn_kg"].dropna()
    data_cutoff_str = series.index[-1].strftime("%Y-%m-%d")
    
    # 3. Fit ETS on full series (stored for reference; serving refits at each forecast origin)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if ets_spec == ETS_SPEC_STATESPACE:
            from statsmodels.tsa.statespace.exponential_smoothing import ExponentialSmoothing as _SSES

            ets_fit = _SSES(calendar_series(series).to_numpy(float), trend=True, seasonal=12,
                            initialization_method="estimated").fit(disp=False, maxiter=200)
            ets_fit.remove_data()
        else:
            ets_fit = _fit_legacy_ets_full(series)

    # 4. Fit XGBoost on full feature engineered frame
    try:
        from feature_engineering import build_forecast_features
    except ImportError:  # imported as part of the `training` package
        from training.feature_engineering import build_forecast_features
    if feature_spec == FEATURE_SPEC_V2:
        frame = build_training_frame_v2(series, HORIZON)   # same per-origin function used at serving time
    else:
        frame, _ = build_forecast_features(raw.set_index("_date"), HORIZON)
    
    missing_feats = set(SELECTED_FEATURES) - set(frame.columns)
    if missing_feats:
        raise ValueError(f"Required features missing from frame: {missing_feats}")
        
    usable = frame.dropna(subset=["_label"])
    xgb_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
        ("model", XGBRegressor(
            n_estimators=160,
            max_depth=2,
            learning_rate=0.05,
            subsample=0.9,
            colsample_bytree=0.9,
            objective="reg:squarederror",
            random_state=42,
            n_jobs=1,
        )),
    ])
    xgb_pipeline.fit(usable[SELECTED_FEATURES], usable["_label"])

    # 5. Load empirical quantiles from backtest predictions
    interval_source_sha256 = hashlib.sha256(backtest_predictions_path.read_bytes()).hexdigest()
    df_pred = pd.read_csv(backtest_predictions_path)
    errs = (df_pred["actual"] - df_pred["combo_mean_xgb"]).dropna().to_numpy()
    q05, q10, q25, q75, q90, q95 = np.percentile(errs, [5, 10, 25, 75, 90, 95])
    empirical_quantiles = {
        "q05": float(q05),
        "q10": float(q10),
        "q25": float(q25),
        "q75": float(q75),
        "q90": float(q90),
        "q95": float(q95),
    }

    # 6. Save Model Bundle
    model_bundle = {
        "version": version,
        "ets_spec": ets_spec,
        "feature_spec": feature_spec,
        "preprocessing_version": PREPROCESSING_VERSION_V2 if feature_spec == FEATURE_SPEC_V2 else PREPROCESSING_VERSION_LEGACY,
        "data_cutoff": data_cutoff_str,
        "features": SELECTED_FEATURES,
        "history_series": series,
        "ets_model_fit": ets_fit,
        "xgb_pipeline": xgb_pipeline,
        "empirical_quantiles": empirical_quantiles,
    }

    joblib.dump(model_bundle, model_file)
    print(f"Saved model bundle to {model_file}")

    # 7. Compile Metadata JSON with exact observed backtest coverage numbers
    bundle_preprocessing_version = model_bundle["preprocessing_version"]
    metadata = {
        "model_name": artifact_stem(version),
        "model_version": version,
        "model_architecture": "Ensemble Mean (Seasonal Mean 3yr, ETS(A,A,A), XGBoost)",
        "training_date_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "data_cutoff_date": data_cutoff_str,
        "cleaned_data_sha256": sha256_hash,
        "interval_source_sha256": interval_source_sha256,
        "artifact_sha256": hashlib.sha256(model_file.read_bytes()).hexdigest(),
        "preprocessing_version": bundle_preprocessing_version,
        "ets_spec": ets_spec,
        "feature_spec": feature_spec,
        "ensemble_weights": dict(ENSEMBLE_WEIGHTS),
        "backtest_metrics_note": (
            "Backtest metrics and interval coverage below are inherited from the v1 champion protocol "
            "and were NOT recomputed for this version."
        ),
        "features": SELECTED_FEATURES,
        "hyperparameters": {
            "xgboost": {
                "n_estimators": 160,
                "max_depth": 2,
                "learning_rate": 0.05,
                "subsample": 0.9,
                "colsample_bytree": 0.9,
                "objective": "reg:squarederror",
                "random_state": 42,
                "n_jobs": 1,
            },
            "ets": {
                "error": "add",
                "trend": "add",
                "seasonal": "add",
                "seasonal_periods": 12,
            },
            "seasonal_mean_3yr": {
                "window_years": 3,
                "aggregation": "mean",
            },
        },
        "backtest_metrics": {
            "evaluation_protocol": "Direct 12-month-ahead rolling origin (2012-2024, 152 origins)",
            "n_origins": 152,
            "mae": 1.734264712050597,
            "rmse": 2.236599057130248,
            "mape_pct": 8.04955161545447,
            "bias_mn_kg": 0.7476622873203896,
        },
        "interval_calibration": {
            "variant": "a_expanding_window_empirical_quantiles",
            "empirical_signed_error_quantiles": empirical_quantiles,
            "observed_backtest_coverage": {
                "nominal_80_overall_pct": 67.90123456790124,
                "nominal_80_test_phase_pct": 60.86956521739131,
                "nominal_90_test_phase_pct": 78.26086956521739,
                "nominal_50_overall_pct": 51.85185185185185,
                "nominal_50_test_phase_pct": 39.130434782608695,
            },
            "selection_window_2018_2022": {
                "n": 58,
                "nominal_50_pct": {
                    "observed_coverage_pct": 56.89655172413793,
                    "avg_width_mn_kg": 2.629817757989912,
                    "pinball_loss": 0.695313,
                },
                "nominal_80_pct": {
                    "observed_coverage_pct": 70.6896551724138,
                    "avg_width_mn_kg": 4.625983796349377,
                    "pinball_loss": 0.415232,
                },
                "nominal_90_pct": {
                    "observed_coverage_pct": 79.3103448275862,
                    "avg_width_mn_kg": 5.470972,
                    "pinball_loss": 0.275527,
                },
            },
            "held_out_test_2023_2024": {
                "n": 23,
                "nominal_50_pct": {
                    "observed_coverage_pct": 39.130434782608695,
                    "avg_width_mn_kg": 2.539203350087989,
                    "pinball_loss": 0.858298,
                },
                "nominal_80_pct": {
                    "observed_coverage_pct": 60.86956521739131,
                    "avg_width_mn_kg": 4.937683937860098,
                    "pinball_loss": 0.499089,
                },
                "nominal_90_pct": {
                    "observed_coverage_pct": 78.26086956521739,
                    "avg_width_mn_kg": 6.227293,
                    "pinball_loss": 0.322026,
                },
            },
            "overall_2018_2024": {
                "n": 81,
                "nominal_50_observed_coverage_pct": 51.85185185185185,
                "nominal_50_avg_width_mn_kg": 2.604087719765799,
                "nominal_80_observed_coverage_pct": 67.90123456790124,
                "nominal_80_avg_width_mn_kg": 4.714491034088273,
            },
        },
        "known_limitations": [
            "Direct 12-month model: forecasts for target month T are produced from origin T - 12 months (horizon = 12 months).",
            "With historical data through 2024-12, target months up to 2025-12 are forecastable. Targets up to data_end + 12 months become available only when fresh actuals are appended or the model is updated.",
            "Prediction intervals assume historical error distributions. During macroeconomic shocks or unprecedented supply disruptions (such as 2021-2022), realized coverage may drop below nominal targets.",
            "Export volumes are in million kilograms (mn_kg); negative predictions are bounded at zero.",
        ],
    }

    if ets_spec == ETS_SPEC_STATESPACE:
        metadata["model_architecture"] = (
            "Ensemble Mean (Seasonal Mean 3yr, calendar-aligned state-space ETS (additive trend/seasonal, m=12), XGBoost)")
        metadata["hyperparameters"]["ets"] = {
            "implementation": "statsmodels.tsa.statespace.exponential_smoothing.ExponentialSmoothing",
            "trend": True, "damped_trend": False, "seasonal": 12, "initialization_method": "estimated",
            "missing_months": "kept as NaN (Kalman filter); no values fabricated",
        }
    if feature_spec == FEATURE_SPEC_V2:
        metadata["feature_definitions"] = (
            "target_lag_1=y[t-1]; target_lag_12=y[t-12]; target_rolling_std_6=std(y[t-6..t-1]); "
            "target_change_1=y[t]-y[t-1]; target_pct_change_1=change/y[t-1]; calendar lookups, NaN for missing months. "
            "Training and serving share training/m1_features.origin_feature_row."
        )
    if backtest_summary is not None:
        ens = backtest_summary["ensemble"]["overall"]
        metadata.pop("backtest_metrics_note", None)
        if backtest_dir is not None:
            metadata["backtest_dir"] = str(Path(backtest_dir).resolve().relative_to(Path(__file__).resolve().parent)).replace("\\", "/")
            metadata["backtest_protocol_version"] = backtest_summary.get("protocol_version")
            metadata["backtest_dataset_sha256"] = backtest_summary.get("dataset_sha256")
        metadata["backtest_metrics"] = {
            "evaluation_protocol": backtest_summary["protocol"],
            "n_origins": backtest_summary["n_origins"],
            "mae": ens["mae"], "rmse": ens["rmse"], "mape_pct": ens["mape"], "bias_mn_kg": ens["bias"],
            "wape_pct": ens["wape_pct"],
            "by_phase": {ph: backtest_summary["ensemble"][ph] for ph in ("pre_validation", "validation", "test")},
            "source_label": backtest_summary["label"],
            "backtest_predictions_sha256": interval_source_sha256,
        }
        iv = backtest_summary["intervals"]
        metadata["interval_calibration"] = {
            "variant": "a_expanding_window_empirical_quantiles",
            "empirical_signed_error_quantiles": empirical_quantiles,
            "observed_backtest_coverage": {
                "overall_2018_2024": iv["overall_2018_2024"], "test_2023_2024": iv["test_2023_2024"],
            },
            "source": "candidate backtest (same protocol as run_backtest_v2)",
        }
    with open(metadata_file, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    print(f"Saved metadata to {metadata_file}")

    return model_file, metadata_file


if __name__ == "__main__":
    train_champion_model()
