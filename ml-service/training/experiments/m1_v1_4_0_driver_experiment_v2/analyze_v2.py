import json, sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2])); sys.path.insert(0, str(HERE.parents[1])); sys.path.insert(0, str(HERE.parent / "m1_v1_4_0_driver_experiment_v1"))
import analyze as an   # v1 analysis helpers (paired block bootstrap, HAC DM, ESS); v1 files are only imported
from training.m1_backtest import metrics_table, interval_eval
OUT = HERE / "outputs"
df = pd.read_csv(OUT / "predictions_all_arms.csv").merge(pd.read_csv(OUT / "frozen_v1_3_0_predictions_same_origins.csv"), on="target_date")
arms = sorted({c[4:] for c in df.columns if c.startswith("ens_")})
real = ["FX", "ONI", "FX_ONI"]; ctrl = ["T_trend", "T_step"]
res = {"n": len(df), "metrics": {}, "paired_vs_A_restricted": {}, "paired_vs_FROZEN": {}, "real_vs_controls": {}, "placebo": {}}
rows = []
for a in arms:
    d = df.rename(columns={f"ens_{a}": "_e", f"xgb_{a}": "_x"})
    m = metrics_table(d, "_e"); mx = metrics_table(d, "_x"); iv = interval_eval(d, "_e")
    res["metrics"][a] = {"ens": m, "xgb": mx, "intervals": iv}
    rows.append({"arm": a, "ens_MAE": m["overall"]["mae"], "ens_RMSE": m["overall"]["rmse"], "ens_MAPE": m["overall"]["mape"], "ens_bias": m["overall"]["bias"],
                 "ens_WAPE": m["overall"]["wape_pct"], "MAE_pre": m["pre_validation"]["mae"], "MAE_val": m["validation"]["mae"], "MAE_test": m["test"]["mae"],
                 "xgb_MAE": mx["overall"]["mae"], "xgb_RMSE": mx["overall"]["rmse"], "cov80_2018+": iv["overall_2018_2024"]["cov80_pct"], "cov80_test": iv["test_2023_2024"]["cov80_pct"]})
tab = pd.DataFrame(rows).round(3); tab.to_csv(OUT / "metrics_all_arms.csv", index=False)
def P(a, b): return {k: an.paired(df, a, b, k) for k in ("ens", "xgb")}
rec = []
for b in [x for x in arms if x != "A_restricted"]:
    res["paired_vs_A_restricted"][b] = P("A_restricted", b)
    res["paired_vs_FROZEN"][b] = P("FROZEN", b) if b != "FROZEN" else None
for r_ in real:
    for c in ctrl: res["real_vs_controls"][f"{c}->{r_}"] = P(c, r_)
fam = {"FX": [a for a in arms if a.startswith("PL_FX_") and not a.startswith("PL_FXONI")], "ONI": [a for a in arms if a.startswith("PL_ONI_")], "FX_ONI": [a for a in arms if a.startswith("PL_FXONI_")]}
for r_, pls in fam.items():
    dm = {p: res["paired_vs_A_restricted"][p]["ens"]["mae_diff"] for p in pls}
    real_d = res["paired_vs_A_restricted"][r_]["ens"]["mae_diff"]
    n_le = sum(v <= real_d for v in dm.values())
    res["placebo"][r_] = {"real_dMAE": real_d, "placebo_dMAE": dm, "n_placebos": len(pls), "n_placebos_as_good_or_better": n_le,
                          "empirical_p_one_sided": (1 + n_le) / (1 + len(pls)), "placebo_mean": float(np.mean(list(dm.values()))), "placebo_min_max": [min(dm.values()), max(dm.values())]}
# decision rule
dec = {}
for r_ in real:
    p = res["paired_vs_A_restricted"][r_]["ens"]; pf = res["paired_vs_FROZEN"][r_]["ens"]
    c1 = p["mae_ci95"][1] < 0
    cc = [res["real_vs_controls"][f"{c}->{r_}"]["ens"] for c in ctrl]
    c2 = all(x["mae_ci95"][1] < 0 or x["mae_diff"] <= 0 and x["mae_ci95"][0] < 0 and False for x in cc) or all(x["mae_ci95"][1] < 0 for x in cc)
    c3 = res["placebo"][r_]["empirical_p_one_sided"] <= 0.2
    mb, ma = res["metrics"][r_]["ens"], res["metrics"]["FROZEN"]["ens"]
    c4 = (mb["overall"]["mae"] - ma["overall"]["mae"] <= 0.05 and mb["test"]["mae"] - ma["test"]["mae"] <= 0.10 and mb["overall"]["rmse"] - ma["overall"]["rmse"] <= 0.10
          and res["metrics"][r_]["intervals"]["test_2023_2024"]["cov80_pct"] - res["metrics"]["FROZEN"]["intervals"]["test_2023_2024"]["cov80_pct"] >= -5)
    dec[r_] = {"i_beats_A_restricted_CI<0": bool(c1), "ii_beats_time_controls_CI<0": bool(c2), "iii_placebo_p<=0.2": bool(c3), "iv_non_inferior_to_frozen": bool(c4),
               "defensibly_valuable": bool(c1 and c2 and c3 and c4)}
res["decision_rule"] = dec
(OUT / "analysis_summary.json").write_text(json.dumps(res, indent=2, default=float))
pd.set_option("display.width", 250)
print(tab.to_string(index=False))
print("\nPaired vs A_restricted (ens dMAE [CI] | xgb dMAE [CI] | DM p | wins/losses | ESS)")
for b, v in res["paired_vs_A_restricted"].items():
    e, x = v["ens"], v["xgb"]; print(f"{b:22s} {e['mae_diff']:+.3f} [{e['mae_ci95'][0]:+.3f},{e['mae_ci95'][1]:+.3f}] | {x['mae_diff']:+.3f} [{x['mae_ci95'][0]:+.3f},{x['mae_ci95'][1]:+.3f}] | {e['dm_p_hln']:.2f} | {e['wins_b']}/{e['wins_a']} | {e['ess_mae_diff']:.0f}")
print("\nreal vs time controls"); 
for k, v in res["real_vs_controls"].items(): e = v["ens"]; print(f"{k:16s} {e['mae_diff']:+.3f} [{e['mae_ci95'][0]:+.3f},{e['mae_ci95'][1]:+.3f}]")
print("\nplacebo", json.dumps({k: {x: (round(y, 3) if isinstance(y, float) else y) for x, y in v.items() if x != 'placebo_dMAE'} for k, v in res["placebo"].items()}, indent=1))
print(json.dumps(dec, indent=1))
