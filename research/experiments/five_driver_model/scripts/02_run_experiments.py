"""Rolling-origin (expanding window, refit every month) evaluation of five-driver, four-driver, target-history and naive models at h=12 (primary), 6 and 3 (separate)."""
from fd_lib import *
from scipy import stats
import sklearn, scipy
rng = np.random.default_rng(20261227); rows = []; contrib = []; tuned = []; summary = {}
HOR = {12: True, 6: False, 3: False}          # horizon -> full model set?
if len(sys.argv) > 1: HOR = {int(a): HOR[int(a)] for a in sys.argv[1:]}
for h, full in HOR.items():
    D = load_horizon(h); TM = test_months(D, h); C = configs(h, full); summary[h] = dict(test_months=[TM[0], TM[-1]], n_test=len(TM), rows=len(D), complete_F5=int(D.complete_F5.sum()))
    for name, cfg in C.items():
        for t in TM:
            r = run_config(D, t, cfg, h); act = float(D.loc[D.month == t, "target_y_mn_kg"].iloc[0])
            rows.append(dict(horizon=h, model=name, role=cfg["role"], family=cfg["family"], algo=cfg["algo"], exploratory=cfg["exploratory"], target_month=t, origin_month=im(mi(t)-h), fold=fold_of(t), n_train=r["n_train"], train_first=r["train_first"], train_last=r["train_last"],
                             actual=act, predicted=r["pred"], error=r["pred"]-act, abs_error=abs(r["pred"]-act), baseline_forecast=r["baseline"], residual_pred=r["resid_pred"], params=r["params"], n_inner_folds=r["n_inner_folds"], inner_mae=r["inner_mae"], tuned_default=r["tuned_default"]))
            if "lin" in r:
                L = r["lin"]
                for f, c, z in zip(L["feats"], L["coef"], L["z"]): contrib.append(dict(horizon=h, model=name, target_month=t, feature=f, coef_std=float(c), z_test=float(z), contribution=float(c*z), intercept=L["intercept"]))
            if "imp" in r:
                for f, v in r["imp"].items(): contrib.append(dict(horizon=h, model=name, target_month=t, feature=f, coef_std=None, z_test=None, contribution=None, importance_gain=float(v)))
    print("horizon", h, "done", summary[h], flush=True)
P = pd.DataFrame(rows); P.to_csv(FD/"predictions.csv", index=False); pd.DataFrame(contrib).to_csv(FD/"contributions_per_origin.csv", index=False)
# ---- metrics and folds
M = {}; FR = []
for (h, m), g in P.groupby(["horizon", "model"]):
    M.setdefault(str(h), {})[m] = dict(**metrics(g.actual, g.predicted), n_train_min=None if g.n_train.isna().all() else int(g.n_train.min()), n_train_max=None if g.n_train.isna().all() else int(g.n_train.max()), role=g.role.iloc[0], exploratory=bool(g.exploratory.iloc[0]))
for (h, m, f), g in P.groupby(["horizon", "model", "fold"]): FR.append(dict(horizon=h, model=m, fold=f, n_test=len(g), n_train_min=g.n_train.min(), n_train_max=g.n_train.max(), **metrics(g.actual, g.predicted)))
pd.DataFrame(FR).to_csv(FD/"fold_results.csv", index=False)
# ---- paired inference (per horizon; absolute loss + squared loss)
def dm_p(d, L_):
    d = np.asarray(d, float); n = len(d); m = d.mean(); g = [((d-m)[k:]*(d-m)[:n-k]).sum()/n for k in range(L_+1)]; var = max((g[0]+2*sum((1-k/(L_+1))*g[k] for k in range(1, L_+1)))/n, 1e-12)
    return float(2*stats.t.sf(abs(m/np.sqrt(var)*np.sqrt((n-1)/n)), n-1))
def block_ci(d, Lb, B=4000):
    d = np.asarray(d); n = len(d); out = []
    for _ in range(B): i = rng.integers(0, n-Lb+1, int(np.ceil(n/Lb))); out.append(np.concatenate([d[j:j+Lb] for j in i])[:n].mean())
    return [float(v) for v in np.quantile(out, [.025, .975])]
