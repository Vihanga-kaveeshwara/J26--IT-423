"""Component-level explanations for the M1 equal-weight ensemble.

Three DIFFERENT kinds of explanation are produced and must not be conflated:

1. ``weighted_component_contributions`` - exact arithmetic split of the ensemble forecast:
   ensemble = sum_i weight_i * component_i. NOT feature-level SHAP of the ensemble.
2. XGBoost TreeSHAP - feature attributions that explain ONLY the XGBoost component, on the
   13 transformed inputs (8 features + 5 missing-value indicators) exactly as the model sees them.
3. Seasonal-mean arithmetic terms and ETS state decomposition (level + h*trend + seasonal) -
   structural descriptions of those two components, not feature importances.
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import pandas as pd
from statsmodels.tsa.exponential_smoothing.ets import ETSModel

ETS_TOLERANCE = 1e-6
SHAP_ADDITIVITY_TOLERANCE = 1e-3  # XGBoost evaluates in float32
CONTRIBUTION_TOLERANCE = 1e-9


def merged_history(bundle: dict[str, Any], recent: pd.Series | None) -> pd.Series:
    """Same history merge as predict_direct_12m (copy; the bundle is never mutated)."""
    history = bundle["history_series"].copy()
    if recent is not None and len(recent) > 0:
        for dt, val in recent.items():
            history.loc[pd.Timestamp(dt)] = float(val)
    return history.sort_index()


def seasonal_mean_terms(history: pd.Series, target_date: pd.Timestamp, origin_history: pd.Series) -> dict[str, Any]:
    dates = [target_date - pd.DateOffset(months=k) for k in (12, 24, 36)]
    used = [d for d in dates if d in history.index and pd.notna(history.loc[d])]
    if used:
        w = 1.0 / len(used)
        terms = [
            {"month": d.strftime("%Y-%m"), "value_mn_kg": float(history.loc[d]), "weight": w,
             "contribution_mn_kg": w * float(history.loc[d])}
            for d in used
        ]
        return {
            "method": "exact_arithmetic_decomposition",
            "description": "Mean of the same calendar month 12, 24 and 36 months before the target (those available).",
            "terms": terms,
            "terms_used_count": len(terms),
            "terms_expected": 3,
            "missing_months": [d.strftime("%Y-%m") for d in dates if d not in used],
            "warning": (
                None if len(terms) == 3 else
                f"Only {len(terms)} of 3 same-month terms exist; the mean of the available terms is used (nothing is interpolated)."
            ),
            "prediction_mn_kg": float(sum(t["contribution_mn_kg"] for t in terms)),
            "fallback": None,
        }
    last = float(origin_history.iloc[-1])
    return {
        "method": "fallback_last_origin_value",
        "description": "No same-month history available; forecast falls back to the last observed value at the origin.",
        "terms": [{"month": origin_history.index[-1].strftime("%Y-%m"), "value_mn_kg": last, "weight": 1.0,
                   "contribution_mn_kg": last}],
        "terms_used_count": 0,
        "terms_expected": 3,
        "missing_months": [d.strftime("%Y-%m") for d in dates],
        "warning": "No same-month history exists; the seasonal component falls back to the last observed origin value.",
        "prediction_mn_kg": last,
        "fallback": "last_origin_value",
    }


def ets_statespace_decomposition(origin_history: pd.Series, fallback_value: float) -> dict[str, Any]:
    """Calendar-aligned state-space ES: refit at the origin and decompose the h=12 forecast.

    State layout (statsmodels): [irregular, level, trend, seasonal_0..seasonal_11]. For h=12 the forecast is
    level + 12*trend + seasonal_0 of the filtered state at the origin; verified numerically, else descriptive only.
    """
    from statsmodels.tsa.statespace.exponential_smoothing import ExponentialSmoothing as _SSES

    try:
        cal = origin_history.sort_index()
        cal = cal.reindex(pd.date_range(cal.index[0], cal.index[-1], freq="MS"))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = _SSES(cal.to_numpy(float), trend=True, seasonal=12, initialization_method="estimated").fit(
                disp=False, maxiter=200)
            forecast_12 = float(np.asarray(fit.forecast(12))[-1])
    except Exception as exc:
        return {
            "method": "fallback_to_seasonal_mean",
            "scope": "State-space ETS fit failed at this origin; the ETS component equals the seasonal-mean component.",
            "prediction_mn_kg": float(fallback_value), "fit_error": str(exc), "decomposition": None,
        }
    state = np.asarray(fit.filtered_state)[:, -1]
    level, trend, seasonal = float(state[1]), float(state[2]), float(state[3])
    reconstructed = level + 12 * trend + seasonal
    err = abs(reconstructed - forecast_12)
    exact = err <= ETS_TOLERANCE
    return {
        "method": "ets_state_decomposition" if exact else "ets_states_descriptive",
        "scope": (
            "Exact additive decomposition of the calendar-aligned state-space ETS forecast: level + horizon*trend + seasonal."
            if exact else
            "Descriptive state-space ETS states only; reconstruction did not match the forecast within tolerance."
        ),
        "prediction_mn_kg": forecast_12,
        "decomposition": {
            "horizon_months": 12, "level_mn_kg": level, "trend_per_month_mn_kg": trend,
            "trend_contribution_mn_kg": 12 * trend, "seasonal_mn_kg": seasonal,
            "reconstructed_mn_kg": reconstructed, "abs_reconstruction_error": err,
            "tolerance": ETS_TOLERANCE, "exact_reconstruction": exact,
        },
        "implementation": "statsmodels statespace ExponentialSmoothing; missing calendar months kept as NaN",
    }


def ets_decomposition(origin_history: pd.Series, fallback_value: float, ets_spec: str = "legacy") -> dict[str, Any]:
    """Refit ETS at the origin exactly as prediction does and decompose the h=12 forecast."""
    if ets_spec == "statespace_nan/1":
        return ets_statespace_decomposition(origin_history, fallback_value)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = ETSModel(
                origin_history.to_numpy(float), error="add", trend="add", seasonal="add", seasonal_periods=12,
            ).fit(disp=False, maxiter=100)
            forecast_12 = float(np.asarray(fit.forecast(steps=12))[-1])
    except Exception as exc:  # mirrors the prediction fallback
        return {
            "method": "fallback_to_seasonal_mean",
            "scope": "ETS fit failed at this origin; the ETS component equals the seasonal-mean component.",
            "prediction_mn_kg": float(fallback_value),
            "fit_error": str(exc),
            "decomposition": None,
        }
    state = np.asarray(fit.states)[-1]
    level, trend, seasonal = float(state[0]), float(state[1]), float(state[2])
    horizon = 12
    reconstructed = level + horizon * trend + seasonal
    err = abs(reconstructed - forecast_12)
    exact = err <= ETS_TOLERANCE
    return {
        "method": "ets_state_decomposition" if exact else "ets_states_descriptive",
        "scope": (
            "Exact additive decomposition of the ETS forecast: level + horizon*trend + seasonal."
            if exact else
            "Descriptive ETS states only; reconstruction did not match the forecast within tolerance."
        ),
        "prediction_mn_kg": forecast_12,
        "decomposition": {
            "horizon_months": horizon,
            "level_mn_kg": level,
            "trend_per_month_mn_kg": trend,
            "trend_contribution_mn_kg": horizon * trend,
            "seasonal_mn_kg": seasonal,
            "reconstructed_mn_kg": reconstructed,
            "abs_reconstruction_error": err,
            "tolerance": ETS_TOLERANCE,
            "exact_reconstruction": exact,
        },
        "smoothing_parameters": {
            "alpha": float(fit.smoothing_level), "beta": float(fit.smoothing_trend),
            "gamma": float(fit.smoothing_seasonal),
        },
    }


def xgboost_tree_shap(
    explainer: Any,
    xgb_pipeline: Any,
    feature_names: list[str],
    feature_values: list[float],
    prediction: float,
) -> dict[str, Any]:
    """TreeSHAP on the actual 13 transformed model inputs (post-imputer, incl. missing indicators)."""
    model = xgb_pipeline.named_steps["model"]
    x = np.asarray([feature_values], dtype=float)
    if x.shape[1] != model.n_features_in_ or len(feature_names) != x.shape[1]:
        raise ValueError("Transformed inputs do not match the XGBoost model input width.")
    shap_values = np.asarray(explainer.shap_values(x))[0]
    base = float(np.ravel(explainer.expected_value)[0])
    total = base + float(shap_values.sum())
    model_pred = float(model.predict(x)[0])
    err = abs(total - model_pred)
    if err > SHAP_ADDITIVITY_TOLERANCE:
        raise ValueError(f"SHAP additivity violated: base+sum={total:.6f} vs model={model_pred:.6f}")
    return {
        "method": "TreeSHAP (shap.TreeExplainer on the XGBoost step)",
        "scope": "Explains ONLY the XGBoost component, not the full ensemble.",
        "output_space": "raw model output (million kg)",
        "base_value_mn_kg": base,
        "prediction_mn_kg": model_pred,
        "feature_names": list(feature_names),
        "feature_values": [float(v) for v in feature_values],
        "shap_values": [float(v) for v in shap_values],
        "additivity": {
            "base_plus_sum_shap_mn_kg": total,
            "abs_error": err,
            "tolerance": SHAP_ADDITIVITY_TOLERANCE,
            "matches_stored_prediction": abs(model_pred - prediction) <= 1e-4,
        },
    }


def weighted_component_contributions(
    weights: dict[str, float], components: dict[str, float]
) -> dict[str, Any]:
    rows = [
        {"component": name, "forecast_mn_kg": float(components[name]), "weight": float(weights[name]),
         "contribution_mn_kg": float(weights[name]) * float(components[name])}
        for name in ("seasonal_mean_3yr", "ets", "xgboost")
    ]
    total = float(sum(r["contribution_mn_kg"] for r in rows))
    return {
        "scope": "Exact component-level split: ensemble forecast = sum(weight x component forecast). "
                 "This is NOT feature-level SHAP of the whole ensemble.",
        "components": rows,
        "sum_contributions_mn_kg": total,
    }


def group_shap(feature_names: list[str], shap_values: list[float], feature_groups: dict[str, str], xgb_weight: float) -> dict[str, Any]:
    """Sum TreeSHAP values by feature group (target_history / calendar / driver:<name>); missing-indicator columns
    ``missing_<feature>`` are attributed to the group of ``<feature>``.

    Scope: the values explain the XGBoost component only. Because the ensemble is the equal-weight mean of seasonal mean,
    ETS and XGBoost and only the XGBoost term depends on the features, ``ensemble_scaled_mn_kg`` (= weight x SHAP) is the exact
    contribution of that group to the ensemble forecast relative to the XGBoost base value - it is NOT SHAP of the whole ensemble.
    """
    sums: dict[str, float] = {}
    for name, v in zip(feature_names, shap_values):
        base_name = name[len("missing_"):] if name.startswith("missing_") else name
        g = feature_groups.get(base_name, "other")
        sums[g] = sums.get(g, 0.0) + float(v)
    return {
        "scope": "XGBoost component only (not the full ensemble)",
        "xgboost_group_shap_mn_kg": sums,
        "xgboost_weight_in_ensemble": float(xgb_weight),
        "ensemble_scaled_mn_kg": {g: xgb_weight * v for g, v in sums.items()},
    }
