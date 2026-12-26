"""Rolling-origin (expanding window), direct h=12 comparison. Pre-specified: primary = RIDGE_F5 (five drivers, buyer=direct imports) vs RIDGE_F4 vs NAIVE_SEASONAL.
Test target t is predicted from features at origin t-12 using a model fitted ONLY on rows whose targets were published by that origin (month <= t-15), min 20 rows."""
import sys, json, platform, warnings
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent)); warnings.filterwarnings("ignore")
from common import *
import sklearn, scipy, xgboost
from scipy import stats
FOLDS = [("F1_2025H1", "2025-01", "2025-06"), ("F2_2025H2", "2025-07", "2025-12"), ("F3_2026H1", "2026-01", "2026-06"), ("F4_2026Jul-Oct", "2026-07", "2026-10")]
def fold_of(t):
    for n, a, b in FOLDS:
        if a <= t <= b: return n
    return "OTHER"
def metrics(y, p):
    y, p = np.asarray(y), np.asarray(p); e = p-y
    ss = ((y-y.mean())**2).sum()
    return dict(n=len(y), MAE=float(np.abs(e).mean()), RMSE=float(np.sqrt((e**2).mean())), MAPE_pct=float(100*np.mean(np.abs(e)/np.abs(y))), sMAPE_pct=float(100*np.mean(2*np.abs(e)/(np.abs(y)+np.abs(p)))), WAPE_pct=float(100*np.abs(e).sum()/np.abs(y).sum()),
                bias=float(e.mean()), R2=float(1-(e**2).sum()/ss) if ss > 0 else None)
def block_bootstrap_ci(d, block=4, B=10000, seed=1):
    rng = np.random.default_rng(seed); n = len(d); nb = int(np.ceil(n/block)); out = []
    for _ in range(B):
        st = rng.integers(0, n-block+1, nb); s = np.concatenate([d[i:i+block] for i in st])[:n]; out.append(s.mean())
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]
def run(df, label):
    df = df.sort_values("month").reset_index(drop=True); assert df["month"].is_monotonic_increasing
    recs = []; coefs = {}
    for _, row in df.iterrows():
        t = row["month"]; tr = train_rows_for(df, t)
        if len(tr) < MIN_TRAIN: continue
        assert tr["month"].map(mi).max() <= mi(t)-H-Y_LAG and (tr["month"] < t).all()
        for name, (tier, algo, feats) in MODELS.items():
            p, c = fit_predict(name, tr, row)
            recs.append(dict(dataset=label, tier=tier, model=name, target_month=t, origin_month=row["origin_month"], fold=fold_of(t), n_train=len(tr), train_last_month=tr["month"].iloc[-1], actual=float(row[TARGET]), predicted=p,
                             target_provenance=row["target_provenance"], derived_target_inputs=int(row["n_derived_target_inputs"])))
            if c is not None and name in ("RIDGE_F5", "RIDGE_F4"): coefs[(name, t)] = c
    P = pd.DataFrame(recs); P["error"] = P["predicted"]-P["actual"]; P["abs_error"] = P["error"].abs(); return P, coefs
def summarize(P, label):
    M = {"overall": {}, "by_fold": {}, "paired": {}, "residuals": {}}
    for m, g in P.groupby("model"): M["overall"][m] = metrics(g["actual"], g["predicted"]); M["overall"][m]["tier"] = g["tier"].iloc[0]
    for (m, f), g in P.groupby(["model", "fold"]): M["by_fold"][f"{m}|{f}"] = metrics(g["actual"], g["predicted"])
    def pair(a, b):
        A = P[P.model == a].set_index("target_month"); B = P[P.model == b].set_index("target_month"); d = (A["abs_error"]-B["abs_error"]).values  # >0 => b better than a
        s = dict(a=a, b=b, n=len(d), mean_abs_err_diff_a_minus_b=float(d.mean()), pct_MAE_change_b_vs_a=float(100*(B["abs_error"].mean()-A["abs_error"].mean())/A["abs_error"].mean()),
                 pct_RMSE_change_b_vs_a=float(100*(np.sqrt((B["error"]**2).mean())-np.sqrt((A["error"]**2).mean()))/np.sqrt((A["error"]**2).mean())),
                 b_better_months=int((d > 0).sum()), a_better_months=int((d < 0).sum()), block_bootstrap95_ci_mean_diff=block_bootstrap_ci(d))
        try: s["wilcoxon_p_two_sided"] = float(stats.wilcoxon(d).pvalue)
        except Exception: s["wilcoxon_p_two_sided"] = None
        s["by_fold_pct_MAE_change"] = {f: float(100*(B.loc[g.index, "abs_error"].mean()-A.loc[g.index, "abs_error"].mean())/A.loc[g.index, "abs_error"].mean()) for f, g in A.groupby(P[P.model == a].set_index("target_month")["fold"])}
        return s
    for a, b in [("RIDGE_F4", "RIDGE_F5"), ("NAIVE_SEASONAL", "RIDGE_F5"), ("NAIVE_SEASONAL", "RIDGE_F4"), ("RIDGE_BASE", "RIDGE_F4"), ("RIDGE_F4", "RIDGE_F5_FULL"), ("XGB_F4", "XGB_F5"), ("RIDGE_F4_a1", "RIDGE_F5_a1"), ("RIDGE_F4_a30", "RIDGE_F5_a30"), ("NAIVE_SEASONAL", "NAIVE_PERSIST")]:
        M["paired"][f"{a}->{b}"] = pair(a, b)
    for m in ("RIDGE_F4", "RIDGE_F5", "NAIVE_SEASONAL"):
        r = P[P.model == m].sort_values("target_month")["error"].values
        M["residuals"][m] = dict(mean=float(r.mean()), sd=float(r.std(ddof=1)), lag1_autocorr=float(np.corrcoef(r[:-1], r[1:])[0, 1]), shapiro_p=float(stats.shapiro(r).pvalue), min=float(r.min()), max=float(r.max()))
    return M
