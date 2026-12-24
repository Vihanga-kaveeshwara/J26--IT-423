"""M1 v1.4.0 EXPERIMENTAL driver-arm training/evaluation (research only; no artifact is registered or promoted).

Protocol = run_backtest_v2/protocol-1 (same as v1.3.0 backtest): direct h=12, origin = target-12, per-origin XGBoost refit on
rows with label date <= origin, ETS statespace + 3-yr seasonal mean unchanged, ensemble = mean(seasonal, ETS, XGB).
Only difference between arms: extra XGBoost input columns (driver features, lags enforced). Scoring set is fixed once and shared.
Refuses to overwrite an existing output directory.  Reads project dataset / candidate drivers read-only.
"""
from __future__ import annotations
import hashlib, json, sys, time, warnings
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent
TRAIN = HERE.parents[1]
sys.path.insert(0, str(TRAIN.parent)); sys.path.insert(0, str(TRAIN))
from training.m1_backtest import (_fit_pipeline, phase_of, load_series, DATASET, metrics_table, interval_eval, sha256_file)  # noqa
from training.m1_features import FEATURES, build_training_frame_v2, calendar_series, origin_feature_row  # noqa
from training.m1_train import ets_statespace_forecast  # noqa
import training.m1_backtest as bt  # noqa

DRV = TRAIN / "dataset_candidates" / "m1_v1_4_0_drivers_v1"
OUT = HERE / "outputs"
H = 12
FIRST_ORIGIN = pd.Timestamp("2015-02-01")
OFF = pd.DateOffset
FX_COLS = ["fx_logchg_3m", "fx_logchg_12m"]
ONI_COLS = ["oni_latest", "oni_chg_3m"]


def monthly(path, date_col, val_col):
    d = pd.read_csv(path)
    d[date_col] = pd.to_datetime(d[date_col])
    return d.set_index(date_col)[val_col].astype(float)


def at(s, ts):
    return float(s.loc[ts]) if ts in s.index and pd.notna(s.loc[ts]) else float("nan")


def driver_row(origin, fx, oni):
    """Availability: FX month m usable iff m <= origin-1; ONI centred month m usable iff m <= origin-2."""
    f1, f4, f13 = (at(fx, origin - OFF(months=k)) for k in (1, 4, 13))
    o2, o5 = at(oni, origin - OFF(months=2)), at(oni, origin - OFF(months=5))
    return {
        "fx_logchg_3m": float(np.log(f1 / f4)) if np.isfinite(f1) and np.isfinite(f4) else np.nan,
        "fx_logchg_12m": float(np.log(f1 / f13)) if np.isfinite(f1) and np.isfinite(f13) else np.nan,
        "oni_latest": o2,
        "oni_chg_3m": o2 - o5 if np.isfinite(o2) and np.isfinite(o5) else np.nan,
    }


def shifted(s, k):
    """Placebo: circularly shift a driver series by k months over its own span (plausible values, wrong dates)."""
    return pd.Series(np.roll(s.to_numpy(), k), index=s.index)


def eval_targets(series_cal, extra_actuals=None):
    """Fixed scoring set. Rule identical to v1.3.0 backtest (actual and origin value observed; >=24 labelled train rows)
    plus origin >= 2015-02 (first origin with 12-month FX change from project-real FX)."""
    out = []
    for target in pd.date_range("2015-02-01" if False else "2016-02-01", "2024-12-01", freq="MS"):
        origin = target - OFF(months=H)
        if origin < FIRST_ORIGIN:
            continue
        a, o = at(series_cal, target), at(series_cal, origin)
        out.append((target, origin, a, o))
    return out


