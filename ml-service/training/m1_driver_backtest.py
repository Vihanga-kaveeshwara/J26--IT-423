"""Driver-aware rolling-origin backtest for the v1.4.0 candidate (research; additive, does not alter m1_backtest.py).

Protocol identical to ``run_backtest_v2/protocol-1`` used for v1.3.0: targets 2012-01..2024-12, direct h=12, origin =
target-12, origins/targets with a missing observation skipped (-> same 152 origins), per-origin XGBoost refit on rows with
label date <= origin, ETS state-space + 3-year seasonal mean unchanged, intervals from causal past errors (2018+).
The ONLY differences between arms are extra XGBoost input columns. Training rows start at the first origin where every
driver feature exists (2001-02) for EVERY arm including the control, so no driver column ever has a missing value and no
driver missing-indicator exists (removes the availability artefact found in experiment v1).
"""

from __future__ import annotations

import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE))

from training import m1_drivers as D  # noqa: E402
from training.m1_backtest import DATASET, HORIZON, load_series, phase_of  # noqa: E402
from training.m1_features import FEATURES, build_training_frame_v2, calendar_series, origin_feature_row  # noqa: E402
from training.m1_train import ets_statespace_forecast  # noqa: E402

OFF = pd.DateOffset
FX_COLS = ["fx_logchg_3m", "fx_logchg_12m"]
ONI_COLS = ["oni_latest", "oni_chg_3m"]
CANDIDATE_ARM = "FX_ONI"
# Pre-specified placebo shifts (months), fixed before any v1.4.0 run (same as experiment v2 design).
FX_SHIFTS = [-150, -110, -70, -30, 30, 70, 110, 150]
ONI_SHIFTS = [-100, -50, 50, 100]
PAIR_SHIFTS = [(-110, -50), (-30, 50), (70, -100), (150, 100)]


def make_xgb_pipeline() -> Pipeline:
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
        ("model", XGBRegressor(n_estimators=160, max_depth=2, learning_rate=0.05, subsample=0.9, colsample_bytree=0.9,
                               objective="reg:squarederror", random_state=42, n_jobs=1)),
    ])


def roll_driver(drv: pd.DataFrame, col: str, k: int) -> pd.DataFrame:
    out = drv.copy(); out[col] = np.roll(drv[col].to_numpy(), k); return out


def build_arms(drv: pd.DataFrame, include_placebos: bool = True) -> dict[str, dict]:
    """arm -> {cols, drv}. 'cols' are extra XGBoost inputs; 'drv' the driver table used to compute them."""
    arms: dict[str, dict] = {
        "A_restricted": {"cols": [], "drv": drv}, "FX": {"cols": FX_COLS, "drv": drv}, "ONI": {"cols": ONI_COLS, "drv": drv},
        "FX_ONI": {"cols": FX_COLS + ONI_COLS, "drv": drv},
        "T_step": {"cols": ["step_2015_02"], "drv": drv},
    }
    if include_placebos:
        for k in FX_SHIFTS: arms[f"PL_FX_{k:+d}"] = {"cols": FX_COLS, "drv": roll_driver(drv, "fx_usd_lkr", k)}
        for k in ONI_SHIFTS: arms[f"PL_ONI_{k:+d}"] = {"cols": ONI_COLS, "drv": roll_driver(drv, "oni_anomaly", k)}
        for a, b in PAIR_SHIFTS:
            arms[f"PL_FXONI_{a:+d}_{b:+d}"] = {"cols": FX_COLS + ONI_COLS, "drv": roll_driver(roll_driver(drv, "fx_usd_lkr", a), "oni_anomaly", b)}
    return arms


def _arm_frame(base: pd.DataFrame, arm: dict) -> pd.DataFrame:
    fr = base.copy()
    if any(c in D.DRIVER_FEATURE_NAMES for c in arm["cols"]):
        dc = D.build_driver_columns(arm["drv"], fr.index)
        for c in arm["cols"]:
            if c in dc.columns: fr[c] = dc[c]
    if "step_2015_02" in arm["cols"]:
        fr["step_2015_02"] = (fr.index >= pd.Timestamp("2015-02-01")).astype(float)
    return fr


def run_driver_backtest(drv: pd.DataFrame, dataset: Path = DATASET, arms: dict[str, dict] | None = None,
                        targets: set[str] | None = None, verbose: bool = True) -> pd.DataFrame:
    warnings.filterwarnings("ignore")
    series = load_series(dataset); cal = calendar_series(series)
    arms = arms or build_arms(drv)
    base = build_training_frame_v2(series, HORIZON)
    frames = {n: _arm_frame(base, a) for n, a in arms.items()}
    row_ok = base.index >= D.FIRST_FULL_DRIVER_ORIGIN
    rows = []; t0 = time.time()
    at = lambda ts: float(cal.loc[ts]) if ts in cal.index and pd.notna(cal.loc[ts]) else np.nan  # noqa: E731
    for year in range(2012, 2025):
        for month in range(1, 13):
            target = pd.Timestamp(f"{year}-{month:02d}-01")
            if targets is not None and target.strftime("%Y-%m") not in targets: continue
            origin = target - OFF(months=HORIZON)
            actual, oval = at(target), at(origin)
            if not (np.isfinite(actual) and np.isfinite(oval)): continue
            tm = (base.index <= origin) & (base["_label_date"] <= origin)
            if base[tm]["_label"].notna().sum() < 24: continue
            hist = series.loc[:origin].dropna()
            vals = [v for v in (at(d) for d in (origin, origin - OFF(months=12), origin - OFF(months=24))) if np.isfinite(v)]
            s3 = float(np.mean(vals)); ets = float(ets_statespace_forecast(hist))
            rb = origin_feature_row(cal.loc[:origin], origin, HORIZON)
            rec = {"forecast_year": year, "forecast_month": month, "target_date": target.strftime("%Y-%m"),
                   "origin_date": origin.strftime("%Y-%m"), "phase": phase_of(year), "actual": actual,
                   "seasonal_mean_3yr": s3, "ets": ets}
            for n, arm in arms.items():
                use = frames[n][tm & row_ok].dropna(subset=["_label"])
                feats = FEATURES + arm["cols"]
                pipe = make_xgb_pipeline(); pipe.fit(use[feats], use["_label"])
                r = dict(rb)
                if any(c in D.DRIVER_FEATURE_NAMES for c in arm["cols"]):
                    r.update(D.driver_feature_row(arm["drv"], origin)[0])
                if "step_2015_02" in arm["cols"]: r["step_2015_02"] = float(origin >= pd.Timestamp("2015-02-01"))
                xg = float(pipe.predict(pd.DataFrame([r])[feats])[0])
                rec[f"xgb_{n}"] = xg; rec[f"ens_{n}"] = float(np.mean([s3, ets, xg]))
                rec[f"ntrain_{n}"] = int(len(use))
            rows.append(rec)
    df = pd.DataFrame(rows)
    if CANDIDATE_ARM in arms:  # standard columns consumed by metrics_table / interval_eval / promotion gate
        df["xgboost_selected"] = df[f"xgb_{CANDIDATE_ARM}"]; df["combo_mean_xgb"] = df[f"ens_{CANDIDATE_ARM}"]
    if verbose:
        print(f"driver backtest: {len(df)} origins, {len(arms)} arms in {time.time()-t0:.0f}s")
    return df