out = {}
prim = load(FIVE_COMMON); P1, C1 = run(prim, "primary_B1_asof_common54")
sens = load(FIVE_COMMON_L6); P2, C2 = run(sens, "sensitivity_B1_fixedlag6_assumed")
# fixed-lag6 restricted to the primary test months (same months as the primary comparison)
P2r = P2[P2.target_month.isin(P1.target_month.unique())].copy()
# exclusion sensitivity: drop test months whose target or inputs include the 3 derived target months
P1x = P1[(P1.target_provenance == "ORIGINAL") & (P1.derived_target_inputs == 0)].copy()
res = dict(primary=summarize(P1, "primary"), sensitivity_fixedlag6_all_test_months=summarize(P2, "sens"), sensitivity_fixedlag6_primary_test_months=summarize(P2r, "sens_r"),
           sensitivity_excluding_derived_target_rows=summarize(P1x, "x") if P1x.target_month.nunique() >= 6 else None)
res["design"] = dict(horizon_months=H, target_publication_lag_assumed=Y_LAG, min_train_rows=MIN_TRAIN, ridge_alpha=RIDGE_ALPHA, xgb_params=XGB_PARAMS, folds=FOLDS,
                     test_months_primary=sorted(P1.target_month.unique().tolist()), n_test_primary=int(P1.target_month.nunique()), n_train_range_primary=[int(P1.n_train.min()), int(P1.n_train.max())],
                     n_test_fixedlag6=int(P2.target_month.nunique()), n_train_range_fixedlag6=[int(P2.n_train.min()), int(P2.n_train.max())], n_test_excluding_derived=int(P1x.target_month.nunique()))
res["software"] = dict(python=platform.python_version(), sklearn=sklearn.__version__, scipy=scipy.__version__, xgboost=xgboost.__version__, numpy=np.__version__, pandas=pd.__version__)
res["input_hashes"] = {p.name: sha(p) for p in (FIVE_COMMON, FIVE_FULL, FIVE_COMMON_L6, FOUR)}
json.dump(res, open(EXP/"metrics.json", "w"), indent=1)
P = pd.concat([P1, P2], ignore_index=True); P.to_csv(EXP/"predictions.csv", index=False)
rows = []
for lab, PP in (("primary_B1_asof_common54", P1), ("sensitivity_B1_fixedlag6_assumed", P2)):
    for (m, f), g in PP.groupby(["model", "fold"]):
        rows.append(dict(dataset=lab, model=m, tier=g["tier"].iloc[0], fold=f, first_target=g.target_month.min(), last_target=g.target_month.max(), n_test=len(g), n_train_min=g.n_train.min(), n_train_max=g.n_train.max(), **metrics(g["actual"], g["predicted"])))
pd.DataFrame(rows).drop(columns=["n"]).to_csv(EXP/"fold_results.csv", index=False)
import pickle; pickle.dump(dict(C1=C1), open(EXP/"scripts/_coef_cache.pkl", "wb"))
for m in ("NAIVE_SEASONAL", "NAIVE_PERSIST", "RIDGE_BASE", "RIDGE_F4", "RIDGE_F5", "RIDGE_F5_FULL", "XGB_F4", "XGB_F5"):
    o = res["primary"]["overall"][m]; print(f"{m:15s} n={o['n']} MAE={o['MAE']:.3f} RMSE={o['RMSE']:.3f} MAPE={o['MAPE_pct']:.2f}% sMAPE={o['sMAPE_pct']:.2f}% bias={o['bias']:.2f} R2={o['R2']:.3f}")
print(json.dumps(res["primary"]["paired"]["RIDGE_F4->RIDGE_F5"], indent=1))