def paired(h, a, b, label):
    g = P[P.horizon == h]; x = g[g.model == a].set_index("target_month"); y = g[g.model == b].set_index("target_month"); idx = x.index.intersection(y.index)
    r = dict(horizon=h, comparison=label, a=a, b=b, n=len(idx), MAE_a=float(x.loc[idx, "abs_error"].mean()), MAE_b=float(y.loc[idx, "abs_error"].mean()), RMSE_a=float(np.sqrt((x.loc[idx, "error"]**2).mean())), RMSE_b=float(np.sqrt((y.loc[idx, "error"]**2).mean())))
    r["MAE_change_pct_b_vs_a"] = 100*(r["MAE_b"]/r["MAE_a"]-1); r["RMSE_change_pct_b_vs_a"] = 100*(r["RMSE_b"]/r["RMSE_a"]-1)
    for loss in ("abs", "sq"):
        d = (x.loc[idx, "error"].abs()-y.loc[idx, "error"].abs()) if loss == "abs" else (x.loc[idx, "error"]**2-y.loc[idx, "error"]**2); d = d.values   # + => b better
        ac = pd.Series(d).autocorr(1); ne = len(d)*(1-ac)/(1+ac) if ac > 0 else len(d)
        r[loss] = dict(mean_diff_a_minus_b=float(d.mean()), months_b_better=int((d > 0).sum()), acf1=float(ac), n_eff=float(ne), DM_HAC_L2_p=dm_p(d, 2), DM_HAC_L5_p=dm_p(d, 5), block3_CI=block_ci(d, 3), block6_CI=block_ci(d, 6), wilcoxon_p=float(stats.wilcoxon(d).pvalue) if np.any(d != 0) else None)
    return r
PAIRS = [("A_F5_DIRECT_RIDGE", "B_F5_RESID_RIDGE", "A vs B: five-driver direct vs baseline-plus-residual"), ("C_F4_DIRECT_RIDGE_RESTR", "A_F5_DIRECT_RIDGE", "four- vs five-driver, direct, identical rows"),
         ("C_F4_RESID_RIDGE_RESTR", "B_F5_RESID_RIDGE", "four- vs five-driver, residual, identical rows"), ("C_F4_DIRECT_RIDGE_LONG", "A_F5_DIRECT_RIDGE", "four-driver long history vs five-driver direct"),
         ("C_F4_RESID_RIDGE_LONG", "B_F5_RESID_RIDGE", "four-driver residual long history vs five-driver residual"), ("D_BASE_RIDGE_LONG", "A_F5_DIRECT_RIDGE", "target-history long vs five-driver direct"),
         ("D_BASE_RIDGE_LONG", "B_F5_RESID_RIDGE", "target-history long vs five-driver residual"), ("D_BASE_RIDGE_RESTR", "B_F5_RESID_RIDGE", "target-history on five-driver rows vs five-driver residual"),
         ("E_NAIVE_SEASONAL", "A_F5_DIRECT_RIDGE", "seasonal naive vs five-driver direct"), ("E_NAIVE_SEASONAL", "B_F5_RESID_RIDGE", "seasonal naive vs five-driver residual"), ("E_NAIVE_SEASONAL", "D_BASE_RIDGE_LONG", "seasonal naive vs target-history long"),
         ("A_F5_DIRECT_RIDGE_A10", "A_F5_DIRECT_RIDGE", "alpha fixed 10 vs nested-tuned (direct five-driver)"), ("C_F4_DIRECT_RIDGE_LONG", "C_F4_RESID_RIDGE_LONG", "four-driver long: direct vs residual"),
         ("A_F5_DIRECT_ENET", "B_F5_RESID_ENET", "Elastic Net: five-driver direct vs residual"), ("C_F4_DIRECT_RIDGE_RESTR", "C_F4_RESID_RIDGE_RESTR", "four-driver restricted: direct vs residual")]
INF = []
for h in sorted(set(P.horizon)):
    have = set(P[P.horizon == h].model)
    for a, b, l in PAIRS:
        if a in have and b in have: INF.append(paired(h, a, b, l))
