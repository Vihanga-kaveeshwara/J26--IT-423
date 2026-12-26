"""Long-history vs restricted-history comparison. Chronological expanding-window refit at every test month; preprocessing fitted on training rows only.
Primary models: A NAIVE_SEASONAL, B LONG_BASE, C LONG_F4, D RESTR_F4, E RESTR_F5 (+ RESTR_BASE reference). Everything else is exploratory."""
from lh_common import *
from scipy import stats
import platform, sklearn, scipy
rng = np.random.default_rng(20261227)
L = load(FOUR); R = load(FIVE_COMMON); L6 = load(FOUR_L6)
Li = L.set_index("month", drop=False); Ri = R.set_index("month", drop=False); L6i = L6.set_index("month", drop=False)
F4_groups = {"FX": FX, "ONI": ONI, "RAIN": RAIN, "PRICE": PRICE}
BASE_FEATS = BASE
# model spec: name -> dict(tier, kind(naive|ridge|resid), feats, data(long|restr|lag6), window(None|int|'matched'), alpha, lag)
S = {}
def add(name, tier, kind, feats, data="long", window=None, alpha=ALPHA, lag=Y_LAG): S[name] = dict(tier=tier, kind=kind, feats=feats, data=data, window=window, alpha=alpha, lag=lag)
add("A_NAIVE_SEASONAL", "primary", "naive", ["y_seas_mean"])
add("B_LONG_BASE", "primary", "ridge", BASE); add("C_LONG_F4", "primary", "ridge", F4)
add("D_RESTR_F4", "primary", "ridge", F4, "restr"); add("E_RESTR_F5", "primary", "ridge", F5_DIRECT, "restr"); add("RESTR_BASE", "reference", "ridge", BASE, "restr")
add("NAIVE_PERSIST", "exploratory", "naive", ["y_m15"])
add("RESTR_BASE+BUY", "exploratory_ablation", "ridge", BASE+BUY_DIR, "restr")   # does Buyer Demand add value on top of the target-history model?
for N in (24, 36, 60):                                   # pre-specified recent-history windows (last N admissible rows)
    add(f"LONG_BASE_w{N}", "exploratory_window", "ridge", BASE, window=N); add(f"LONG_F4_w{N}", "exploratory_window", "ridge", F4, window=N)
add("LONG_BASE_matchedN", "exploratory_window", "ridge", BASE, window="matched"); add("LONG_F4_matchedN", "exploratory_window", "ridge", F4, window="matched")   # most recent n rows, n = restricted count at that origin
for g, f in F4_groups.items():
    add(f"LONG_BASE+{g}", "exploratory_ablation", "ridge", BASE+f); add(f"LONG_F4-{g}", "exploratory_ablation", "ridge", [x for x in F4 if x not in f])
for a in (1.0, 30.0):
    add(f"LONG_BASE_a{int(a)}", "exploratory_alpha", "ridge", BASE, alpha=a); add(f"LONG_F4_a{int(a)}", "exploratory_alpha", "ridge", F4, alpha=a)
add("RESID_BASE_long", "exploratory_residual", "resid", BASE); add("RESID_F4_long", "exploratory_residual", "resid", F4)
add("RESID_BASE_restr", "exploratory_residual", "resid", BASE, "restr"); add("RESID_F4_restr", "exploratory_residual", "resid", F4, "restr"); add("RESID_F5_restr", "exploratory_residual", "resid", F5_DIRECT, "restr")
add("RESID_F4_long_w60", "exploratory_residual", "resid", F4, window=60)
add("LAG6_LONG_BASE", "sensitivity_assumed_lag6", "ridge", [c.replace("y_m15", "y_m18").replace("y_m16", "y_m19").replace("y_m17", "y_m20") for c in BASE], "lag6", lag=6)
add("LAG6_LONG_F4", "sensitivity_assumed_lag6", "ridge", [c.replace("y_m15", "y_m18").replace("y_m16", "y_m19").replace("y_m17", "y_m20") for c in F4], "lag6", lag=6)
DATA = {"long": (L, Li), "restr": (R, Ri), "lag6": (L6, L6i)}
def run_one(name, t, corrupt=False):
    sp = S[name]; df, di = DATA[sp["data"]]; row = di.loc[t]
    if sp["kind"] == "naive": return float(row[sp["feats"][0]]), None, None
    tr = complete(admissible(df, t, sp["lag"]), sp["feats"]); tr = tr.sort_values("month")
    assert (tr.month.map(mi) <= mi(t)-H-sp["lag"]).all()
    w = sp["window"]
    if w == "matched": w = len(admissible(R, t))
    if w: tr = tr.tail(int(w))
    if sp["kind"] == "ridge": p = ridge_fit_predict(tr, row, sp["feats"], sp["alpha"])
    else: p = resid_fit_predict(tr, row, sp["feats"], sp["alpha"])
    return p, len(tr), (tr.month.min(), tr.month.max(), float(tr[TARGET].mean()))
