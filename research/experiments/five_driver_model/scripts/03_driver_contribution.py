"""Driver contribution analysis (association / model contribution only, NOT causal). (1) standardised contributions from the per-origin linear models,
(2) leave-one-driver-out (LODO) refits with the identical nested tuning, same origins/rows, (3) regularisation diagnostics."""
from fd_lib import *
from scipy import stats
rng = np.random.default_rng(20261228)
P = pd.read_csv(FD/"predictions.csv"); Cn = pd.read_csv(FD/"contributions_per_origin.csv"); res = {}
grp_of = {}
for h in (12, 6, 3):
    fs = fsets(h)
    for g in DRIVER_GROUPS:
        for f in fs[g]: grp_of[f] = g
    for f in fs["BASE"]: grp_of[f] = "TARGET_HISTORY"
Cn["group"] = Cn.feature.map(grp_of)
S = []; for_models = [("12", "A_F5_DIRECT_RIDGE"), ("12", "A_F5_DIRECT_RIDGE_A10"), ("12", "B_F5_RESID_RIDGE"), ("12", "A_F5_DIRECT_ENET"), ("12", "B_F5_RESID_ENET"), ("6", "A_F5_DIRECT_RIDGE_A10"), ("6", "A_F5_DIRECT_RIDGE"), ("6", "B_F5_RESID_RIDGE"), ("3", "A_F5_DIRECT_RIDGE")]
for h, m in for_models:
    c = Cn[(Cn.horizon == int(h)) & (Cn.model == m)]
    gsum = c.groupby(["target_month", "group"]).contribution.sum().unstack(); assert not gsum.isna().any().any()           # signed contribution per origin and group (every group present at every origin; nothing filled)
    tot_abs = gsum.abs().sum(axis=1)
    for g in gsum.columns:
        S.append(dict(horizon=int(h), model=m, group=g, label=DRIVER_LABEL.get(g, "Target history"), mean_signed_contribution=float(gsum[g].mean()), mean_abs_contribution=float(gsum[g].abs().mean()),
                      share_of_total_abs_contribution_pct=float(100*(gsum[g].abs()/tot_abs).mean()), sd_contribution=float(gsum[g].std())))
Sd = pd.DataFrame(S); Sd.to_csv(FD/"driver_contribution_summary.csv", index=False)
# per-feature coefficient stability
rows = []
for h, m in for_models:
    c = Cn[(Cn.horizon == int(h)) & (Cn.model == m)]
    for f, g in c.groupby("feature"):
        sg = np.sign(g.coef_std); maj = np.sign(sg.sum()) if sg.sum() != 0 else 1
        rows.append(dict(horizon=int(h), model=m, feature=f, group=grp_of[f], mean_std_coef=float(g.coef_std.mean()), sd_std_coef=float(g.coef_std.std()), sign_agreement_pct=float(100*(sg == maj).mean()), pct_origins_coef_exactly_zero=float(100*(g.coef_std == 0).mean()), mean_abs_contribution=float(g.contribution.abs().mean())))
pd.DataFrame(rows).to_csv(FD/"coefficient_stability.csv", index=False)
# tuned hyper-parameters
tp = P[(P.tuned_default.notna()) & (P.algo.isin(["ridge", "enet"]))].copy(); tp["alpha"] = tp.params.map(lambda s: json.loads(s).get("alpha") if s else None)
res["tuned_alpha_distribution"] = {f"h{h}|{m}": tp[(tp.horizon == h) & (tp.model == m)].alpha.value_counts().sort_index().to_dict() for h, m in [(12, "A_F5_DIRECT_RIDGE"), (12, "B_F5_RESID_RIDGE"), (6, "A_F5_DIRECT_RIDGE"), (3, "A_F5_DIRECT_RIDGE"), (12, "B_F5_RESID_ENET")]}
res["origins_falling_back_to_default_params"] = {f"h{h}|{m}": int(g.tuned_default.sum()) for (h, m), g in tp.groupby(["horizon", "model"]) if g.tuned_default.sum() > 0}
res["mean_inner_folds"] = {f"h{h}|{m}": float(g.n_inner_folds.mean()) for (h, m), g in tp.groupby(["horizon", "model"]) if m in ("A_F5_DIRECT_RIDGE", "B_F5_RESID_RIDGE")}
# ---- LODO
def dm_p(d, L_):
    d = np.asarray(d, float); n = len(d); m = d.mean(); g = [((d-m)[k:]*(d-m)[:n-k]).sum()/n for k in range(L_+1)]; var = max((g[0]+2*sum((1-k/(L_+1))*g[k] for k in range(1, L_+1)))/n, 1e-12)
    return float(2*stats.t.sf(abs(m/np.sqrt(var)*np.sqrt((n-1)/n)), n-1))
