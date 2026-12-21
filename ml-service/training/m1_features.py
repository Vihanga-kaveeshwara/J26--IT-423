"""Single source of truth for XGBoost feature semantics at a forecast origin (feature spec ``origin_features/2``).

Notation: the forecast origin is month ``t``; ``y[k]`` is the observed monthly export volume (mn kg) of calendar
month ``k`` (NaN when that month is missing in the source data). The target month is ``t + horizon``.

Intended meaning of every feature at origin ``t`` (these are the definitions the model was SELECTED and
BACKTESTED under in the original training frame; training and serving now share this one implementation):

  target_lag_1          y[t-1]                       the month BEFORE the origin (pure calendar lag, not y[t])
  target_lag_12         y[t-12]                      same calendar month one year before the origin
  target_rolling_std_6  std(y[t-6..t-1], ddof=1)     the six months before the origin; NaN unless all six exist
  target_change_1       y[t] - y[t-1]                the latest observed month-on-month change (uses the origin month)
  target_pct_change_1   (y[t]-y[t-1]) / y[t-1]       NaN when y[t-1] is 0/missing
  target_month          month number of t + horizon  1..12
  target_month_sin/cos  sin/cos(2*pi*month/12)

Lookups are CALENDAR based (by month), never positional: a missing month yields NaN (handled by the fitted median
imputer + missing indicators, exactly as in training) and never shifts the window onto earlier months.

The legacy serving logic (feature spec ``legacy``, used by the frozen v1 artifact) is preserved in
``legacy_origin_features`` so v1 forecasts do not change.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

FEATURE_SPEC_LEGACY = "legacy"
FEATURE_SPEC_V2 = "origin_features/2"
PREPROCESSING_VERSION_LEGACY = "median-imputer-add-indicator/1"
PREPROCESSING_VERSION_V2 = "median-imputer-add-indicator/2"

FEATURES = [
    "target_lag_1",
    "target_lag_12",
    "target_rolling_std_6",
    "target_change_1",
    "target_pct_change_1",
    "target_month",
    "target_month_sin",
    "target_month_cos",
]


def calendar_series(series: pd.Series) -> pd.Series:
    """Reindex to a gap-free monthly calendar (month starts); missing months become NaN (never filled)."""
    s = series.sort_index()
    return s.reindex(pd.date_range(s.index[0], s.index[-1], freq="MS"))


def _at(cal: pd.Series, ts: pd.Timestamp) -> float:
    return float(cal.loc[ts]) if ts in cal.index and pd.notna(cal.loc[ts]) else float("nan")


def origin_feature_row(cal: pd.Series, origin: pd.Timestamp, horizon: int = 12) -> dict[str, float]:
    """Features at ``origin`` computed from observations dated <= origin only (calendar-aware)."""
    off = pd.DateOffset
    y0 = _at(cal, origin)
    y1 = _at(cal, origin - off(months=1))
    y12 = _at(cal, origin - off(months=12))
    prior6 = np.array([_at(cal, origin - off(months=k)) for k in range(1, 7)], dtype=float)
    std6 = float(np.std(prior6, ddof=1)) if np.isfinite(prior6).all() else float("nan")
    change = y0 - y1 if np.isfinite(y0) and np.isfinite(y1) else float("nan")
    pct = change / y1 if np.isfinite(change) and y1 != 0 and np.isfinite(y1) else float("nan")
    month = (origin + off(months=horizon)).month
    return {
        "target_lag_1": y1,
        "target_lag_12": y12,
        "target_rolling_std_6": std6,
        "target_change_1": change,
        "target_pct_change_1": pct,
        "target_month": float(month),
        "target_month_sin": float(np.sin(2 * np.pi * month / 12)),
        "target_month_cos": float(np.cos(2 * np.pi * month / 12)),
    }


def build_training_frame_v2(series: pd.Series, horizon: int = 12) -> pd.DataFrame:
    """Training frame built by calling the SAME per-origin function used at serving time."""
    cal = calendar_series(series)
    rows = [origin_feature_row(cal, ts, horizon) for ts in cal.index]
    frame = pd.DataFrame(rows, index=cal.index)
    label_dates = frame.index + pd.DateOffset(months=horizon)
    frame["_label_date"] = label_dates
    frame["_label"] = cal.reindex(label_dates).to_numpy()
    frame["_target_model_mn_kg"] = cal.to_numpy()
    return frame


def legacy_origin_features(origin_history: pd.Series, origin: pd.Timestamp, target_date: pd.Timestamp) -> dict[str, float]:
    """Verbatim legacy serving logic (frozen v1 behaviour; positional lookups, y[t] used as lag_1)."""
    origin_val = float(origin_history.loc[origin])
    lag_12_dt = origin - pd.DateOffset(months=12)
    lag_12_val = float(origin_history.loc[lag_12_dt]) if lag_12_dt in origin_history.index else origin_val

    past_6 = origin_history.iloc[-6:].to_numpy(float)
    rolling_std_6 = float(np.std(past_6, ddof=1)) if len(past_6) >= 2 else 0.0

    prev_val = float(origin_history.iloc[-2]) if len(origin_history) >= 2 else origin_val
    change_1 = origin_val - prev_val
    pct_change_1 = (change_1 / prev_val) if prev_val != 0 else 0.0

    tgt_m = target_date.month
    return {
        "target_lag_1": origin_val,
        "target_lag_12": lag_12_val,
        "target_rolling_std_6": rolling_std_6,
        "target_change_1": change_1,
        "target_pct_change_1": pct_change_1,
        "target_month": tgt_m,
        "target_month_sin": float(np.sin(2 * np.pi * tgt_m / 12)),
        "target_month_cos": float(np.cos(2 * np.pi * tgt_m / 12)),
    }