rows = []
for t in TEST_MONTHS:
    act = float(Li.loc[t, TARGET]); assert abs(act-float(Ri.loc[t, TARGET])) < 1e-9
    for name in S:
        p, n, info = run_one(name, t)
        rows.append(dict(model=name, tier=S[name]["tier"], dataset="test22", target_month=t, fold=fold_of(t), n_train=n, train_first=info[0] if info else None, train_last=info[1] if info else None, train_mean=info[2] if info else None, actual=act, predicted=p, error=p-act, abs_error=abs(p-act)))
# extended (exploratory) evaluation: long-history models over earlier origins, to judge whether the 2025-26 window is representative
EXT_MONTHS = [im(i) for i in range(mi("2018-04"), mi("2026-10")+1)]; EXT = ["A_NAIVE_SEASONAL", "B_LONG_BASE", "C_LONG_F4", "LONG_F4_w60", "LONG_BASE_w60", "RESID_F4_long", "RESID_BASE_long"]
for t in EXT_MONTHS:
    if len(complete(admissible(L, t), F4)) < 36 or Li.loc[t, F4].isna().any(): continue   # test row must have complete features (2024-08, 2024-11 masked price are skipped, never imputed)
    act = float(Li.loc[t, TARGET])
    for name in EXT:
        p, n, info = run_one(name, t)
        rows.append(dict(model=name, tier="extended_exploratory", dataset="extended", target_month=t, fold="EXT", n_train=n, train_first=info[0] if info else None, train_last=info[1] if info else None, train_mean=info[2] if info else None, actual=act, predicted=p, error=p-act, abs_error=abs(p-act)))
P = pd.DataFrame(rows); P.to_csv(LH/"predictions.csv", index=False)
# --- reproduce previous experiment's D/E/RESTR_BASE/NAIVE exactly
prev = pd.read_csv(EXPDIR/"predictions.csv"); prev = prev[prev.dataset == "primary_B1_asof_common54"].pivot(index="target_month", columns="model", values="predicted")
T = P[P.dataset == "test22"].pivot(index="target_month", columns="model", values="predicted")
repro = {a: float((T[a]-prev[b]).abs().max()) for a, b in [("D_RESTR_F4", "RIDGE_F4"), ("E_RESTR_F5", "RIDGE_F5"), ("RESTR_BASE", "RIDGE_BASE"), ("A_NAIVE_SEASONAL", "NAIVE_SEASONAL")]}
# --- metrics overall and by fold
t22 = P[P.dataset == "test22"]; M = {m: metrics(g.actual, g.predicted) for m, g in t22.groupby("model")}
FR = []
for (m, f), g in t22.groupby(["model", "fold"]): FR.append(dict(model=m, tier=g.tier.iloc[0], fold=f, n_test=len(g), n_train_min=g.n_train.min() if g.n_train.notna().any() else None, n_train_max=g.n_train.max() if g.n_train.notna().any() else None, **metrics(g.actual, g.predicted)))
pd.DataFrame(FR).to_csv(LH/"fold_results.csv", index=False)
ME = {m: metrics(g.actual, g.predicted) for m, g in P[P.dataset == "extended"].groupby("model")}
EY = {}
for (m, y), g in P[P.dataset == "extended"].assign(year=lambda d: d.target_month.str[:4]).groupby(["model", "year"]): EY.setdefault(m, {})[y] = dict(MAE=float(g.abs_error.mean()), bias=float(g.error.mean()), n=len(g))
# --- paired inference
def dm_p(d, L_):
    d = np.asarray(d, float); n = len(d); m = d.mean(); g = [((d-m)[k:]*(d-m)[:n-k]).sum()/n for k in range(L_+1)]; var = max((g[0]+2*sum((1-k/(L_+1))*g[k] for k in range(1, L_+1)))/n, 1e-12)
    s = m/np.sqrt(var)*np.sqrt((n-1)/n); return float(2*stats.t.sf(abs(s), n-1))
