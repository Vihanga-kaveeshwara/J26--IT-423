"""Driver-aware feature pipeline for M1 candidate v1.4.0 (feature spec ``origin_features/3``, driver spec ``driver_spec/1``).

This module is ADDITIVE: ``m1_features.py`` (spec ``origin_features/2``, used by v1.3.0) is not touched.

Notation: forecast origin ``t`` (the target month is ``t + 12``; direct forecasting). A driver value for month ``m`` is
usable at origin ``t`` only if ``m <= t - lag`` (publication delay). Features therefore never read a driver value dated
after ``t - lag``. A value that is not available is NEVER invented: the feature is NaN and the (training-fitted) median
imputer supplies the training median -- the same behaviour in training and serving -- and the API reports the feature as
``unavailable_defaulted_to_training_median``.

Drivers included in the candidate (valid independent sources only):
  fx_usd_lkr   Federal Reserve G.5 (monthly average of daily noon NY buying rates), via FRED EXSLUS; lag 1 month
  oni_anomaly  NOAA CPC Oceanic Nino Index (3-month running mean, centred month); lag 2 months

Drivers deliberately NOT in the candidate (see reports/m1_v1_4_0_driver_candidate/DRIVER_PROVENANCE_AND_AVAILABILITY.md):
rainfall, Colombo auction prices (project columns are synthetic / unharmonised), buyer-country demand (no valid
independent source; CT_kg_* are Sri Lankan EXPORTS to destinations, not demand).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

FEATURE_SPEC_V3 = "origin_features/3"
DRIVER_SPEC = "driver_spec/1"
PREPROCESSING_VERSION_V3 = "median-imputer-add-indicator/3"
OFF = pd.DateOffset

# Training rows start where every driver feature exists with data from the single consistent source (G.5 from 2000-01:
# the 12-month FX change needs t-13 >= 2000-01 -> first origin 2001-02). Earlier rows are dropped, never imputed.
FIRST_FULL_DRIVER_ORIGIN = pd.Timestamp("2001-02-01")


@dataclass(frozen=True)
class DriverDef:
    name: str
    lag_months: int
    unit: str
    valid_min: float
    valid_max: float
    source: str
    source_note: str


DRIVERS: dict[str, DriverDef] = {
    "fx_usd_lkr": DriverDef(
        "fx_usd_lkr", 1, "LKR per USD (monthly average)", 20.0, 2000.0,
        "Federal Reserve Board G.5 via FRED EXSLUS",
        "Monthly average of daily noon buying rates in New York; verified against federalreserve.gov (6/6 values)."),
    "oni_anomaly": DriverDef(
        "oni_anomaly", 2, "deg C (3-month running mean Nino-3.4 anomaly, centred month)", -4.0, 4.0,
        "NOAA CPC oni.ascii.txt (ERSSTv6)",
        "Value for centred month m is first published after month m+1 ends; 2-month lag is conservative."),
}

# feature -> (driver, lags in months relative to the ORIGIN of the raw driver values it reads)
DRIVER_FEATURES: dict[str, tuple[str, tuple[int, ...]]] = {
    "fx_logchg_3m": ("fx_usd_lkr", (1, 4)),        # ln(FX[t-1] / FX[t-4])
    "fx_logchg_12m": ("fx_usd_lkr", (1, 13)),      # ln(FX[t-1] / FX[t-13])
    "oni_latest": ("oni_anomaly", (2,)),           # ONI[t-2]
    "oni_chg_3m": ("oni_anomaly", (2, 5)),         # ONI[t-2] - ONI[t-5]
}
DRIVER_FEATURE_NAMES = list(DRIVER_FEATURES)

FEATURE_DESCRIPTIONS = {
    "fx_logchg_3m": "ln(FX[t-1]/FX[t-4]) - 3-month log change of the LKR/USD monthly average, latest month t-1",
    "fx_logchg_12m": "ln(FX[t-1]/FX[t-13]) - 12-month log change, latest month t-1",
    "oni_latest": "ONI[t-2] - latest ONI value available at the origin (2-month publication lag)",
    "oni_chg_3m": "ONI[t-2] - ONI[t-5] - 3-month change of ONI",
}

TARGET_HISTORY_FEATURES = ["target_lag_1", "target_lag_12", "target_rolling_std_6", "target_change_1", "target_pct_change_1"]
CALENDAR_FEATURES = ["target_month", "target_month_sin", "target_month_cos"]

STATUS_HISTORICAL = "historical"
STATUS_SCENARIO = "user_scenario"
STATUS_MISSING = "unavailable_defaulted_to_training_median"


class DriverInputError(ValueError):
    """Invalid or unavailable (future / out-of-range) driver input."""


def feature_groups(features: list[str]) -> dict[str, str]:
    """Feature -> group (target_history | calendar | driver:<driver>)."""
    out: dict[str, str] = {}
    for f in features:
        if f in DRIVER_FEATURES:
            out[f] = f"driver:{DRIVER_FEATURES[f][0]}"
        elif f in CALENDAR_FEATURES:
            out[f] = "calendar"
        else:
            out[f] = "target_history"
    return out


def feature_lag_table(features: list[str]) -> dict[str, dict[str, Any]]:
    t: dict[str, dict[str, Any]] = {}
    for f in features:
        if f in DRIVER_FEATURES:
            drv, lags = DRIVER_FEATURES[f]
            t[f] = {"group": f"driver:{drv}", "driver": drv, "lags_months_before_origin": list(lags),
                    "availability_lag_months": DRIVERS[drv].lag_months, "definition": FEATURE_DESCRIPTIONS[f]}
        else:
            t[f] = {"group": feature_groups([f])[f], "driver": None}
    return t


def availability_limit(driver: str, origin: pd.Timestamp) -> pd.Timestamp:
    """Latest month whose value of ``driver`` is available at ``origin`` (month m usable iff m <= origin - lag)."""
    return pd.Timestamp(origin) - OFF(months=DRIVERS[driver].lag_months)


def load_driver_history(candidate_dir: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Monthly driver table (index = month start; columns fx_usd_lkr, oni_anomaly) from the verified candidate CSVs."""
    import hashlib

    fx_p = Path(candidate_dir) / "fx_fed_g5_exslus_2000_2026.csv"
    oni_p = Path(candidate_dir) / "oni_noaa_cpc_2000_2026.csv"
    fx = pd.read_csv(fx_p); fx["month"] = pd.to_datetime(fx["month"])
    oni = pd.read_csv(oni_p); oni["centred_month"] = pd.to_datetime(oni["centred_month"])
    df = pd.concat([fx.set_index("month")["usd_lkr"].rename("fx_usd_lkr"),
                    oni.set_index("centred_month")["oni_anomaly_c"].rename("oni_anomaly")], axis=1).sort_index()
    meta = {"fx_file": fx_p.name, "fx_sha256": hashlib.sha256(fx_p.read_bytes()).hexdigest(),
            "oni_file": oni_p.name, "oni_sha256": hashlib.sha256(oni_p.read_bytes()).hexdigest(),
            "fx_last_month": fx["month"].max().strftime("%Y-%m"), "oni_last_centred_month": oni["centred_month"].max().strftime("%Y-%m")}
    return df, meta


