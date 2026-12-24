"""Paired evaluation of arms vs control A and vs frozen v1.3.0 (reads outputs/ only; writes analysis files)."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2])); sys.path.insert(0, str(HERE.parents[1]))
from training.m1_backtest import metrics_table, interval_eval
OUT = HERE / "outputs"
rng = np.random.default_rng(20261224)
BLOCK, NB = 12, 10000


def block_idx(n):
    nblk = int(np.ceil(n / BLOCK))
    starts = rng.integers(0, n - BLOCK + 1, size=(NB, nblk))  # moving blocks
    return (starts[:, :, None] + np.arange(BLOCK)).reshape(NB, -1)[:, :n]


def hac_dm(d, lag=11):
    n = len(d); m = d.mean(); dc = d - m
    g0 = (dc @ dc) / n
    v = g0 + 2 * sum((1 - k / (lag + 1)) * (dc[k:] @ dc[:-k]) / n for k in range(1, lag + 1))
    v = max(v, 1e-12)
    dm = m / np.sqrt(v / n)
    hln = dm * np.sqrt((n + 1 - 2 * 12 + 12 * (12 - 1) / n) / n)  # Harvey-Leybourne-Newey, h=12
    from scipy import stats
    return float(dm), float(2 * (1 - stats.t.cdf(abs(hln), n - 1))), float(hln)


def ess(d, lag=11):
    dc = d - d.mean(); n = len(d); g0 = dc @ dc / n
    if g0 == 0: return float(n)
    rho = [(dc[k:] @ dc[:-k]) / n / g0 for k in range(1, lag + 1)]
    return float(max(1.0, n / max(1.0, 1 + 2 * sum((1 - k / (lag + 1)) * r for k, r in enumerate(rho, 1)))))


def paired(df, a, b, kind):
    """loss(b) - loss(a); negative => b better. kind in {'ens','xgb'}"""
    ea = (df[f"{kind}_{a}"] - df.actual).to_numpy(); eb = (df[f"{kind}_{b}"] - df.actual).to_numpy()
    n = len(df); idx = block_idx(n)
    res = {"n": n, "ess_mae_diff": ess(np.abs(eb) - np.abs(ea))}
    for nm, fn in (("mae", lambda e: np.abs(e).mean(1)), ("rmse", lambda e: np.sqrt((e ** 2).mean(1)))):
        obs = (fn(eb[None]) - fn(ea[None]))[0]
        bs = fn(eb[idx]) - fn(ea[idx])
        lo, hi = np.percentile(bs, [2.5, 97.5])
        res[f"{nm}_diff"] = float(obs); res[f"{nm}_ci95"] = [float(lo), float(hi)]
        res[f"{nm}_prob_better"] = float((bs < 0).mean())
    dm, p, hln = hac_dm(np.abs(eb) - np.abs(ea))
    res["dm_stat"], res["dm_p_hln"] = dm, p
    res["wins_b"] = int((np.abs(eb) < np.abs(ea)).sum()); res["wins_a"] = int((np.abs(eb) > np.abs(ea)).sum())
    return res


def metrics(df, col):
    d = df.rename(columns={col: "_c"})
    t = metrics_table(d, "_c")
    iv = interval_eval(d, "_c")
    return t, iv


def main():
    df = pd.read_csv(OUT / "predictions_arms_2016_2024.csv")
    fz = pd.read_csv(OUT / "frozen_v1_3_0_predictions_same_origins.csv")
    df = df.merge(fz[["target_date", "frozen_ens_v1_3_0", "frozen_xgb"]], on="target_date")
    df["ens_FROZEN"] = df.frozen_ens_v1_3_0; df["xgb_FROZEN"] = df.frozen_xgb
    arms = ["FROZEN", "A", "B", "C", "D", "B_g5", "D_g5", "D_placebo"]
    res = {"n_scoring_origins": len(df), "metrics": {}, "paired_vs_A": {}, "paired_vs_FROZEN": {}, "paired_other": {}}
    for a in arms:
        res["metrics"][a] = {}
        for kind in ("ens", "xgb"):
            t, iv = metrics(df, f"{kind}_{a}")
            res["metrics"][a][kind] = {"metrics": t, "intervals": iv}
    for b in ["B", "C", "D", "B_g5", "D_g5", "D_placebo"]:
        res["paired_vs_A"][b] = {k: paired(df, "A", b, k) for k in ("ens", "xgb")}
        res["paired_vs_FROZEN"][b] = {k: paired(df, "FROZEN", b, k) for k in ("ens", "xgb")}
    for a, b in (("B", "D"), ("C", "D"), ("D_placebo", "D")):
        res["paired_other"][f"{a}->{b}"] = {k: paired(df, a, b, k) for k in ("ens", "xgb")}
    # subsets: later origins where drivers have a meaningful training history
    sub = {}
    for thr in (36, 60):
        s = df[df.ntrain_nonmissing_D >= thr]
        if len(s) >= 24:
            sub[f"ntrain_fx12_ge_{thr}"] = {"n": len(s), "first_target": s.target_date.min(),
                                           **{b: {k: paired(s, "A", b, k) for k in ("ens", "xgb")} for b in ("B", "C", "D")}}
    res["late_origin_subsets"] = sub
    # data coverage / effective training sample
    cov = {"scoring_origins": len(df), "first_target": df.target_date.min(), "last_target": df.target_date.max(),
           "origins_with_driver_missing": {a: int(df[f"driver_missing_at_origin_{a}"].sum()) for a in ["B", "C", "D", "B_g5", "D_g5"]},
           "train_rows_with_fx12_min_med_max": [int(df.ntrain_nonmissing_B.min()), float(df.ntrain_nonmissing_B.median()), int(df.ntrain_nonmissing_B.max())],
           "train_rows_with_fx12_g5_min_med_max": [int(df.ntrain_nonmissing_B_g5.min()), float(df.ntrain_nonmissing_B_g5.median()), int(df.ntrain_nonmissing_B_g5.max())],
           "train_rows_total_min_max": [int(df.ntrain_A.min()), int(df.ntrain_A.max())],
           "origins_with_zero_fx_training_rows": int((df.ntrain_nonmissing_B == 0).sum())}
    res["coverage"] = cov
    # gate (non-inferiority) per existing tolerances on this restricted scoring set
    gate = {}
    for b in ["B", "C", "D", "B_g5", "D_g5", "D_placebo", "A"]:
        mb, ma = res["metrics"][b]["ens"], res["metrics"]["FROZEN"]["ens"]
        g = {"overall_mae_delta": mb["metrics"]["overall"]["mae"] - ma["metrics"]["overall"]["mae"],
             "test_mae_delta": mb["metrics"]["test"]["mae"] - ma["metrics"]["test"]["mae"],
             "overall_rmse_delta": mb["metrics"]["overall"]["rmse"] - ma["metrics"]["overall"]["rmse"],
             "cov80_test_delta_pp": mb["intervals"]["test_2023_2024"]["cov80_pct"] - ma["intervals"]["test_2023_2024"]["cov80_pct"]}
        g["non_inferior"] = bool(g["overall_mae_delta"] <= 0.05 and g["test_mae_delta"] <= 0.10 and g["overall_rmse_delta"] <= 0.10 and g["cov80_test_delta_pp"] >= -5)
        g["measurable_improvement"] = bool(b != "A" and res["paired_vs_FROZEN"].get(b, {}).get("ens", {}).get("mae_ci95", [0, 0])[1] < 0)
        gate[b] = g
    res["gate_vs_frozen_v1_3_0"] = gate
    # 2025 Tea Board evaluation
    d25 = pd.read_csv(OUT / "predictions_arms_tea_board_2025.csv")
    res["tea_board_2025_separate_eval"] = {"n": len(d25), "months": d25.target_date.tolist(),
        **{a: {"ens_mae": float((d25[f"ens_{a}"] - d25.actual).abs().mean()), "ens_rmse": float(np.sqrt(((d25[f"ens_{a}"] - d25.actual) ** 2).mean())),
               "ens_bias": float((d25[f"ens_{a}"] - d25.actual).mean())} for a in ["A", "B", "C", "D"]}}
    (OUT / "analysis_summary.json").write_text(json.dumps(res, indent=2, default=float))
    # compact table
    rows = []
    for a in arms:
        e = res["metrics"][a]["ens"]; x = res["metrics"][a]["xgb"]
        rows.append({"arm": a, "ens_MAE": e["metrics"]["overall"]["mae"], "ens_RMSE": e["metrics"]["overall"]["rmse"], "ens_MAPE": e["metrics"]["overall"]["mape"],
                     "ens_bias": e["metrics"]["overall"]["bias"], "ens_MAE_test2324": e["metrics"]["test"]["mae"],
                     "xgb_MAE": x["metrics"]["overall"]["mae"], "xgb_RMSE": x["metrics"]["overall"]["rmse"],
                     "cov80_2018_24": e["intervals"]["overall_2018_2024"]["cov80_pct"], "cov80_test": e["intervals"]["test_2023_2024"]["cov80_pct"]})
    pd.DataFrame(rows).round(3).to_csv(OUT / "metrics_table.csv", index=False)
    print(pd.DataFrame(rows).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
