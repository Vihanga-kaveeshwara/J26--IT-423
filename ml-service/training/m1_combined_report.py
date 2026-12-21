"""Independent evaluation report for candidate 1.3.0 (state-space ETS + aligned features + NaN lag_12) vs v1/1.1.0/1.2.0.

Nothing here is inferred from the separate candidates: 1.3.0's numbers come from its OWN backtest. The separate candidates
are only used as comparison columns and for an explicit consistency check.
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
warnings.filterwarnings("ignore")

from training import m1_backtest as bt  # noqa: E402
from training import m1_promotion as promo  # noqa: E402
from training.m1_train import MODELS_DIR, artifact_paths, predict_direct_12m  # noqa: E402

FIX = ROOT / "tests" / "fixtures"
T25 = [f"2025-{m:02d}" for m in range(1, 13)]
VERS = ["1.0.0", "1.1.0", "1.2.0", "1.3.0"]


def meta(v): return json.loads(artifact_paths(v, MODELS_DIR)[1].read_text(encoding="utf-8"))
def bundle(v): return joblib.load(artifact_paths(v, MODELS_DIR)[0])
def row(m): return f"{m['mae']:.3f} | {m['rmse']:.3f} | {m['mape']:.2f} | {m['wape_pct']:.2f} | {m['bias']:+.3f}"


def main() -> None:
    dfs = {v: bt.load_predictions(bt.resolve_backtest_dir(meta(v))) for v in VERS}
    mt = {v: bt.metrics_table(dfs[v], "combo_mean_xgb") for v in VERS}
    iv = {v: bt.interval_eval(dfs[v], "combo_mean_xgb") for v in VERS}
    d3 = dfs["1.3.0"]
    served = {"mt": bt.metrics_table(d3, "combo_v1_as_served"), "iv": bt.interval_eval(d3, "combo_v1_as_served")}
    L = ["# Candidate 1.3.0 - combined evaluation (independent backtest)", "",
         "1.3.0 = calendar-aligned state-space ETS (missing months NaN) + shared training/serving feature semantics + NaN `target_lag_12`. "
         "Backtest produced by the version-specific pipeline (`reports/backtest/m1_demand_forecast_v1_3_0/`, 152 origins, same protocol). "
         "Not promoted; v1 remains the default.", ""]
    # consistency check (explicit, not an assumption)
    ref, c110, c120 = dfs["1.0.0"], dfs["1.1.0"], dfs["1.2.0"]
    L += ["## Component consistency check (does the combined run behave like its parts?)", "",
          "| Component in 1.3.0 backtest | Compared with | Max abs difference (mn kg) |", "|---|---|---|",
          f"| seasonal mean | v1 | {float((d3.seasonal_mean_3yr-ref.seasonal_mean_3yr).abs().max()):.2e} |",
          f"| ETS | 1.1.0 state-space ETS | {float((d3.ets-c110.ets).abs().max()):.2e} |",
          f"| XGBoost | 1.2.0 aligned features | {float((d3.xgboost_selected-c120.xgboost_selected).abs().max()):.2e} |",
          f"| ensemble | mean of the three components above | {float((d3.combo_mean_xgb-(d3.seasonal_mean_3yr+d3.ets+d3.xgboost_selected)/3).abs().max()):.2e} |", ""]
    L += ["## Ensemble accuracy (mn kg)", "", "| Split | Version | MAE | RMSE | MAPE % | WAPE % | Bias |", "|---|---|---|---|---|---|---|"]
    for k, lab in [("overall", "Overall (152)"), ("pre_validation", "Pre-validation (<=2020)"), ("validation", "Validation (2021-22)"), ("test", "Test (2023-24, 23)")]:
        first = True
        for v in VERS:
            L.append(f"| {lab if first else ''} | {v}{' (baseline)' if v=='1.0.0' else ''} | {row(mt[v][k])} |"); first = False
        if k in ("overall", "test"):
            L.append(f"| | v1 as served (legacy inputs) | {row(served['mt'][k])} |")
    L += ["", "## Interval coverage (%)", "", "| Split | Level | " + " | ".join(VERS) + " | v1 as served |", "|---|---|" + "---|" * (len(VERS) + 1)]
    for sp, lab in [("overall_2018_2024", "Overall 2018-24 (n=81)"), ("test_2023_2024", "Test 2023-24 (n=23)")]:
        for nom in (50, 80, 90):
            L.append(f"| {lab} | {nom}% | " + " | ".join(f"{iv[v][sp][f'cov{nom}_pct']:.1f}" for v in VERS) + f" | {served['iv'][sp][f'cov{nom}_pct']:.1f} |")
    L += ["", "Average 80% interval width (mn kg): " + ", ".join(f"{v}: overall {iv[v]['overall_2018_2024']['avg_width80']:.2f} / test {iv[v]['test_2023_2024']['avg_width80']:.2f}" for v in VERS), ""]
    q = {v: bt.production_quantiles(dfs[v]) for v in VERS}
    L += ["## Serving interval quantiles", "", "| Quantile | " + " | ".join(VERS) + " |", "|---|" + "---|" * len(VERS)]
    for k in ("q05", "q10", "q25", "q75", "q90", "q95"):
        L.append(f"| {k} | " + " | ".join(f"{q[v][k]:.3f}" for v in VERS) + " |")
    gate = promo.evaluate_gate("1.3.0", "1.0.0")
    L += ["", "## Promotion gate - 1.3.0 vs explicitly named baseline 1.0.0 (non-inferiority; NOT evidence of significant improvement)", "",
          "| Criterion | 1.3.0 | Baseline 1.0.0 | Limit | Result |", "|---|---|---|---|---|"]
    for c in gate["criteria"]:
        L.append(f"| {c['criterion']} | {c['candidate']:.3f} | {c['baseline']:.3f} | {c['limit']:.3f} | {'PASS' if c['passed'] else 'FAIL'} |")
    worst = min(c["candidate"] - c["baseline"] for c in gate["criteria"] if "coverage" in c["criterion"])
    L += ["", f"**Gate: {'PASS' if gate['passed'] else 'FAIL'}** (largest coverage change {worst:+.1f} pp; one test-phase origin = 4.3 pp). Promotion requires your explicit approval and has NOT been performed.", ""]

    bund = {v: bundle(v) for v in VERS}
    L += ["## 2025 served forecasts (mn kg): ensemble [seasonal / ETS / XGBoost]", "", "| Target | v1 | 1.1.0 | 1.2.0 | 1.3.0 | 1.3.0 minus v1 |", "|---|---|---|---|---|---|"]
    diffs = []
    for t in T25:
        p = {v: predict_direct_12m(bund[v], t) for v in VERS}
        cell = lambda r: f"{r['point_forecast_mn_kg']:.3f} [{r['component_forecasts']['seasonal_mean_3yr_mn_kg']:.2f}/{r['component_forecasts']['ets_mn_kg']:.2f}/{r['component_forecasts']['xgboost_mn_kg']:.2f}]"
        diffs.append(p["1.3.0"]["point_forecast_mn_kg"] - p["1.0.0"]["point_forecast_mn_kg"])
        L.append(f"| {t} | " + " | ".join(cell(p[v]) for v in VERS) + f" | {diffs[-1]:+.3f} |")
    L += ["", f"1.3.0 vs v1 2025 ensemble change: mean |d| = {np.mean(np.abs(diffs)):.3f}, max |d| = {np.max(np.abs(diffs)):.3f}.", ""]
    L += ["80% intervals (lower-upper): " + "; ".join(f"{t}: v1 {predict_direct_12m(bund['1.0.0'], t)['interval_80']['lower_mn_kg']:.1f}-{predict_direct_12m(bund['1.0.0'], t)['interval_80']['upper_mn_kg']:.1f} vs 1.3.0 {predict_direct_12m(bund['1.3.0'], t)['interval_80']['lower_mn_kg']:.1f}-{predict_direct_12m(bund['1.3.0'], t)['interval_80']['upper_mn_kg']:.1f}" for t in ("2025-01", "2025-06", "2025-12")), ""]
    # lag_12 behaviour
    L += ["## Missing `target_lag_12` handling (Decision 4A)", "", "| Target | v1 served lag_12 | 1.3.0 served lag_12 | 1.3.0 missing-indicator |", "|---|---|---|---|"]
    for t in ("2005-12", "2019-01", "2024-11"):
        a, b = predict_direct_12m(bund["1.0.0"], t), predict_direct_12m(bund["1.3.0"], t)
        ra = dict(zip(a["xgboost_inputs"]["feature_names"], a["xgboost_inputs"]["raw_feature_values"]))
        rb = dict(zip(b["xgboost_inputs"]["feature_names"], b["xgboost_inputs"]["raw_feature_values"]))
        tb = dict(zip(b["xgboost_inputs"]["transformed_feature_names"], b["xgboost_inputs"]["transformed_feature_values"]))
        L.append(f"| {t} | {ra['target_lag_12']:.3f} (origin-value fallback) | {rb['target_lag_12']} (NaN) | {tb['missing_target_lag_12']:.0f} |")
    # explanation verification via the real API
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    worst = {"shap_additivity": 0.0, "shap_vs_xgb_component": 0.0, "seasonal_vs_component": 0.0, "ets_recon": 0.0,
             "ets_vs_component": 0.0, "contrib_vs_point": 0.0}
    n = 0
    for t in T25 + ["2024-11"]:
        pr = client.post("/api/ml/predict-demand", json={"target_months": [t], "model_version": "1.3.0"}).json()["predictions"][0]
        e = client.post("/api/ml/explain-demand", json={"prediction_id": pr["prediction_id"]}).json()
        x, s, et, w = e["components"]["xgboost"], e["components"]["seasonal_mean_3yr"], e["components"]["ets"], e["weighted_component_contributions"]
        cf = pr["component_forecasts"]
        worst["shap_additivity"] = max(worst["shap_additivity"], abs(x["base_value_mn_kg"] + sum(x["shap_values"]) - x["prediction_mn_kg"]))
        worst["shap_vs_xgb_component"] = max(worst["shap_vs_xgb_component"], abs(x["prediction_mn_kg"] - cf["xgboost_mn_kg"]))
        worst["seasonal_vs_component"] = max(worst["seasonal_vs_component"], abs(s["prediction_mn_kg"] - cf["seasonal_mean_3yr_mn_kg"]))
        assert et["method"] == "ets_state_decomposition", (t, et["method"])
        worst["ets_recon"] = max(worst["ets_recon"], et["decomposition"]["abs_reconstruction_error"])
        worst["ets_vs_component"] = max(worst["ets_vs_component"], abs(et["prediction_mn_kg"] - cf["ets_mn_kg"]))
        worst["contrib_vs_point"] = max(worst["contrib_vs_point"], abs(w["sum_contributions_mn_kg"] - pr["point_forecast_mn_kg"]))
        assert e["model_version"] == "1.3.0"
        n += 1
    L += ["", f"## Explanation endpoint verification on 1.3.0 ({n} targets: all 2025 months + 2024-11)", "",
          "| Check | Max abs error (mn kg) |", "|---|---|"] + [f"| {k} | {v:.2e} |" for k, v in worst.items()] + [""]
    (ROOT / "training" / "reports" / "backtest" / "m1_demand_forecast_v1_3_0" / "COMPARISON_v1_3_0.md").write_text("\n".join(L), encoding="utf-8")
    fix = FIX / "m1_v1_3_0_golden.json"
    if fix.exists():
        raise SystemExit("golden fixture already exists; refusing to overwrite")
    fix.write_text(json.dumps({"_note": "Golden outputs of candidate 1.3.0, generated deliberately; other fixtures preserved.", "model_version": "1.3.0",
                               "predictions": {t: predict_direct_12m(bund["1.3.0"], t) for t in T25 + ["2024-01", "2024-06", "2024-11", "2024-12"]}}, indent=1), encoding="utf-8")
    print("gate:", gate["passed"], "| explanation worst errors:", {k: float(f"{v:.2e}") for k, v in worst.items()})


if __name__ == "__main__":
    main()
