"""Train the EXPERIMENTAL driver-aware candidate (default version 1.4.0): writes a NEW versioned artifact + metadata + backtest.

Never overwrites an existing artifact, never touches the production pointer, never promotes. Run from ml-service/:
  python training/m1_train_drivers.py [--version 1.4.0]
Target = project monthly series (synthetic at monthly level - see reports/target_dataset_forensic_investigation/).
"""
from __future__ import annotations

import argparse, copy, datetime, hashlib, json, sys, warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE))

from training import m1_backtest as bt  # noqa: E402
from training import m1_driver_backtest as dbt  # noqa: E402
from training import m1_drivers as D  # noqa: E402
from training.m1_features import FEATURES, build_training_frame_v2, calendar_series  # noqa: E402
from training.m1_train import (ENSEMBLE_WEIGHTS, ETS_SPEC_STATESPACE, MODELS_DIR, artifact_paths, artifact_stem)  # noqa: E402

CANDIDATE_DRIVER_DIR = HERE / "dataset_candidates" / "m1_v1_4_0_drivers_v1"
BASE_META_VERSION = "1.3.0"


def train_driver_candidate(version: str = "1.4.0", models_dir: Path = MODELS_DIR, backtest_df: pd.DataFrame | None = None,
                           driver_dir: Path = CANDIDATE_DRIVER_DIR) -> tuple[Path, Path]:
    warnings.filterwarnings("ignore")
    model_file, meta_file = artifact_paths(version, models_dir)
    if model_file.exists() or meta_file.exists():
        raise FileExistsError(f"Refusing to overwrite existing artifact for model version {version}")
    bt_dir = bt.BACKTEST_ROOT / artifact_stem(version)
    if bt_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing backtest directory {bt_dir}")
    drv, drv_meta = D.load_driver_history(driver_dir)
    if backtest_df is None:
        backtest_df = dbt.run_driver_backtest(drv)
    bt_dir.mkdir(parents=True)
    pred_path = bt_dir / bt.PREDICTIONS_FILE
    backtest_df.to_csv(pred_path, index=False)
    pred_sha = bt.sha256_file(pred_path)
    ens = bt.metrics_table(backtest_df, "combo_mean_xgb"); iv = bt.interval_eval(backtest_df, "combo_mean_xgb")
    summary = {"label": version, "ets": "statespace", "features": D.FEATURE_SPEC_V3, "n_origins": int(len(backtest_df)),
               "dataset_sha256": bt.sha256_file(bt.DATASET), "protocol_version": bt.PROTOCOL_VERSION,
               "protocol": "run_backtest_v2 rolling-origin direct h=12, targets 2012-2024; causal expanding-window intervals (2018+); driver features lagged by publication delay",
               "ensemble": ens, "ets_component": bt.metrics_table(backtest_df, "ets"), "xgb_component": bt.metrics_table(backtest_df, "xgboost_selected"),
               "intervals": iv, "production_quantiles": bt.production_quantiles(backtest_df)}
    (bt_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (bt_dir / "manifest.json").write_text(json.dumps({
        "model_version": version, "ets_spec": "statespace", "feature_mode": D.FEATURE_SPEC_V3, "driver_spec": D.DRIVER_SPEC,
        "protocol_version": bt.PROTOCOL_VERSION, "n_origins": int(len(backtest_df)), "dataset_sha256": bt.sha256_file(bt.DATASET),
        "driver_data": drv_meta, "predictions_sha256": pred_sha, "candidate_arm": dbt.CANDIDATE_ARM,
        "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}, indent=2), encoding="utf-8")

    # ---- final fit on the full series (rows with every driver feature present only; no imputation of drivers)
    series = bt.load_series(bt.DATASET)
    series = series.dropna(); series_cal = calendar_series(series)
    frame = build_training_frame_v2(series, bt.HORIZON)
    dcols = D.build_driver_columns(drv, frame.index)
    for c in D.DRIVER_FEATURE_NAMES: frame[c] = dcols[c]
    usable = frame[frame.index >= D.FIRST_FULL_DRIVER_ORIGIN].dropna(subset=["_label"])
    feats = FEATURES + D.DRIVER_FEATURE_NAMES
    assert not usable[D.DRIVER_FEATURE_NAMES].isna().any().any()
    pipe = dbt.make_xgb_pipeline(); pipe.fit(usable[feats], usable["_label"])
    from statsmodels.tsa.statespace.exponential_smoothing import ExponentialSmoothing as _SS
    ets_fit = _SS(series_cal.to_numpy(float), trend=True, seasonal=12, initialization_method="estimated").fit(disp=False, maxiter=200)
    ets_fit.remove_data()
    q = bt.production_quantiles(backtest_df)
    bundle = {
        "version": version, "ets_spec": ETS_SPEC_STATESPACE, "feature_spec": D.FEATURE_SPEC_V3, "driver_spec": D.DRIVER_SPEC,
        "preprocessing_version": D.PREPROCESSING_VERSION_V3, "data_cutoff": series.index[-1].strftime("%Y-%m-%d"),
        "features": feats, "history_series": series, "ets_model_fit": ets_fit, "xgb_pipeline": pipe, "empirical_quantiles": q,
        "ensemble_weights": dict(ENSEMBLE_WEIGHTS), "driver_history": drv, "driver_data_meta": drv_meta,
        "training_rows_from_origin": D.FIRST_FULL_DRIVER_ORIGIN.strftime("%Y-%m"),
    }
    joblib.dump(bundle, model_file)

    base_meta = json.loads(artifact_paths(BASE_META_VERSION, models_dir)[1].read_text(encoding="utf-8"))
    meta = copy.deepcopy(base_meta)  # structure only; every version-specific value below is overridden
    meta.update({
        "model_name": artifact_stem(version), "model_version": version, "status": "EXPERIMENTAL CANDIDATE - NOT PROMOTED",
        "model_architecture": "Ensemble Mean (Seasonal Mean 3yr, calendar-aligned state-space ETS, XGBoost with lagged FX and ONI driver features)",
        "training_date_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "data_cutoff_date": bundle["data_cutoff"],
        "cleaned_data_sha256": bt.sha256_file(bt.DATASET), "interval_source_sha256": pred_sha,
        "artifact_sha256": bt.sha256_file(model_file), "preprocessing_version": D.PREPROCESSING_VERSION_V3,
        "ets_spec": ETS_SPEC_STATESPACE, "feature_spec": D.FEATURE_SPEC_V3, "driver_spec": D.DRIVER_SPEC, "features": feats,
        "feature_groups": D.feature_groups(feats), "feature_lags": D.feature_lag_table(feats),
        "drivers": {k: {"lag_months": v.lag_months, "unit": v.unit, "source": v.source, "note": v.source_note} for k, v in D.DRIVERS.items()},
        "drivers_excluded": {"rainfall": "project columns synthetic/unharmonised (-999 sentinels, cm/mm mix)",
                             "colombo_auction_price": "project columns synthetic; mixed USD/LKR rows",
                             "buyer_country_demand": "no valid independent source; CT_kg_* are Sri Lankan exports, not demand"},
        "driver_data": drv_meta, "training_rows_from_origin": bundle["training_rows_from_origin"], "n_training_rows_final_fit": int(len(usable)),
        "backtest_dir": str(bt_dir.resolve().relative_to(HERE)).replace("\\", "/"), "backtest_protocol_version": bt.PROTOCOL_VERSION,
        "backtest_dataset_sha256": bt.sha256_file(bt.DATASET),
    })
    meta.pop("backtest_metrics_note", None)
    meta["backtest_metrics"] = {"evaluation_protocol": summary["protocol"], "n_origins": summary["n_origins"], "mae": ens["overall"]["mae"],
                                "rmse": ens["overall"]["rmse"], "mape_pct": ens["overall"]["mape"], "bias_mn_kg": ens["overall"]["bias"],
                                "wape_pct": ens["overall"]["wape_pct"], "by_phase": {p: ens[p] for p in ("pre_validation", "validation", "test")},
                                "source_label": version, "backtest_predictions_sha256": pred_sha}
    meta["interval_calibration"] = {"variant": "a_expanding_window_empirical_quantiles", "empirical_signed_error_quantiles": q,
                                    "observed_backtest_coverage": {"overall_2018_2024": iv["overall_2018_2024"], "test_2023_2024": iv["test_2023_2024"]},
                                    "source": "candidate backtest (same protocol as run_backtest_v2)"}
    meta["feature_definitions"] = ("Existing target-history/calendar features (origin_features/2) PLUS " + "; ".join(
        f"{k}: {v}" for k, v in D.FEATURE_DESCRIPTIONS.items()) + ". Driver value for month m usable at origin t iff m <= t - lag.")
    meta["known_limitations"] = list(meta.get("known_limitations", [])) + [
        "Evaluated on a SYNTHETIC monthly target (see reports/target_dataset_forensic_investigation); results are not real-market evidence.",
        "FX/ONI did not show statistically reliable improvement over v1.3.0 in experiments v1/v2; this candidate is research-only.",
        "SHAP explains the XGBoost component only, not the full ensemble.",
        "Driver values missing at the origin are replaced by the training median (reported as unavailable_defaulted_to_training_median).",
    ]
    meta_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return model_file, meta_file


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--version", default="1.4.0"); a = ap.parse_args()
    print(train_driver_candidate(a.version))


if __name__ == "__main__":
    main()