# ---- reproduction check vs earlier studies (h=12)
chk = {}; old = pd.read_csv(FD.parents[0]/"five_driver_comparison/predictions.csv"); old = old[old.dataset == "primary_B1_asof_common54"].pivot(index="target_month", columns="model", values="predicted")
g12 = P[P.horizon == 12].pivot(index="target_month", columns="model", values="predicted")
for a, b in [("A_F5_DIRECT_RIDGE_A10", "RIDGE_F5"), ("C_F4_DIRECT_RIDGE_RESTR_A10", "RIDGE_F4"), ("D_BASE_RIDGE_RESTR", "RIDGE_BASE"), ("E_NAIVE_SEASONAL", "NAIVE_SEASONAL")]: chk[f"{a} vs previous {b}"] = float((g12[a]-old[b]).abs().max())
oldl = pd.read_csv(FD.parents[0]/"five_driver_comparison/long_history_comparison/predictions.csv"); oldl = oldl[oldl.dataset == "test22"].pivot(index="target_month", columns="model", values="predicted")
for a, b in [("C_F4_DIRECT_RIDGE_LONG", "C_LONG_F4"), ("D_BASE_RIDGE_LONG", "B_LONG_BASE")]:
    if a in g12:
        if a == "C_F4_DIRECT_RIDGE_LONG": chk[f"{a} (nested-tuned) vs long-history study {b} (alpha 10)"] = float((g12[a]-oldl[b]).abs().max())
        else: chk[f"{a} vs long-history study {b}"] = float((g12[a]-oldl[b]).abs().max())
cfg = dict(horizons=list(HOR), primary_horizon=12, min_train_rows=MIN_TRAIN, training_rule="target month <= t - h - 3 (assumed Tea Board publication lag 3 months)", refit="every test month, expanding window", baseline_stage="Ridge alpha=10 on the 8 target-history features, long history (>=36 rows), rolling out-of-sample forecasts",
           nested_tuning=dict(ridge_grid=[g["alpha"] for g in RIDGE_GRID], enet_grid=ENET_GRID, min_inner_train=MIN_INNER, min_inner_folds=MIN_FOLDS, defaults=DEFAULTS, rule="inner target s predicted from training rows with month <= s-h-3; mean absolute error; ties -> stronger regularisation"),
           xgb_params=XGB, feature_sets={str(h): fsets(h) for h in HOR}, models={str(h): configs(h, HOR[h]) for h in HOR}, test_summary={str(k): v for k, v in summary.items()},
           software=dict(python=platform.python_version(), sklearn=sklearn.__version__, pandas=pd.__version__, numpy=np.__version__, scipy=scipy.__version__), input_hashes={p.name: sha(p) for p in [PRIMARY, CAND, PROV, BIDX]}, seed=20261227)
(FD/"metrics.json").write_text(json.dumps(dict(config=cfg, metrics=M, paired_inference=INF, reproduction_max_abs_diff=chk), indent=1, default=float))
for h in sorted(set(P.horizon)):
    print("== horizon", h, summary[h]); 
    for m, v in sorted(M[str(h)].items(), key=lambda kv: kv[1]["MAE"]): print(f"{m:32s} n_train {v['n_train_min']}-{v['n_train_max']}  MAE {v['MAE']:.3f} RMSE {v['RMSE']:.3f} MAPE {v['MAPE_pct']:.2f} sMAPE {v['sMAPE_pct']:.2f} bias {v['bias']:+.2f}")
print(chk)
for r in INF:
    if r["horizon"] == 12: print(f"{r['comparison'][:62]:62s} {r['MAE_a']:.2f}->{r['MAE_b']:.2f} ({r['MAE_change_pct_b_vs_a']:+.1f}%) b-better {r['abs']['months_b_better']}/{r['n']} n_eff {r['abs']['n_eff']:.1f} DM2/5 {r['abs']['DM_HAC_L2_p']:.3f}/{r['abs']['DM_HAC_L5_p']:.3f} CI3 {np.round(r['abs']['block3_CI'],2).tolist()}")
