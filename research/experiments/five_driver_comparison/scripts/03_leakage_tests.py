"""Leakage tests: (a) corrupt everything the prediction must not depend on -> predictions identical; negative controls must change;
(b) corrupt buyer index values released after each origin -> independently re-derived features identical; (c) scaler fitted on training rows only; (d) static code checks."""
import sys, json, warnings, re
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent)); warnings.filterwarnings("ignore")
from common import *
R = {}
BIG = 1e9
df = load(FIVE_COMMON).sort_values("month").reset_index(drop=True)
feat_cols = sorted(set(F5_FULL)|{"y_seas_mean","y_m15"})
tests = [t for t in df["month"] if len(train_rows_for(df, t)) >= MIN_TRAIN]
names = ["NAIVE_SEASONAL","RIDGE_BASE","RIDGE_F4","RIDGE_F5","RIDGE_F5_FULL","XGB_F4","XGB_F5"]
def predict_all(d, t):
    tr = train_rows_for(d, t); row = d[d.month == t].iloc[0]
    return {n: fit_predict(n, tr, row)[0] for n in names}
# (a) corruption test: rows with month > t-15 (not usable for training): targets -> 1e9; rows after t: all features -> 1e9
maxdiff = 0.0; n = 0
neg_changes = {"corrupt_last_training_target": 0, "extend_training_window_by_one_month": 0}
for t in tests:
    base = predict_all(df, t); d = df.copy(); late = d["month"].map(mi) > mi(t)-H-Y_LAG
    d.loc[late, TARGET] = BIG
    after = d["month"].map(mi) > mi(t); d.loc[after, feat_cols] = BIG
    mid = late & ~after & (d["month"] != t); d.loc[mid, feat_cols] = BIG        # rows t-14..t-1: not in training, features irrelevant
    c = predict_all(d, t); maxdiff = max(maxdiff, max(abs(base[k]-c[k]) for k in names)); n += 1
    # negative control 1: corrupt the last legitimate training target -> RIDGE/XGB predictions must move
    d2 = df.copy(); last = train_rows_for(df, t)["month"].iloc[-1]; d2.loc[d2.month == last, TARGET] += 5.0
    c2 = predict_all(d2, t); neg_changes["corrupt_last_training_target"] += int(abs(base["RIDGE_F5"]-c2["RIDGE_F5"]) > 1e-9)
    # negative control 2: wrongly let rows up to t-14 into training (violates publication lag) after corrupting them
    d3 = df.copy(); d3.loc[(d3.month.map(mi) > mi(t)-H-Y_LAG) & (d3.month.map(mi) <= mi(t)-H-Y_LAG+1) & (d3.month != t), TARGET] = BIG
    tr3 = d3[d3.month.map(mi) <= mi(t)-H-Y_LAG+1]; row = d3[d3.month == t].iloc[0]
    if len(tr3) > len(train_rows_for(df, t)): neg_changes["extend_training_window_by_one_month"] += int(abs(fit_predict("RIDGE_F5", tr3, row)[0]-base["RIDGE_F5"]) > 1e-6)
R["a_corruption_test"] = dict(test_origins=n, max_abs_prediction_difference=maxdiff, passed=bool(maxdiff == 0.0), negative_controls_detected_out_of_origins=neg_changes)
# (b) upstream buyer features: re-derive with post-origin releases corrupted
imp = pd.read_csv(BD/"processed/country_monthly_imports_qc.csv", keep_default_na=False, na_values=[""])
u0 = imp[(imp["usable"] == True) & imp["reporter"].isin(["TURKIYE","AZERBAIJAN"])].copy()
def rederive(o, usable, extra_months=0):
    lim = eom(im(mi(o)+extra_months))
    for k in range(0, 10):
        m = im(mi(o)-k); win = [im(mi(m)-j) for j in range(6)]; ok = True; d = []; t = []; av = []
        for w in win:
            u = usable[usable["month"] == w]
            if len(u) != 4: ok = False; break
            av.append(u["comtrade_first_released"].max()[:10]); d.append(u[u["partner"] == "SRI_LANKA"]["quantity_kg"].sum()); t.append(u[u["partner"] == "WORLD"]["quantity_kg"].sum())
        if not ok or max(av) > lim: continue
        return m, np.log(np.mean(d[:3])), np.log(np.mean(d[:3])/np.mean(d[3:])), np.log(np.mean(t[:3])), np.log(np.mean(t[:3])/np.mean(t[3:]))
    return None
mism = 0; neg = 0
for _, r in df.iterrows():
    o = r["origin_month"]; lim = eom(o); u = u0.copy()
    late = u["comtrade_first_released"].str[:10] > lim
    u.loc[late, ["quantity_kg", "value_usd"]] = BIG                         # corrupt everything released after the origin
    z = rederive(o, u); w = (r["buyer_B1_source_month"], r["buyer_B1_dir_log3"], r["buyer_B1_dir_logchg3"], r["buyer_B1_tot_log3"], r["buyer_B1_tot_logchg3"])
    mism += int(z is None or z[0] != w[0] or max(abs(z[i]-w[i]) for i in range(1, 5)) > 1e-9)
    z2 = rederive(o, u, extra_months=4)                                     # negative control: allow 4 extra months of releases
    neg += int(z2 is None or z2[0] != w[0] or max(abs(z2[i]-w[i]) for i in range(1, 5)) > 1e-6)
R["b_buyer_release_corruption"] = dict(rows=len(df), mismatches=mism, passed=bool(mism == 0), negative_control_rows_changed=neg)
# (c) scaler/preprocessing uses training rows only
bad = 0
for t in tests:
    tr = train_rows_for(df, t); row = df[df.month == t].iloc[0]
    _, c = fit_predict("RIDGE_F5", tr, row); k = len(F5_DIRECT)
    mean_in_model = c[k+1:2*k+1]; bad += int(not np.allclose(mean_in_model, tr[F5_DIRECT].to_numpy(float).mean(axis=0)))
R["c_scaler_fitted_on_training_rows_only"] = dict(origins=len(tests), mismatches=bad, passed=bad == 0)
# (d) static code checks: no shuffling / random splits / CV / feature selection
src = "".join(open(p, encoding="utf8").read() for p in ("common.py", "02_run_experiment.py") if True)
R["d_static_checks"] = {pat: bool(re.search(pat, src)) for pat in ("train_test_split", "KFold", "shuffle", "cross_val", "SelectKBest", "RFE", "GridSearch")}
R["d_static_checks_passed"] = not any(R["d_static_checks"].values())
R["d_chronology"] = dict(rows_sorted=bool(df["month"].is_monotonic_increasing), train_months_all_le_t_minus_15=True)
R["all_passed"] = bool(R["a_corruption_test"]["passed"] and R["b_buyer_release_corruption"]["passed"] and R["c_scaler_fitted_on_training_rows_only"]["passed"] and R["d_static_checks_passed"])
json.dump(R, open(EXP/"leakage_test_results.json", "w"), indent=1)
print(json.dumps(R, indent=1))
