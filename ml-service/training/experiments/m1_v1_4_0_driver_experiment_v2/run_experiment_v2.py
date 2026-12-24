"""M1 v1.4.0 diagnostic experiment v2 (research only). Design: EXPERIMENT_DESIGN.md (frozen before running)."""
from __future__ import annotations
import json, sys, time, warnings
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor

HERE = Path(__file__).resolve().parent
TRAIN = HERE.parents[1]
sys.path.insert(0, str(TRAIN.parent)); sys.path.insert(0, str(TRAIN))
from training.m1_backtest import phase_of, load_series, DATASET, sha256_file  # noqa
import training.m1_backtest as bt  # noqa
from training.m1_features import FEATURES, build_training_frame_v2, calendar_series, origin_feature_row  # noqa
from training.m1_train import ets_statespace_forecast  # noqa

DRV = TRAIN / "dataset_candidates" / "m1_v1_4_0_drivers_v1"
OUT = HERE / "outputs"
H = 12
OFF = pd.DateOffset
ROW_START = pd.Timestamp("2001-02-01")     # first origin where all driver features exist
FIRST_ORIGIN = pd.Timestamp("2015-02-01")
FX_SH = [-150, -110, -70, -30, 30, 70, 110, 150]
ONI_SH = [-100, -50, 50, 100]
PAIR_SH = [(-110, -50), (-30, 50), (70, -100), (150, 100)]   # pre-specified in EXPERIMENT_DESIGN.md
FXC, ONC = ["fx_logchg_3m", "fx_logchg_12m"], ["oni_latest", "oni_chg_3m"]


def monthly(p, dc, vc):
    d = pd.read_csv(p); d[dc] = pd.to_datetime(d[dc]); return d.set_index(dc)[vc].astype(float)


def roll(s, k):
    return pd.Series(np.roll(s.to_numpy(), k), index=s.index)


def at(s, ts):
    return float(s.loc[ts]) if ts in s.index and pd.notna(s.loc[ts]) else np.nan


def fx_feats(fx, o):
    f1, f4, f13 = (at(fx, o - OFF(months=k)) for k in (1, 4, 13))
    return {"fx_logchg_3m": np.log(f1 / f4), "fx_logchg_12m": np.log(f1 / f13)}


def oni_feats(on, o):
    o2, o5 = at(on, o - OFF(months=2)), at(on, o - OFF(months=5))
    return {"oni_latest": o2, "oni_chg_3m": o2 - o5}


