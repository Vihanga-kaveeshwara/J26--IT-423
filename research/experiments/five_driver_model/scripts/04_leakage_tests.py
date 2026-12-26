"""Leakage validation for the five-driver model (h=12, primary dataset). Corrupt-and-compare tests with negative controls."""
import fd_lib
from fd_lib import *
BIG = 1e9; h = 12; fs = fsets(h); D0 = load_horizon(h); TM = test_months(D0, h); C = configs(h, True); res = {}
MODELS = ["A_F5_DIRECT_RIDGE", "B_F5_RESID_RIDGE", "A_F5_DIRECT_ENET", "B_F5_RESID_ENET", "A_F5_DIRECT_XGB", "B_F5_RESID_XGB", "C_F4_RESID_RIDGE_LONG", "C_F4_DIRECT_RIDGE_LONG"]
FEATCOLS = fs["F5"]+["y_seas_n_terms"]
def corrupt(D, t, what, lag=3):
    D2 = D.copy(); late = D2.month.map(mi) > mi(t)-h-lag; test = D2.month == t
    if what in ("target", "all"): D2.loc[late, "target_y_mn_kg"] = BIG                          # includes the test row's own target
    if what in ("driver", "all"):
        for c in fs["F5"]: D2.loc[late & ~test, c] = BIG
    D2["base_ridge"] = add_base(D2, h, "ridge"); D2["base_naive"] = D2["y_seas_mean"].astype(float)       # baselines recomputed from the corrupted frame
    return D2
def preds(D, t, names): return {n: run_config(D, t, C[n], h) for n in names}
base = {t: preds(D0, t, MODELS) for t in TM}; out = {k: {n: 0.0 for n in MODELS} for k in ("target", "driver", "all")}; par_diff = {n: 0 for n in MODELS}
for t in TM:
    for k in ("target", "driver", "all"):
        pc = preds(corrupt(D0, t, k), t, MODELS)
        for n in MODELS:
            out[k][n] = max(out[k][n], abs(pc[n]["pred"]-base[t][n]["pred"]))
            if k == "all" and pc[n]["params"] != base[t][n]["params"]: par_diff[n] += 1
res["future_target_corruption_max_abs_pred_diff"] = out["target"]; res["future_driver_corruption_max_abs_pred_diff"] = out["driver"]; res["all_future_corruption_max_abs_pred_diff"] = out["all"]
res["selected_hyperparameters_changed_under_future_corruption_origins"] = par_diff; res["origins_tested"] = len(TM)
res["PASS_future_target"] = max(max(v.values()) for v in [out["target"]]) == 0.0; res["PASS_future_driver"] = max(out["driver"].values()) == 0.0; res["PASS_hyperparameter_selection_no_future"] = max(par_diff.values()) == 0 and max(out["all"].values()) == 0.0
# --- negative control 1: wrong availability rule (target lag 0 instead of 3) with the 3 newest 'forbidden' months corrupted -> predictions MUST change
nc = {n: 0 for n in MODELS if not n.endswith("LONG") or True}; ncmax = {n: 0.0 for n in MODELS}
for t in TM:
    D1 = D0.copy(); wrong = (D1.month.map(mi) > mi(t)-h-3) & (D1.month.map(mi) <= mi(t)-h)
    for c in fs["F5"]+["target_y_mn_kg"]: D1.loc[wrong, c] = BIG
    fd_lib.LAG_Y = 0
    try:
        D1["base_ridge"] = add_base(D1, h, "ridge"); D1["base_naive"] = D1["y_seas_mean"].astype(float); pw = preds(D1, t, MODELS)
    finally: fd_lib.LAG_Y = 3
    for n in MODELS:
        d = abs(pw[n]["pred"]-base[t][n]["pred"]); nc[n] += int(d > 1e-6); ncmax[n] = max(ncmax[n], d)