def _value_at(drv: pd.DataFrame, overrides: dict[tuple[str, pd.Timestamp], float], driver: str, month: pd.Timestamp):
    """(value, status). Scenario override wins; then stored history; else (NaN, missing). Never interpolates."""
    key = (driver, month)
    if key in overrides:
        return float(overrides[key]), STATUS_SCENARIO
    if driver in drv.columns and month in drv.index and pd.notna(drv.at[month, driver]):
        return float(drv.at[month, driver]), STATUS_HISTORICAL
    return float("nan"), STATUS_MISSING


def validate_driver_overrides(overrides: dict[tuple[str, pd.Timestamp], float], origin: pd.Timestamp, target_month: str) -> None:
    """Reject unknown drivers, out-of-range values and any value dated after the availability limit at ``origin``."""
    for (driver, month), value in overrides.items():
        if driver not in DRIVERS:
            raise DriverInputError(f"Unknown driver '{driver}'. Supported: {sorted(DRIVERS)}.")
        d = DRIVERS[driver]
        if not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            raise DriverInputError(f"Driver '{driver}' value for {month:%Y-%m} must be a finite number.")
        if not (d.valid_min <= float(value) <= d.valid_max):
            raise DriverInputError(
                f"Driver '{driver}' value {value} for {month:%Y-%m} is outside the plausible range [{d.valid_min}, {d.valid_max}] ({d.unit}).")
        limit = availability_limit(driver, origin)
        if month > limit:
            raise DriverInputError(
                f"Driver '{driver}' value for {month:%Y-%m} would not be available at forecast origin {origin:%Y-%m} for target "
                f"{target_month}: its publication lag is {d.lag_months} month(s), so the latest usable month is {limit:%Y-%m}. "
                f"Future driver values are not accepted.")


def driver_feature_row(
    drv: pd.DataFrame, origin: pd.Timestamp, overrides: dict[tuple[str, pd.Timestamp], float] | None = None
) -> tuple[dict[str, float], list[dict[str, Any]]]:
    """Driver features at ``origin`` using only values with month <= origin - lag, plus a per-feature audit record."""
    overrides = overrides or {}
    feats: dict[str, float] = {}
    info: list[dict[str, Any]] = []
    for name, (driver, lags) in DRIVER_FEATURES.items():
        months = [pd.Timestamp(origin) - OFF(months=k) for k in lags]
        limit = availability_limit(driver, origin)
        # By construction every lag >= availability lag; assert so a future edit cannot introduce leakage.
        assert all(m <= limit for m in months), (name, months, limit)
        vals, stats = zip(*[_value_at(drv, overrides, driver, m) for m in months])
        if name in ("fx_logchg_3m", "fx_logchg_12m"):
            ok = all(np.isfinite(v) and v > 0 for v in vals)
            value = float(np.log(vals[0] / vals[1])) if ok else float("nan")
        elif name == "oni_latest":
            value = float(vals[0]) if np.isfinite(vals[0]) else float("nan")
        else:  # oni_chg_3m
            value = float(vals[0] - vals[1]) if all(np.isfinite(v) for v in vals) else float("nan")
        feats[name] = value
        if np.isnan(value):
            status = STATUS_MISSING
        elif STATUS_SCENARIO in stats:
            status = STATUS_SCENARIO
        else:
            status = STATUS_HISTORICAL
        info.append({
            "feature": name, "driver": driver, "value": None if np.isnan(value) else value, "status": status,
            "availability_limit_month": limit.strftime("%Y-%m"),
            "source_values": [{"month": m.strftime("%Y-%m"), "value": None if np.isnan(v) else float(v), "status": s}
                              for m, v, s in zip(months, vals, stats)],
        })
    return feats, info


def build_driver_columns(drv: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Driver feature columns for every origin in ``index`` (training/backtest); same function as serving."""
    rows = [driver_feature_row(drv, ts)[0] for ts in index]
    return pd.DataFrame(rows, index=index)[DRIVER_FEATURE_NAMES]