def block_ci(d, Lb, B=4000):
    d = np.asarray(d); n = len(d); out = []
    for _ in range(B): i = rng.integers(0, n-Lb+1, int(np.ceil(n/Lb))); out.append(np.concatenate([d[j:j+Lb] for j in i])[:n].mean())
    return [float(v) for v in np.quantile(out, [.025, .975])]
def paired(a, b, df, label):
    x = df[df.model == a].set_index("target_month"); y_ = df[df.model == b].set_index("target_month"); idx = x.index.intersection(y_.index)
    r = dict(comparison=label, a=a, b=b, n=len(idx), MAE_a=float(x.loc[idx, "abs_error"].mean()), MAE_b=float(y_.loc[idx, "abs_error"].mean()), RMSE_a=float(np.sqrt((x.loc[idx, "error"]**2).mean())), RMSE_b=float(np.sqrt((y_.loc[idx, "error"]**2).mean())), bias_a=float(x.loc[idx, "error"].mean()), bias_b=float(y_.loc[idx, "error"].mean()))
    r["MAE_change_pct_b_vs_a"] = 100*(r["MAE_b"]/r["MAE_a"]-1)
    for loss in ("abs", "sq"):
        d = (x.loc[idx, "error"].abs()-y_.loc[idx, "error"].abs()) if loss == "abs" else (x.loc[idx, "error"]**2-y_.loc[idx, "error"]**2); d = d.values   # + => b better
        ac = pd.Series(d).autocorr(1); ne = len(d)*(1-ac)/(1+ac) if ac > 0 else len(d)
        r[loss] = dict(mean_diff_a_minus_b=float(d.mean()), months_b_better=int((d > 0).sum()), months_a_better=int((d < 0).sum()), acf1=float(ac), n_eff=float(ne), DM_HAC_L2_p=dm_p(d, 2), DM_HAC_L5_p=dm_p(d, 5), block3_CI=block_ci(d, 3), block6_CI=block_ci(d, 6), wilcoxon_p=float(stats.wilcoxon(d).pvalue) if np.any(d != 0) else None)
    return r
PAIRS = [("C_LONG_F4", "D_RESTR_F4", "1 long-history F4 vs restricted F4 (sample-size effect, four-driver)"), ("D_RESTR_F4", "E_RESTR_F5", "2 [KEY] restricted F4 vs restricted F5 (Buyer Demand effect, identical rows)"),
         ("B_LONG_BASE", "C_LONG_F4", "3 long-history target-history vs long-history F4 (drivers with sufficient history)"), ("RESTR_BASE", "B_LONG_BASE", "3b restricted target-history vs long target-history (sample-size effect, baseline)"),
         ("A_NAIVE_SEASONAL", "B_LONG_BASE", "4a seasonal naive vs long target-history"), ("A_NAIVE_SEASONAL", "C_LONG_F4", "4b seasonal naive vs long F4"), ("A_NAIVE_SEASONAL", "D_RESTR_F4", "4c seasonal naive vs restricted F4"),
         ("A_NAIVE_SEASONAL", "E_RESTR_F5", "4d seasonal naive vs restricted F5"), ("RESTR_BASE", "D_RESTR_F4", "5 restricted target-history vs restricted F4"), ("C_LONG_F4", "E_RESTR_F5", "6 long F4 vs restricted F5"),
         ("C_LONG_F4", "RESID_F4_long", "7 [exploratory] long F4 vs baseline-plus-residual F4"), ("B_LONG_BASE", "RESID_BASE_long", "7b [exploratory] long target-history vs residual"), ("C_LONG_F4", "LONG_F4_w60", "8 [exploratory] long F4 vs last-60-row window"),
         ("D_RESTR_F4", "RESID_F4_restr", "9 [exploratory] restricted F4 vs residual F4"), ("RESID_F4_restr", "RESID_F5_restr", "9b [exploratory] residual restricted F4 vs F5"), ("RESTR_BASE", "RESTR_BASE+BUY", "10 [exploratory] restricted target-history vs target-history + Buyer Demand"), ("RESTR_BASE+BUY", "E_RESTR_F5", "10b [exploratory] target-history+Buyer vs full five-driver (restricted)")]