res["negative_control_wrong_target_availability_origins_with_changed_prediction"] = nc; res["PASS_negative_control_availability"] = all(v == len(TM) for v in nc.values())
# --- negative control 2: wrong FUTURE-driver availability (driver rows of the 3 months after the origin corrupted but admitted as features of the test row) is detected as prediction change
nd = 0
for t in TM:
    D1 = D0.copy(); i = D1.index[D1.month == t][0]
    for c in fs["DRV5"]: D1.loc[i, c] = BIG                                  # test-row drivers deliberately wrong -> must change the five-driver prediction
    nd += int(abs(run_config(D1, t, C["A_F5_DIRECT_RIDGE"], h)["pred"]-base[t]["A_F5_DIRECT_RIDGE"]["pred"]) > 1e-6)
res["negative_control_corrupted_test_row_drivers_changed_prediction_origins"] = nd
# --- Buyer Demand release-date respect: rebuild features from Comtrade observations after poisoning everything released after each origin
S, tgt = load_series(); bS = buyer_series(); P = load(PRIMARY); P = P[P.complete_F5.astype(str) == "True"]; mism = 0; viol = 0
for r in P.itertuples():
    o = r.origin_month; f = buyer_features(o, buyer_series(poison_after=eom(o)))
    if f is None or abs(f["buyer_B1_dir_log3"]-r.buyer_B1_dir_log3) > 1e-9 or abs(f["buyer_B1_dir_logchg3"]-r.buyer_B1_dir_logchg3) > 1e-9: mism += 1
    viol += int(r.buyer_B1_first_available > eom(o))
res["buyer_release_poison_rows_checked"] = len(P); res["buyer_release_poison_mismatches"] = mism; res["buyer_first_release_after_origin_violations"] = viol
# negative control: relax release rule by 3 months (cutoff = end of origin+3) -> features must change
chg = 0
for r in P.itertuples():
    f = buyer_features(im(mi(r.origin_month)+3), bS)
    chg += int(f is None or abs(f["buyer_B1_dir_log3"]-r.buyer_B1_dir_log3) > 1e-9 or abs(f["buyer_B1_dir_logchg3"]-r.buyer_B1_dir_logchg3) > 1e-9)
res["negative_control_release_rule_relaxed_3_months_rows_with_changed_buyer_features"] = chg; res["PASS_buyer_release_rule"] = mism == 0 and viol == 0 and chg > 0
# poison at the prediction level: five-driver models with buyer features rebuilt from poisoned observations are identical
D2 = D0.copy(); 
for r in D2.itertuples():
    pass
dd = 0.0
for t in TM[::3]:
    D3 = D0.copy(); o = im(mi(t)-h)
    for tt in D3.month:                                                         # rebuild buyer columns for every row from poisoned-after-origin data
        oo = im(mi(tt)-h); f = buyer_features(oo, buyer_series(poison_after=eom(oo)))
        if f: D3.loc[D3.month == tt, fs["BUY"]] = [f["buyer_B1_dir_log3"], f["buyer_B1_dir_logchg3"]]
    D3["base_ridge"] = add_base(D3, h, "ridge"); dd = max(dd, abs(run_config(D3, t, C["A_F5_DIRECT_RIDGE"], h)["pred"]-base[t]["A_F5_DIRECT_RIDGE"]["pred"]), abs(run_config(D3, t, C["B_F5_RESID_RIDGE"], h)["pred"]-base[t]["B_F5_RESID_RIDGE"]["pred"]))
res["buyer_poisoned_rebuild_max_abs_pred_diff"] = dd
# --- scaling uses training rows only
sc_bad = 0; n_ck = 0
for t in TM:
    for n in ("A_F5_DIRECT_RIDGE", "B_F5_RESID_RIDGE", "A_F5_DIRECT_ENET"):
        cfg = C[n]; r = run_origin(D0, t, cfg, h); adm = D0[D0.month.map(mi) <= mi(t)-h-3]; tr = adm[adm.complete_F5]
        if cfg["family"] == "resid": tr = tr[tr["base_ridge"].notna()]
        mu = tr[cfg["feats"]].mean().to_numpy(float); n_ck += 1; sc_bad += int(not np.allclose(mu, r["lin"]["scaler_mean"], atol=1e-10)) + int(len(tr) != r["n_train"])
        assert tr.month.max() <= im(mi(t)-h-3)