def block_ci(d, Lb, B=3000):
    d = np.asarray(d); n = len(d); out = []
    for _ in range(B): i = rng.integers(0, n-Lb+1, int(np.ceil(n/Lb))); out.append(np.concatenate([d[j:j+Lb] for j in i])[:n].mean())
    return [float(v) for v in np.quantile(out, [.025, .975])]
LODO = []; data = {h: load_horizon(h) for h in (12, 6)}
for h, m in [(12, "A_F5_DIRECT_RIDGE"), (12, "B_F5_RESID_RIDGE"), (12, "A_F5_DIRECT_RIDGE_A10"), (6, "A_F5_DIRECT_RIDGE_A10"), (6, "A_F5_DIRECT_RIDGE")]:
    D = data[h]; cfg = configs(h, True if h == 12 else False)[m]; fs = fsets(h); full = P[(P.horizon == h) & (P.model == m)].set_index("target_month"); TM = list(full.index)
    for g in DRIVER_GROUPS:
        cfg2 = dict(cfg); cfg2["feats"] = [f for f in cfg["feats"] if f not in fs[g]]; pr = []
        for t in TM: pr.append(run_config(D, t, cfg2, h)["pred"])
        act = full.actual.values; e_wo = np.abs(np.array(pr)-act); e_full = full.abs_error.values; d = e_wo-e_full          # + => driver helps (error without it is larger)
        ac = pd.Series(d).autocorr(1); ne = len(d)*(1-ac)/(1+ac) if ac > 0 else len(d)
        LODO.append(dict(horizon=h, model=m, dropped=g, label=DRIVER_LABEL[g], n_features_dropped=len(fs[g]), MAE_full=float(e_full.mean()), MAE_without=float(e_wo.mean()), delta_MAE_without_minus_full=float(d.mean()), pct=float(100*d.mean()/e_full.mean()),
                         months_driver_helps=int((d > 0).sum()), months_driver_hurts=int((d < 0).sum()), n_eff=float(ne), HAC_L2_p=dm_p(d, 2), HAC_L5_p=dm_p(d, 5), block3_CI=block_ci(d, 3), RMSE_full=float(np.sqrt(((np.array(full.predicted)-act)**2).mean())), RMSE_without=float(np.sqrt(((np.array(pr)-act)**2).mean()))))
    print(h, m, "done", flush=True)
L = pd.DataFrame(LODO); L.to_csv(FD/"lodo_results.csv", index=False)
res["lodo"] = LODO; (FD/"driver_contribution_results.json").write_text(json.dumps(res, indent=1, default=float))
pd.set_option("display.width", 250); print(Sd[Sd.model.isin(["A_F5_DIRECT_RIDGE", "B_F5_RESID_RIDGE"]) & (Sd.horizon == 12)].round(3).to_string()); print(L[["horizon", "model", "label", "MAE_full", "MAE_without", "delta_MAE_without_minus_full", "pct", "months_driver_helps", "HAC_L2_p", "HAC_L5_p"]].round(3).to_string())
print(json.dumps({k: res[k] for k in ["tuned_alpha_distribution", "origins_falling_back_to_default_params", "mean_inner_folds"]}, indent=0, default=float))
print(pd.DataFrame(rows).query("horizon==12 and model in ['B_F5_RESID_RIDGE','A_F5_DIRECT_RIDGE'] and group!='TARGET_HISTORY'").round(3).to_string())