def main():
    warnings.filterwarnings("ignore")
    if OUT.exists(): raise FileExistsError(OUT)
    OUT.mkdir()
    series = load_series(DATASET); cal = calendar_series(series)
    fx = monthly(DRV / "fx_fed_g5_exslus_2000_2026.csv", "month", "usd_lkr")
    on = monthly(DRV / "oni_noaa_cpc_2000_2026.csv", "centred_month", "oni_anomaly_c")
    assert fx.isna().sum() == 0 and on.isna().sum() == 0
    assert (fx.index == pd.date_range(fx.index[0], fx.index[-1], freq="MS")).all() and (on.index == pd.date_range(on.index[0], on.index[-1], freq="MS")).all()
    base = build_training_frame_v2(series, H)
    idx = base.index
    arms = {"A_restricted": ([], {}), "FX": (FXC, {"fx": fx}), "ONI": (ONC, {"on": on}), "FX_ONI": (FXC + ONC, {"fx": fx, "on": on}),
            "T_trend": (["time_index"], {}), "T_step": (["step_2015_02"], {})}
    for k in FX_SH: arms[f"PL_FX_{k:+d}"] = (FXC, {"fx": roll(fx, k)})
    for k in ONI_SH: arms[f"PL_ONI_{k:+d}"] = (ONC, {"on": roll(on, k)})
    for a, b in PAIR_SH: arms[f"PL_FXONI_{a:+d}_{b:+d}"] = (FXC + ONC, {"fx": roll(fx, a), "on": roll(on, b)})

    def drv(o, ser):
        r = {}
        if "fx" in ser: r.update(fx_feats(ser["fx"], o))
        if "on" in ser: r.update(oni_feats(ser["on"], o))
        r["time_index"] = float((o.year - 2000) * 12 + o.month - 1)
        r["step_2015_02"] = float(o >= FIRST_ORIGIN)
        return r
    frames = {}
    for n, (cols, ser) in arms.items():
        fr = base.copy()
        if cols:
            d = pd.DataFrame([drv(o, ser) for o in idx], index=idx)
            for c in cols: fr[c] = d[c]
        frames[n] = fr
    # data-exclusion accounting
    rowmask_common = idx >= ROW_START
    excl = {"training_rows_dropped_origin_before_2001-02": int((~rowmask_common).sum()),
            "driver_nan_in_rows_used": {n: int(frames[n].loc[rowmask_common, c].isna().sum().sum()) for n, (c, _) in arms.items() if c}}
    targets = [t for t in pd.date_range("2016-02-01", "2024-12-01", freq="MS") if t - OFF(months=H) >= FIRST_ORIGIN]

    def fit(usable, feats):
        p = Pipeline([("imputer", SimpleImputer(strategy="median", add_indicator=True)),
                      ("model", XGBRegressor(n_estimators=160, max_depth=2, learning_rate=0.05, subsample=0.9, colsample_bytree=0.9,
                                             objective="reg:squarederror", random_state=42, n_jobs=1))])
        p.fit(usable[feats], usable["_label"]); return p
    rows = []; t0 = time.time(); skipped = []
    for target in targets:
        origin = target - OFF(months=H)
        a, ov = at(cal, target), at(cal, origin)
        if not (np.isfinite(a) and np.isfinite(ov)): skipped.append(target.strftime("%Y-%m")); continue
        tm = (base.index <= origin) & (base["_label_date"] <= origin)
        if base[tm]["_label"].notna().sum() < 24: skipped.append(target.strftime("%Y-%m")); continue
        hist = series.loc[:origin].dropna()
        vals = [v for v in (at(cal, d) for d in (origin, origin - OFF(months=12), origin - OFF(months=24))) if np.isfinite(v)]
        s3 = float(np.mean(vals)); ets = float(ets_statespace_forecast(hist))
        rb = origin_feature_row(cal.loc[:origin], origin, H)
        rec = {"target_date": target.strftime("%Y-%m"), "origin_date": origin.strftime("%Y-%m"), "forecast_year": target.year,
               "forecast_month": target.month, "phase": phase_of(target.year), "actual": a, "seasonal_mean_3yr": s3, "ets": ets}
        for n, (cols, ser) in arms.items():
            fr = frames[n]; use = fr[tm & rowmask_common].dropna(subset=["_label"])
            feats = FEATURES + cols
            pipe = fit(use, feats)
            r = dict(rb); r.update({c: v for c, v in drv(origin, ser).items() if c in cols})
            x = pd.DataFrame([r])[feats]
            assert not x[cols].isna().any().any() if cols else True
            xg = float(pipe.predict(x)[0])
            rec[f"xgb_{n}"] = xg; rec[f"ens_{n}"] = float(np.mean([s3, ets, xg])); rec["n_train"] = int(len(use))
            rec["n_train_all_rows_frozen_equiv"] = int(base[tm].dropna(subset=["_label"]).shape[0])
        rows.append(rec)
    df = pd.DataFrame(rows); df.to_csv(OUT / "predictions_all_arms.csv", index=False)
    bt.verify_manifest(TRAIN / "reports" / "backtest" / "m1_demand_forecast_v1_3_0")
    fz = pd.read_csv(TRAIN / "reports" / "backtest" / "m1_demand_forecast_v1_3_0" / "backtest_predictions.csv")
    fz = fz[fz.target_date.isin(df.target_date)][["target_date", "xgboost_selected", "combo_mean_xgb"]].rename(columns={"xgboost_selected": "xgb_FROZEN", "combo_mean_xgb": "ens_FROZEN"})
    fz.to_csv(OUT / "frozen_v1_3_0_predictions_same_origins.csv", index=False)
    chk = df.merge(fz, on="target_date")
    info = {"n_scoring_origins": len(df), "n_targets_considered": len(targets), "skipped_targets": skipped, "exclusions": excl,
            "n_train_min_max_restricted": [int(df.n_train.min()), int(df.n_train.max())],
            "n_train_frozen_equiv_min_max": [int(df.n_train_all_rows_frozen_equiv.min()), int(df.n_train_all_rows_frozen_equiv.max())],
            "A_restricted_vs_frozen_max_abs_diff_ens": float((chk.ens_A_restricted - chk.ens_FROZEN).abs().max()),
            "placebo_shifts": {"FX": FX_SH, "ONI": ONI_SH, "FXONI": PAIR_SH}, "dataset_sha256": sha256_file(DATASET),
            "runtime_s": round(time.time() - t0)}
    (OUT / "run_info.json").write_text(json.dumps(info, indent=2)); print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