INF = [paired(a, b, t22, l) for a, b, l in PAIRS]
INF_EXT = [paired(a, b, P[P.dataset == "extended"], "EXT "+l) for a, b, l in [("B_LONG_BASE", "C_LONG_F4", "long target-history vs long F4"), ("A_NAIVE_SEASONAL", "B_LONG_BASE", "naive vs long target-history"), ("A_NAIVE_SEASONAL", "C_LONG_F4", "naive vs long F4")]]
# level-offset decomposition (Ridge intercept == training mean): bias = (train_mean - actual) + (pred - train_mean)
dec = {}
for m in ["B_LONG_BASE", "C_LONG_F4", "D_RESTR_F4", "E_RESTR_F5", "RESTR_BASE", "LONG_F4_w60", "RESID_F4_long"]:
    g = t22[t22.model == m]
    if S[m]["kind"] == "ridge": dec[m] = dict(level_offset=float((g.train_mean-g.actual).mean()), feature_contribution=float((g.predicted-g.train_mean).mean()), bias=float(g.error.mean()))
cfg = dict(alpha=ALPHA, horizon=H, target_publication_lag=Y_LAG, training_rule="month <= target-15 (assumed Tea Board lag 3)", test_months=[TEST_MONTHS[0], TEST_MONTHS[-1]], n_test=len(TEST_MONTHS), folds=FOLDS, models={k: dict(tier=v["tier"], kind=v["kind"], data=v["data"], window=v["window"], alpha=v["alpha"], lag=v["lag"], n_features=len(v["feats"]), features=v["feats"]) for k, v in S.items()},
           extended_eval="origins with target 2018-04..2026-10 and >=36 admissible F4-complete rows; exploratory", software=dict(python=platform.python_version(), sklearn=sklearn.__version__, pandas=pd.__version__, numpy=np.__version__, scipy=scipy.__version__),
           input_hashes={str(p.name): sha(p) for p in [FOUR, FIVE_COMMON, FOUR_L6, EXPDIR/"predictions.csv"]}, seed=20261227)
out = dict(config=cfg, reproduction_max_abs_diff_vs_previous_experiment=repro, metrics_test22=M, metrics_extended=ME, extended_by_year=EY, paired_inference_test22=INF, paired_inference_extended=INF_EXT, level_offset_decomposition=dec,
           n_train_by_model=t22.groupby("model").n_train.agg(["min", "max", "mean"]).dropna().round(1).to_dict("index"))
(LH/"metrics.json").write_text(json.dumps(out, indent=1, default=float))
print("repro", repro)
for m, v in sorted(M.items(), key=lambda kv: kv[1]["MAE"]): print(f"{m:24s} {S[m]['tier'][:14]:14s} n_train {t22[t22.model==m].n_train.min()}-{t22[t22.model==m].n_train.max()} MAE {v['MAE']:.3f} RMSE {v['RMSE']:.3f} MAPE {v['MAPE_pct']:.2f} bias {v['bias']:+.2f}")
print("EXT", {m: (round(v["MAE"], 3), round(v["bias"], 2)) for m, v in ME.items()}); print(json.dumps(dec, indent=0))
for r in INF: print(f"{r['comparison'][:75]:75s} MAE {r['MAE_a']:.2f}->{r['MAE_b']:.2f} ({r['MAE_change_pct_b_vs_a']:+.1f}%) b-better {r['abs']['months_b_better']}/{r['n']} n_eff {r['abs']['n_eff']:.1f} DM2 {r['abs']['DM_HAC_L2_p']:.3f} DM5 {r['abs']['DM_HAC_L5_p']:.3f} CI3 {np.round(r['abs']['block3_CI'],2).tolist()} | sq DM5 {r['sq']['DM_HAC_L5_p']:.3f}")
for r in INF_EXT: print(r["comparison"], r["n"], round(r["MAE_a"], 3), round(r["MAE_b"], 3), round(r["MAE_change_pct_b_vs_a"], 1), r["abs"]["DM_HAC_L5_p"])