def main():
    warnings.filterwarnings("ignore")
    if OUT.exists():
        raise FileExistsError(OUT)
    OUT.mkdir()
    series = load_series(DATASET)
    cal = calendar_series(series)
    fx_real = monthly(DRV / "fx_project_real_2014_2024.csv", "month", "usd_lkr")
    fx_g5 = monthly(DRV / "fx_fed_g5_exslus_2000_2026.csv", "month", "usd_lkr")
    oni = monthly(DRV / "oni_noaa_cpc_2000_2026.csv", "centred_month", "oni_anomaly_c")
    arms = {  # name: (cols, fx series, oni series, label)
        "A": ([], None, None, "target-history control"),
        "B": (FX_COLS, fx_real, None, "+FX (project real 2014+; NaN earlier)"),
        "C": (ONI_COLS, None, oni, "+ONI"),
        "D": (FX_COLS + ONI_COLS, fx_real, oni, "+FX+ONI"),
        "B_g5": (FX_COLS, fx_g5, None, "SENSITIVITY +FX Fed G.5 for whole history"),
        "D_g5": (FX_COLS + ONI_COLS, fx_g5, oni, "SENSITIVITY +FX(G.5)+ONI"),
        "D_placebo": (FX_COLS + ONI_COLS, shifted(fx_real, 61), shifted(oni, 61), "PLACEBO drivers shifted 61 months"),
    }
    base = build_training_frame_v2(series, H)
    frames = {}
    for name, (cols, fx, on, _) in arms.items():
        fr = base.copy()
        if cols:
            drv = pd.DataFrame([driver_row(ts, fx if fx is not None else pd.Series(dtype=float),
                                           on if on is not None else pd.Series(dtype=float)) for ts in fr.index], index=fr.index)
            for c in cols:
                fr[c] = drv[c]
        frames[name] = fr

    def run(targets, tag, actual_override=None):
        rows = []
        t0 = time.time()
        for target, origin, a, o in targets:
            if actual_override is not None:
                a = actual_override.get(target, np.nan)
            if not (np.isfinite(a) and np.isfinite(o)):
                continue
            train_mask = (base.index <= origin) & (base["_label_date"] <= origin)
            if base[train_mask]["_label"].notna().sum() < 24:
                continue
            hist = series.loc[:origin].dropna()
            vals = [at(cal, d) for d in (origin, origin - OFF(months=12), origin - OFF(months=24))]
            vals = [v for v in vals if np.isfinite(v)]
            s3 = float(np.mean(vals)); ets = float(ets_statespace_forecast(hist))
            row_base = origin_feature_row(cal.loc[:origin], origin, H)
            rec = {"target_date": target.strftime("%Y-%m"), "origin_date": origin.strftime("%Y-%m"),
                   "forecast_year": target.year, "forecast_month": target.month, "phase": phase_of(target.year),
                   "actual": a, "seasonal_mean_3yr": s3, "ets": ets}
            for name, (cols, fx, on, _) in arms.items():
                fr = frames[name]
                train = fr[train_mask]
                feats = FEATURES + cols
                usable = train.dropna(subset=["_label"])
                pipe = _fit_pipeline_cols(usable, feats)
                r = dict(row_base)
                if cols:
                    r.update({c: v for c, v in driver_row(origin, fx if fx is not None else pd.Series(dtype=float),
                                                          on if on is not None else pd.Series(dtype=float)).items() if c in cols})
                x = pd.DataFrame([r])[feats]
                xgb = float(pipe.predict(x)[0])
                rec[f"xgb_{name}"] = xgb
                rec[f"ens_{name}"] = float(np.mean([s3, ets, xgb]))
                rec[f"ntrain_{name}"] = int(len(usable))
                if cols:
                    rec[f"ntrain_nonmissing_{name}"] = int(usable[cols[0] if 'fx_logchg_12m' not in cols else 'fx_logchg_12m'].notna().sum())
                    rec[f"driver_missing_at_origin_{name}"] = int(x[cols].isna().any(axis=1).iloc[0])
            rows.append(rec)
        print(f"{tag}: {len(rows)} origins in {time.time()-t0:.0f}s")
        return pd.DataFrame(rows)

    def _fit_pipeline_cols(usable, feats):
        from sklearn.impute import SimpleImputer
        from sklearn.pipeline import Pipeline
        from xgboost import XGBRegressor
        pipe = Pipeline([("imputer", SimpleImputer(strategy="median", add_indicator=True)),
                         ("model", XGBRegressor(n_estimators=160, max_depth=2, learning_rate=0.05, subsample=0.9,
                                                colsample_bytree=0.9, objective="reg:squarederror", random_state=42, n_jobs=1))])
        pipe.fit(usable[feats], usable["_label"])
        return pipe

    targets = eval_targets(cal)
    main_df = run(targets, "rolling-origin 2016-02..2024-12 (origins>=2015-02)")
    main_df.to_csv(OUT / "predictions_arms_2016_2024.csv", index=False)

    # separate Tea Board 2025 evaluation (different target series; NOT pooled)
    tb = pd.read_csv(DRV / "target_tea_board_monthly_exports_2011_2026.csv")
    tb["m"] = pd.to_datetime(tb["month"] + "-01")
    tb25 = {r.m: r.total_exports_without_rtd_kg / 1e6 for r in tb.itertuples() if r.m.year == 2025 and pd.notna(r.total_exports_without_rtd_kg)}
    t25 = [(t, t - OFF(months=H), np.nan, at(cal, t - OFF(months=H))) for t in pd.date_range("2025-01-01", "2025-12-01", freq="MS")]
    df25 = run(t25, "Tea Board 2025 (separate evaluation set)", actual_override=tb25)
    df25.to_csv(OUT / "predictions_arms_tea_board_2025.csv", index=False)

    # frozen v1.3.0 on the same origins (from stored, hash-verified backtest; nothing re-run)
    frozen_dir = TRAIN / "reports" / "backtest" / "m1_demand_forecast_v1_3_0"
    bt.verify_manifest(frozen_dir)
    fz = pd.read_csv(frozen_dir / "backtest_predictions.csv")
    fz = fz[fz.target_date.isin(main_df.target_date)][["target_date", "actual", "xgboost_selected", "combo_mean_xgb"]]
    fz.columns = ["target_date", "frozen_actual", "frozen_xgb", "frozen_ens_v1_3_0"]
    fz.to_csv(OUT / "frozen_v1_3_0_predictions_same_origins.csv", index=False)
    chk = main_df.merge(fz, on="target_date", how="left")
    summary = {
        "n_scoring_origins": int(len(main_df)),
        "frozen_v1_3_0_rows_found": int(chk.frozen_ens_v1_3_0.notna().sum()),
        "max_abs_diff_arm_A_vs_frozen_ensemble": float((chk.ens_A - chk.frozen_ens_v1_3_0).abs().max()),
        "max_abs_diff_arm_A_vs_frozen_xgb": float((chk.xgb_A - chk.frozen_xgb).abs().max()),
        "max_abs_diff_actual": float((chk.actual - chk.frozen_actual).abs().max()),
        "project_dataset_sha256": sha256_file(DATASET),
    }
    (OUT / "reproduction_check.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
