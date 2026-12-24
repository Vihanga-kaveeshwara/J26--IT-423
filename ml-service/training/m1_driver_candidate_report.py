"""Backtest comparison v1.4.0 candidate vs frozen v1.3.0 on identical origins (reads stored predictions only)."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE))
from training import m1_backtest as bt
from training.m1_paired_stats import paired_compare
OUT = HERE / "reports" / "m1_v1_4_0_driver_candidate"
c = bt.load_predictions(bt.BACKTEST_ROOT / "m1_demand_forecast_v1_4_0")
b = bt.load_predictions(bt.BACKTEST_ROOT / "m1_demand_forecast_v1_3_0")
m = c.merge(b[["target_date", "combo_mean_xgb", "xgboost_selected", "actual"]].rename(columns={"combo_mean_xgb": "ens_V130", "xgboost_selected": "xgb_V130", "actual": "actual_b"}), on="target_date")
assert len(m) == len(c) == len(b) == 152 and (m.actual - m.actual_b).abs().max() == 0 and (c.target_date == b.target_date).all()
arms = sorted({x[4:] for x in m.columns if x.startswith("ens_")})
rows = []; res = {"n_origins": len(m), "identical_origins_and_targets": True, "paired_vs_V130": {}, "paired_vs_A_restricted": {}, "paired_vs_T_step": {}}
for a in arms:
    d = m.rename(columns={f"ens_{a}": "_e", f"xgb_{a}": "_x"}); t = bt.metrics_table(d, "_e"); tx = bt.metrics_table(d, "_x"); iv = bt.interval_eval(d, "_e")
    rows.append({"arm": a, "ens_MAE": t["overall"]["mae"], "ens_RMSE": t["overall"]["rmse"], "ens_MAPE": t["overall"]["mape"], "ens_bias": t["overall"]["bias"], "ens_WAPE": t["overall"]["wape_pct"],
                 "MAE_pre": t["pre_validation"]["mae"], "MAE_val": t["validation"]["mae"], "MAE_test_2023_24": t["test"]["mae"], "xgb_MAE": tx["overall"]["mae"],
                 "cov80_2018+": iv["overall_2018_2024"]["cov80_pct"], "cov80_test": iv["test_2023_2024"]["cov80_pct"], "n_train_min": int(m[f"ntrain_{a}"].min()) if f"ntrain_{a}" in m else None})
tab = pd.DataFrame(rows).round(3); tab.to_csv(OUT / "backtest_metrics_all_arms.csv", index=False)
act = m.actual.to_numpy()
for a in arms:
    if a == "V130": continue
    for k in ("ens", "xgb"):
        res["paired_vs_V130"].setdefault(a, {})[k] = paired_compare(act, m[f"{k}_V130"].to_numpy(), m[f"{k}_{a}"].to_numpy())
        if a != "A_restricted": res["paired_vs_A_restricted"].setdefault(a, {})[k] = paired_compare(act, m[f"{k}_A_restricted"].to_numpy(), m[f"{k}_{a}"].to_numpy())
for a in ("FX", "ONI", "FX_ONI"):
    res["paired_vs_T_step"][a] = {k: paired_compare(act, m[f"{k}_T_step"].to_numpy(), m[f"{k}_{a}"].to_numpy()) for k in ("ens", "xgb")}
fam = {"FX": [x for x in arms if x.startswith("PL_FX_") and not x.startswith("PL_FXONI")], "ONI": [x for x in arms if x.startswith("PL_ONI_")], "FX_ONI": [x for x in arms if x.startswith("PL_FXONI_")]}
res["placebo"] = {}
for r, pls in fam.items():
    real = res["paired_vs_A_restricted"][r]["ens"]["mae_diff"]; d = {p: res["paired_vs_A_restricted"][p]["ens"]["mae_diff"] for p in pls}
    nle = sum(v <= real for v in d.values())
    res["placebo"][r] = {"real_dMAE_vs_A": real, "placebo_dMAE": d, "n_as_good_or_better": nle, "n": len(pls), "empirical_p": (1 + nle) / (1 + len(pls))}
# decision rule (same as experiment v2, fixed in advance)
dec = {}
for r in ("FX", "ONI", "FX_ONI"):
    p = res["paired_vs_A_restricted"][r]["ens"]; pt = res["paired_vs_T_step"][r]["ens"]
    c1 = p["mae_ci95"][1] < 0; c2 = pt["mae_ci95"][1] < 0; c3 = res["placebo"][r]["empirical_p"] <= 0.2
    pv = res["paired_vs_V130"][r]["ens"]
    dec[r] = {"beats_control_CI<0": bool(c1), "beats_time_step_control_CI<0": bool(c2), "placebo_p<=0.2": bool(c3),
              "beats_V130_CI<0": bool(pv["mae_ci95"][1] < 0), "defensibly_valuable": bool(c1 and c2 and c3 and pv["mae_ci95"][1] < 0)}
res["decision_rule"] = dec
(OUT / "paired_analysis.json").write_text(json.dumps(res, indent=2, default=float))
pd.set_option("display.width", 250); print(tab.to_string(index=False))
for a in ["A_restricted", "FX", "ONI", "FX_ONI", "T_step"]:
    e = res["paired_vs_V130"][a]["ens"]; x = res["paired_vs_V130"][a]["xgb"]
    print(f"vs V130 {a:13s} dMAE {e['mae_diff']:+.3f} [{e['mae_ci95'][0]:+.3f},{e['mae_ci95'][1]:+.3f}] dRMSE {e['rmse_diff']:+.3f} [{e['rmse_ci95'][0]:+.3f},{e['rmse_ci95'][1]:+.3f}] xgb {x['mae_diff']:+.3f} DMp {e['dm_p_hln']:.2f} ESS {e['ess_mae_diff']:.0f} w/l {e['wins_new']}/{e['wins_base']}")
for a in ["FX", "ONI", "FX_ONI", "T_step"]:
    e = res["paired_vs_A_restricted"][a]["ens"]; print(f"vs A_restricted {a:8s} dMAE {e['mae_diff']:+.3f} [{e['mae_ci95'][0]:+.3f},{e['mae_ci95'][1]:+.3f}] DMp {e['dm_p_hln']:.2f}")
for a in ["FX", "ONI", "FX_ONI"]:
    e = res["paired_vs_T_step"][a]["ens"]; print(f"vs T_step {a:8s} dMAE {e['mae_diff']:+.3f} [{e['mae_ci95'][0]:+.3f},{e['mae_ci95'][1]:+.3f}]")
print(json.dumps({k: {x: (round(y, 3) if isinstance(y, float) else y) for x, y in v.items() if x != "placebo_dMAE"} for k, v in res["placebo"].items()}))
print({k: {kk: round(vv, 3) for kk, vv in v["placebo_dMAE"].items()} for k, v in res["placebo"].items()})
print(json.dumps(dec, indent=1))