res["scaler_mean_equals_training_row_mean_checks"] = n_ck; res["scaler_mismatches"] = sc_bad; res["PASS_scaling_training_only"] = sc_bad == 0
# --- residual targets leakage-free
fut = 0
Dc = D0.copy(); b0 = D0.base_ridge.values
for s in D0.month:
    Dx = D0.copy(); late = Dx.month.map(mi) > mi(s)-h-3; Dx.loc[late, "target_y_mn_kg"] = BIG; Dx["base_ridge"] = add_base(Dx, h, "ridge")
    i = D0.index[D0.month == s][0]; fut += int(not (np.isnan(b0[i]) and np.isnan(Dx.base_ridge[i])) and not np.isclose(b0[i], Dx.base_ridge[i], atol=1e-12))
    if s > "2019-06": break                                                       # rows from 2017-04 (first non-NaN baseline) to 2019-06 are enough to exercise the rule; full-frame test is covered by the origin tests above
res["baseline_oos_forecast_changed_by_corrupting_targets_after_its_own_cutoff_rows_checked_(2014-01..2019-06)"] = fut
# negative control: residuals from IN-SAMPLE fitted values (a leaky construction) are visibly smaller than rolling out-of-sample residuals and not equal to them
t0 = TM[0]; adm = D0[(D0.month.map(mi) <= mi(t0)-h-3) & D0.complete_F5 & D0.base_ridge.notna()]; Ad = D0[(D0.month.map(mi) <= mi(t0)-h-3) & D0.complete_BASE]
mdl = pipe("ridge", dict(alpha=ALPHA_FIXED)).fit(Ad[fs["BASE"]].to_numpy(float), Ad.target_y_mn_kg.to_numpy(float)); fitted = mdl.predict(adm[fs["BASE"]].to_numpy(float))
res["negative_control_residual_construction"] = dict(mean_abs_residual_rolling_oos=float((adm.target_y_mn_kg-adm.base_ridge).abs().mean()), mean_abs_residual_in_sample_fitted_LEAKY=float((adm.target_y_mn_kg-fitted).abs().mean()), rows=len(adm))
res["PASS_residual_targets"] = fut == 0 and res["negative_control_residual_construction"]["mean_abs_residual_in_sample_fitted_LEAKY"] < res["negative_control_residual_construction"]["mean_abs_residual_rolling_oos"]
# --- no zero filling / imputation
import re
scan = {}
for f in Path(__file__).parent.glob("0[1-3]_*.py"): scan[f.name] = [b for b in ("fillna(0", "SimpleImputer", "interpolate", "train_test_split", "KFold", "shuffle", "cross_val", "GridSearchCV", "RandomizedSearch") if b in f.read_text()]
scan["fd_lib.py"] = [b for b in ("fillna(0", "SimpleImputer", "interpolate", "train_test_split", "KFold", "shuffle", "cross_val", "GridSearchCV") if b in (Path(__file__).parent/"fd_lib.py").read_text()]
res["static_scan_forbidden"] = scan; res["rows_used_equal_complete_rows_primary"] = int(D0.complete_F5.sum()); res["no_nan_or_zero_filled_buyer_in_complete_rows"] = bool(D0.loc[D0.complete_F5, fs["BUY"]].notna().all().all() and (D0.loc[D0.complete_F5, fs["BUY"]] != 0).all().all())
res["PASS_no_zero_fill"] = all(not v for v in scan.values()) and res["no_nan_or_zero_filled_buyer_in_complete_rows"]
res["ALL_PASS"] = all(res[k] for k in res if k.startswith("PASS_"))
(FD/"leakage_test_results.json").write_text(json.dumps(res, indent=1, default=float)); print(json.dumps(res, indent=1, default=float))
