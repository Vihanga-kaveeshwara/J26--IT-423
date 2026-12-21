"""Reusable, version-specific rolling-origin backtest for M1 (library used by training, serving and the promotion gate).

Protocol (identical to run_backtest_v2.py; verified to reproduce its stored predictions exactly):
  targets 2012-01..2024-12, direct h=12 (origin = target - 12 months); origins/targets with a missing observation are
  skipped (-> 152 origins); per-origin XGBoost refit on rows whose label date <= origin; seasonal mean = mean of
  T-12, T-24, T-36 (available terms); phases pre_validation(<=2020) / validation(2021-22) / test(2023-24);
  prediction intervals = causal expanding window of PAST signed errors (target date <= current origin), 2018+.

Each model version stores its backtest separately under ``reports/backtest/<artifact stem>/``:
  backtest_predictions.csv  per-origin predictions (all metrics, coverage and quantiles are derived from this file only)
  summary.json              metrics, interval coverage, serving quantiles (re-derivable from the predictions)
  manifest.json             version, specs, dataset SHA-256, predictions SHA-256, protocol version
Legacy locations (v1: reports/backtest_cleaned_v2; candidates 1.1.0/1.2.0: reports/candidates/<label>) are resolved by
``resolve_backtest_dir`` without modifying those artifacts' metadata.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import sys
import time
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from training.feature_engineering import build_forecast_features  # noqa: E402
from training.m1_features import (  # noqa: E402
    FEATURES, build_training_frame_v2, calendar_series, legacy_origin_features, origin_feature_row,
)
from training.m1_train import ets_statespace_forecast  # noqa: E402
from training.run_backtest_v2 import compute_metrics, fit_ets  # noqa: E402

DATASET = HERE / "dataset" / "M1_combined_monthly_cleaned.csv"
BACKTEST_ROOT = HERE / "reports" / "backtest"
LEGACY_V1_DIR = HERE / "reports" / "backtest_cleaned_v2"
CANDIDATES_DIR = HERE / "reports" / "candidates"
PREDICTIONS_FILE = "backtest_predictions.csv"
PROTOCOL_VERSION = "run_backtest_v2/protocol-1"
HORIZON = 12


# --------------------------------------------------------------------------- hashing / locations
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_backtest_dir(metadata: dict[str, Any]) -> Path | None:
    """Locate the backtest that belongs to a model version, from its metadata (never from another version)."""
    rel = metadata.get("backtest_dir")
    if rel:
        return HERE / rel
    label = (metadata.get("backtest_metrics") or {}).get("source_label")
    if label and (CANDIDATES_DIR / label).exists():
        return CANDIDATES_DIR / label
    if metadata.get("model_version") == "1.0.0" and (LEGACY_V1_DIR / PREDICTIONS_FILE).exists():
        return LEGACY_V1_DIR
    return None


def load_predictions(backtest_dir: Path) -> pd.DataFrame:
    return pd.read_csv(Path(backtest_dir) / PREDICTIONS_FILE)


# --------------------------------------------------------------------------- the backtest
def _fit_pipeline(train: pd.DataFrame) -> Pipeline:
    usable = train.dropna(subset=["_label"])
    pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
        ("model", XGBRegressor(n_estimators=160, max_depth=2, learning_rate=0.05, subsample=0.9, colsample_bytree=0.9,
                               objective="reg:squarederror", random_state=42, n_jobs=1)),
    ])
    pipe.fit(usable[FEATURES], usable["_label"])
    return pipe


def phase_of(year: int) -> str:
    return "pre_validation" if year <= 2020 else ("validation" if year in (2021, 2022) else "test")


def load_series(dataset: Path = DATASET) -> pd.Series:
    raw = pd.read_csv(dataset, low_memory=False)
    raw["_date"] = pd.to_datetime(raw["Date"], format="mixed")
    raw = raw.sort_values("_date").reset_index(drop=True)
    return raw.set_index("_date")["TB_Total_Exports_model_mn_kg"]


def run_backtest(ets: str, features: str, dataset: Path = DATASET, targets: set[str] | None = None) -> pd.DataFrame:
    """ets: 'legacy' | 'statespace'; features: 'frame' (original training frame) | 'v2' (shared serving function)."""
    assert ets in ("legacy", "statespace") and features in ("frame", "v2")
    warnings.filterwarnings("ignore")
    series = load_series(dataset)
    frame, _ = build_forecast_features(pd.DataFrame({"_target_model_mn_kg": series}), HORIZON)
    train_frame = build_training_frame_v2(series, HORIZON) if features == "v2" else frame
    cal = calendar_series(series)
    rows = []
    t0 = time.time()
    for year in range(2012, 2025):
        for month in range(1, 13):
            target = pd.Timestamp(f"{year}-{month:02d}-01")
            if targets is not None and target.strftime("%Y-%m") not in targets:
                continue
            origin = target - pd.DateOffset(months=HORIZON)
            if target not in frame.index or origin not in frame.index:
                continue
            actual = frame.loc[target, "_target_model_mn_kg"]
            origin_val = frame.loc[origin, "_target_model_mn_kg"]
            if pd.isna(actual) or pd.isna(origin_val):
                continue
            train = train_frame[(train_frame.index <= origin) & (train_frame["_label_date"] <= origin)]
            if train["_label"].notna().sum() < 24:
                continue
            hist_series = series.loc[:origin].dropna()
            same = [origin, origin - pd.DateOffset(months=12), origin - pd.DateOffset(months=24)]
            vals = [series.loc[d] for d in same if d in series.index and pd.notna(series.loc[d])]
            s3 = float(np.mean(vals)) if vals else float(origin_val)
            ets_legacy = fit_ets(hist_series.to_numpy(float))
            ets_val = ets_legacy if ets == "legacy" else ets_statespace_forecast(hist_series)
            pipe = _fit_pipeline(train)
            row_frame = frame.loc[[origin], FEATURES]
            row_v2 = pd.DataFrame([origin_feature_row(cal.loc[:origin], origin, HORIZON)])[FEATURES]
            row_legacy = pd.DataFrame([legacy_origin_features(hist_series, origin, target)])[FEATURES]
            xgb_frame = float(pipe.predict(row_frame)[0])
            xgb_v2 = float(pipe.predict(row_v2)[0])
            xgb_legacy = float(pipe.predict(row_legacy)[0])
            xgb = xgb_v2 if features == "v2" else xgb_frame
            rows.append({
                "forecast_year": year, "forecast_month": month,
                "target_date": target.strftime("%Y-%m"), "origin_date": origin.strftime("%Y-%m"),
                "phase": phase_of(year), "actual": float(actual),
                "seasonal_mean_3yr": s3, "ets": float(ets_val), "xgboost_selected": xgb,
                "combo_mean_xgb": float(np.mean([s3, ets_val, xgb])),
                "ets_legacy": float(ets_legacy), "xgb_frame": xgb_frame, "xgb_v2": xgb_v2,
                "xgb_served_legacy": xgb_legacy,
                "combo_v1_as_served": float(np.mean([s3, ets_legacy, xgb_legacy])),
            })
    print(f"backtest ets={ets} features={features}: {len(rows)} origins in {time.time()-t0:.0f}s")
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- derived results (from predictions only)
def metrics_table(df: pd.DataFrame, col: str) -> dict:
    groups = [("overall", df)] + [(ph, df[df["phase"] == ph]) for ph in ("pre_validation", "validation", "test")]
    out = {}
    for k, sub in groups:
        out[k] = compute_metrics(sub["actual"].to_numpy(), sub[col].to_numpy())
        out[k]["wape_pct"] = float(np.abs(sub[col] - sub["actual"]).sum() / sub["actual"].sum() * 100)
    return out


def interval_eval(df: pd.DataFrame, col: str = "combo_mean_xgb") -> dict:
    d = df.copy()
    d["t_dt"] = pd.to_datetime(d["target_date"] + "-01")
    d["o_dt"] = pd.to_datetime(d["origin_date"] + "-01")
    recs = []
    for _, r in d[d["forecast_year"] >= 2018].iterrows():
        avail = d[d["t_dt"] <= r["o_dt"]]
        errs = (avail["actual"] - avail[col]).dropna().to_numpy()
        q = {p: float(np.percentile(errs, p)) for p in (5, 10, 25, 75, 90, 95)}
        rec = {"year": int(r["forecast_year"])}
        for nom, lo, hi in ((50, 25, 75), (80, 10, 90), (90, 5, 95)):
            L, U = r[col] + q[lo], r[col] + q[hi]
            rec[f"cov{nom}"] = int(L <= r["actual"] <= U)
            rec[f"w{nom}"] = U - L
        recs.append(rec)
    pi = pd.DataFrame(recs)
    out = {}
    for name, sub in (("overall_2018_2024", pi), ("test_2023_2024", pi[pi.year >= 2023])):
        out[name] = {"n": int(len(sub))}
        for nom in (50, 80, 90):
            out[name][f"cov{nom}_pct"] = float(sub[f"cov{nom}"].mean() * 100)
            out[name][f"avg_width{nom}"] = float(sub[f"w{nom}"].mean())
    return out


def production_quantiles(df: pd.DataFrame, col: str = "combo_mean_xgb") -> dict:
    errs = (df["actual"] - df[col]).dropna().to_numpy()
    qs = np.percentile(errs, [5, 10, 25, 75, 90, 95])
    return {k: float(v) for k, v in zip(["q05", "q10", "q25", "q75", "q90", "q95"], qs)}


def bias_summary(df: pd.DataFrame, col: str = "combo_mean_xgb") -> dict:
    err = df[col] - df["actual"]
    test = df[df["forecast_year"] >= 2023]
    return {
        "n_origins": int(len(df)),
        "pooled_bias": round(float(err.mean()), 2),
        "test_2324_bias": round(float((test[col] - test["actual"]).mean()), 2),
        "share_below_pooled": round(float((df["actual"] < df[col]).mean() * 100), 1),
        "share_below_test": round(float((test["actual"] < test[col]).mean() * 100), 1),
    }


def coverage_summary(df: pd.DataFrame, col: str = "combo_mean_xgb") -> dict:
    iv = interval_eval(df, col)
    o, t = iv["overall_2018_2024"], iv["test_2023_2024"]
    return {
        "n_origins": o["n"], "n_test_origins": t["n"],
        "nominal_80_overall_pct": round(o["cov80_pct"], 1), "nominal_80_test_phase_pct": round(t["cov80_pct"], 1),
        "nominal_90_overall_pct": round(o["cov90_pct"], 1), "nominal_90_test_phase_pct": round(t["cov90_pct"], 1),
        "nominal_50_overall_pct": round(o["cov50_pct"], 1), "nominal_50_test_phase_pct": round(t["cov50_pct"], 1),
    }


def summarize(df: pd.DataFrame, label: str, ets: str, features: str, dataset: Path = DATASET) -> dict:
    summ = {
        "label": label, "ets": ets, "features": features, "n_origins": int(len(df)),
        "dataset_sha256": sha256_file(dataset), "protocol_version": PROTOCOL_VERSION,
        "protocol": "run_backtest_v2 rolling-origin direct h=12, targets 2012-2024; causal expanding-window intervals (2018+)",
        "ensemble": metrics_table(df, "combo_mean_xgb"),
        "ets_component": metrics_table(df, "ets"),
        "xgb_component": metrics_table(df, "xgboost_selected"),
        "intervals": interval_eval(df, "combo_mean_xgb"),
        "production_quantiles": production_quantiles(df),
    }
    if features == "v2":
        summ["ensemble_v1_as_served"] = metrics_table(df, "combo_v1_as_served")
        summ["intervals_v1_as_served"] = interval_eval(df, "combo_v1_as_served")
    return summ


# --------------------------------------------------------------------------- storage + verification
def write_backtest_outputs(out_dir: Path, df: pd.DataFrame, version: str, ets: str, features: str,
                           dataset: Path = DATASET) -> tuple[dict, dict]:
    out_dir = Path(out_dir)
    if out_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing backtest directory: {out_dir}")
    out_dir.mkdir(parents=True)
    pred_path = out_dir / PREDICTIONS_FILE
    df.to_csv(pred_path, index=False)
    summary = summarize(df, version, ets, features, dataset)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    manifest = {
        "model_version": version, "ets_spec": ets, "feature_mode": features,
        "protocol_version": PROTOCOL_VERSION, "n_origins": int(len(df)),
        "dataset_sha256": sha256_file(dataset), "predictions_sha256": sha256_file(pred_path),
        "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return summary, manifest


def verify_manifest(backtest_dir: Path) -> None:
    manifest = json.loads((Path(backtest_dir) / "manifest.json").read_text(encoding="utf-8"))
    actual = sha256_file(Path(backtest_dir) / PREDICTIONS_FILE)
    if actual != manifest["predictions_sha256"]:
        raise AssertionError(f"Backtest predictions hash mismatch in {backtest_dir}: {actual} != {manifest['predictions_sha256']}")


def verify_metadata(metadata: dict[str, Any], backtest_dir: Path, tol: float = 1e-6) -> dict[str, float]:
    """Metadata metrics must be reproducible from the stored backtest predictions alone."""
    df = load_predictions(backtest_dir)
    ens = metrics_table(df, "combo_mean_xgb")["overall"]
    bm = metadata["backtest_metrics"]
    checks = {"mae": ens["mae"], "rmse": ens["rmse"], "mape_pct": ens["mape"], "bias_mn_kg": ens["bias"]}
    diffs = {}
    for k, v in checks.items():
        diffs[k] = abs(float(bm[k]) - v)
        if diffs[k] > tol:
            raise AssertionError(f"metadata {k}={bm[k]} not reproducible from stored predictions ({v}); diff {diffs[k]:.2e}")
    q = production_quantiles(df)
    mq = metadata["interval_calibration"]["empirical_signed_error_quantiles"]
    for k, v in q.items():
        diffs[k] = abs(float(mq[k]) - v)
        if diffs[k] > tol:
            raise AssertionError(f"metadata quantile {k}={mq[k]} not reproducible ({v})")
    return diffs
