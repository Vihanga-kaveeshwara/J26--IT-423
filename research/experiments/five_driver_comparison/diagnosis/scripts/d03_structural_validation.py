"""Structural-break evidence and validation-methodology review. Descriptive/statistical tests only; no forecasting model is trained."""
from dcommon import *
from scipy import stats
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
rng = np.random.default_rng(20261226); res = {}
c = cand154().set_index("month"); y = c[TARGET]; NZ = lambda fs: [f for f in fs if f != "y_seas_n_terms"]
PER = {"2014-2019": ("2014-01", "2019-12"), "2020-2021": ("2020-01", "2021-12"), "2022": ("2022-01", "2022-12"), "2023-2026": ("2023-01", "2026-10")}
anom = y-c.y_seas_mean; naive_p = y-c.y_m15
# ---- 1. period descriptives
rows = []
for p, (a, b) in PER.items():
    s = y[a:b]; an = anom[a:b]; t = np.arange(len(s)); sl = stats.linregress(t, s.values).slope*12
    prof = s.groupby(s.index.str[-2:]).mean()
    rows.append(dict(period=p, n=len(s), mean=s.mean(), median=s.median(), sd=s.std(), cv_pct=100*s.std()/s.mean(), min=s.min(), max=s.max(), trend_mnkg_per_year=sl,
                     seasonal_profile_sd=prof.std(), naive_seasonal_bias=an.mean(), naive_seasonal_MAE=an.abs().mean(), persistence_MAE=naive_p[a:b].abs().mean(), anomaly_acf1=an.autocorr(1)))
P = pd.DataFrame(rows); P.to_csv(DIAG/"csv/period_descriptives.csv", index=False); res["period_descriptives"] = P.round(2).set_index("period").to_dict("index")
res["mean_diff_2023_26_vs_2014_19"] = float(y["2023-01":"2026-10"].mean()-y["2014-01":"2019-12"].mean()); 
tt = stats.ttest_ind(y["2023-01":"2026-10"], y["2014-01":"2019-12"], equal_var=False); res["welch_2023_26_vs_2014_19"] = dict(t=float(tt.statistic), p_unadjusted=float(tt.pvalue))
ex = y.drop(["2020-03", "2020-04", "2020-05", "2021-04"]); res["mean_excluding_covid_dips_by_period"] = {p: float(ex[a:b].mean()) for p, (a, b) in PER.items()}
# ---- 2. mean-shift scans on the month-of-year-demeaned series (in-sample descriptive diagnostic)
z = y-y.groupby(y.index.str[-2:]).transform("mean"); zz = z.values; n = len(zz)
def supF(v, trim=.15):
    n = len(v); k0 = int(n*trim); best = (-1, None); s0 = ((v-v.mean())**2).sum()
    for k in range(k0, n-k0):
        s1 = ((v[:k]-v[:k].mean())**2).sum()+((v[k:]-v[k:].mean())**2).sum(); F = (s0-s1)/(s1/(n-2))
        if F > best[0]: best = (F, k)
    return best
F0, k0 = supF(zz); res["supF_mean_shift"] = dict(F=float(F0), break_after=z.index[k0-1], mean_before=float(zz[:k0].mean()), mean_after=float(zz[k0:].mean()))
def mbb(v, L=12):   # moving-block bootstrap of the DEMEANED series under the no-break null
    v = v-v.mean(); nb = int(np.ceil(len(v)/L)); idx = rng.integers(0, len(v)-L+1, nb); return np.concatenate([v[i:i+L] for i in idx])[:len(v)]
for L in (6, 12):
    null = np.array([supF(mbb(zz, L))[0] for _ in range(400)]); res[f"supF_block_bootstrap_p_L{L}"] = float((null >= F0).mean()); res[f"supF_null_95pct_L{L}"] = float(np.quantile(null, .95))
res["supF_iid_asymptotic_5pct_critical_(Andrews, trim .15)"] = 8.85
def pettitt(v):
    n = len(v); r = stats.rankdata(v); U = np.array([2*r[:k].sum()-k*(n+1) for k in range(1, n)]); K = np.abs(U).max(); k = int(np.abs(U).argmax())+1
    return K, k, 2*np.exp(-6*K**2/(n**3+n**2))
K, kp, pp = pettitt(zz); res["pettitt"] = dict(break_after=z.index[kp-1], K=float(K), p_approx_iid=float(min(1, pp)))
# robust variant: drop the 4 pandemic-era dips
z2 = z.drop(["2020-03", "2020-04", "2020-05", "2021-04"]); F2, k2 = supF(z2.values); res["supF_excluding_covid_dips"] = dict(F=float(F2), break_after=z2.index[k2-1])
# two breaks (min segment 18 months) global SSE
def two_breaks(v, m=18):
    n = len(v); best = (np.inf, None)
    cs = np.r_[0, np.cumsum(v)]; cs2 = np.r_[0, np.cumsum(v**2)]; sse = lambda i, j: (cs2[j]-cs2[i])-(cs[j]-cs[i])**2/(j-i)
    for i in range(m, n-2*m+1):
        for j in range(i+m, n-m+1):
            t = sse(0, i)+sse(i, j)+sse(j, n)
            if t < best[0]: best = (t, (i, j))
    return best
b2 = two_breaks(zz); i, j = b2[1]; res["two_break_mean_scan"] = dict(break1_after=z.index[i-1], break2_after=z.index[j-1], segment_means=[float(zz[:i].mean()), float(zz[i:j].mean()), float(zz[j:].mean())], sse_reduction_vs_one_break_pct=float(100*(1-b2[0]/(((zz[:k0]-zz[:k0].mean())**2).sum()+((zz[k0:]-zz[k0:].mean())**2).sum()))))
# variance: Levene across periods
grp = [y[a:b].values-y[a:b].mean() for a, b in PER.values()]; res["levene_variance_equality_across_periods"] = dict(stat=float(stats.levene(*grp).statistic), p=float(stats.levene(*grp).pvalue))
res["segments_by_annual_means"] = y.groupby(y.index.str[:4]).mean().round(2).to_dict()
# seasonal profile stability
prof = {p: y[a:b].groupby(y[a:b].index.str[-2:]).mean() for p, (a, b) in PER.items()}
dem = lambda s: s-s.mean(); res["seasonal_profile_corr_2014_19_vs_2023_26"] = float(np.corrcoef(dem(prof["2014-2019"]), dem(prof["2023-2026"]))[0, 1])
res["seasonal_profile_corr_2014_19_vs_2020_21"] = float(np.corrcoef(dem(prof["2014-2019"]), dem(prof["2020-2021"]))[0, 1])
# ---- 3. driver distribution shift and relationship stability by period
feat = [f for f in NZ(F4) if f not in BASE]; drows = []
for f in feat:
    for p, (a, b) in PER.items():
        s = c[f][a:b].dropna(); drows.append(dict(feature=f, period=p, mean=s.mean(), sd=s.std(), min=s.min(), max=s.max(), n=len(s)))
Dp = pd.DataFrame(drows); Dp.to_csv(DIAG/"csv/driver_feature_distribution_by_period.csv", index=False)
res["driver_feature_mean_sd_by_period"] = {f: {r.period: [round(r["mean"], 3), round(r["sd"], 3)] for _, r in Dp[Dp.feature == f].iterrows()} for f in feat}
rr = []
for f in feat:
    for p, (a, b) in PER.items():
        e = corr_row(c[f][a:b], anom[a:b]); rr.append(dict(feature=f, period=p, **e))
RR = pd.DataFrame(rr); RR.to_csv(DIAG/"csv/driver_anomaly_correlation_by_period.csv", index=False)
def fz(r1, n1, r2, n2): return (np.arctanh(r1)-np.arctanh(r2))/np.sqrt(1/max(n1-3, 1)+1/max(n2-3, 1))
st = []
for f in feat:
    a = RR[(RR.feature == f)&(RR.period == "2014-2019")].iloc[0]; b = RR[(RR.feature == f)&(RR.period == "2023-2026")].iloc[0]; zv = fz(a.pearson, a.n_eff, b.pearson, b.n_eff); st.append(dict(feature=f, r_2014_19=a.pearson, r_2023_26=b.pearson, z_diff=zv, p_diff_neff=2*stats.norm.sf(abs(zv))))
St = pd.DataFrame(st); St.to_csv(DIAG/"csv/driver_relationship_stability_test.csv", index=False); res["relationship_stability_2014_19_vs_2023_26"] = St.round(3).to_dict("records")
res["corr_by_period"] = {f: {r.period: [round(r.pearson, 3), round(r.p_neff, 3)] for _, r in RR[RR.feature == f].iterrows()} for f in feat}
res["n_features_p_lt_0.05_in_any_period"] = int((RR.p_neff < .05).sum()); res["n_feature_period_cells"] = int(len(RR))
# fraction of 2025-26 feature values outside the 2014-2019 range and the 2021-05..2023-10 range
t = c.loc["2025-01":"2026-10", feat]; res["frac_2025_26_values_outside_2014_19_range"] = {f: float(((t[f] < c[f]["2014-01":"2019-12"].min())|(t[f] > c[f]["2014-01":"2019-12"].max())).mean()) for f in feat}
res["frac_2025_26_values_outside_earliest_training_window_range"] = {f: float(((t[f] < c[f]["2021-05":"2023-10"].min())|(t[f] > c[f]["2021-05":"2023-10"].max())).mean()) for f in feat}
# rolling 36m correlations of anomaly with key features
fig, ax = plt.subplots(3, 1, figsize=(12, 10), sharex=True)
ax[0].plot(y.index, y.values, c="k", lw=.8); ax[0].plot(y.index, y.rolling(12).mean().values, c="tab:red", label="12m mean")
for p, (a, b) in PER.items(): ax[0].axvspan(a, b, alpha=.08, color={"2014-2019": "tab:blue", "2020-2021": "tab:orange", "2022": "tab:red", "2023-2026": "tab:green"}[p], label=p)
ax[0].legend(ncol=5, fontsize=8); ax[0].set_ylabel("Mn kg"); ax[0].set_title("Target, 12-month mean and analysis periods")
ax[1].plot(y.index, y.rolling(12).std().values, c="tab:purple"); ax[1].set_ylabel("rolling 12m SD")
for f in ["fx_logchg_12m", "oni_latest", "price_usd_latest", "rain_3m_mean"]: ax[2].plot(y.index, anom.rolling(36).corr(c[f]).values, label=f)
ax[2].axhline(0, c="k", lw=.5); ax[2].legend(fontsize=8, ncol=4); ax[2].set_ylabel("36m rolling r with y - seasonal-naive"); ax[2].set_xticks(y.index[::6]); ax[2].set_xticklabels(y.index[::6], rotation=90, fontsize=7)
plt.tight_layout(); plt.savefig(DIAG/"charts/06_structural_periods_rolling.png", dpi=130); plt.close()
fig, ax = plt.subplots(figsize=(9, 4)); mo = [f"{i:02d}" for i in range(1, 13)]
for p in PER: ax.plot(mo, prof[p].reindex(mo).values, marker="o", label=p)
ax.legend(); ax.set_title("Month-of-year mean exports by period (Mn kg)"); plt.tight_layout(); plt.savefig(DIAG/"charts/07_seasonal_profile_by_period.png", dpi=130); plt.close()
fig, ax = plt.subplots(figsize=(11, 4)); fz_ = z.values; ax.plot(z.index, fz_, c="gray", lw=.8); ax.step(z.index, np.r_[np.full(k0, fz_[:k0].mean()), np.full(n-k0, fz_[k0:].mean())], c="tab:red", where="post", label=f"best single mean shift (after {z.index[k0-1]})"); ax.legend(); ax.set_xticks(z.index[::6]); ax.set_xticklabels(z.index[::6], rotation=90, fontsize=7); ax.set_title("Seasonally demeaned exports and best single mean shift (descriptive)")
plt.tight_layout(); plt.savefig(DIAG/"charts/08_mean_shift_scan.png", dpi=130); plt.close()
# ---- 4. validation review
w = wide(); act = actual(); dm = pd.read_csv(EXPDIR/"fold_results.csv")
by_year = pd.DataFrame({"naive_seasonal_MAE": anom.abs().groupby(anom.index.str[:4]).mean(), "naive_seasonal_bias": anom.groupby(anom.index.str[:4]).mean(), "persistence_MAE": naive_p.abs().groupby(naive_p.index.str[:4]).mean(), "annual_mean": y.groupby(y.index.str[:4]).mean(), "annual_sd": y.groupby(y.index.str[:4]).std()})
by_year.to_csv(DIAG/"csv/naive_baseline_error_by_year.csv"); res["naive_by_year"] = by_year.round(2).to_dict("index")
hist = by_year.loc["2016":"2024", "naive_seasonal_MAE"]; res["naive_MAE_2025_vs_history_2016_2024"] = dict(y2025=float(by_year.loc["2025", "naive_seasonal_MAE"]), y2026_ytd=float(by_year.loc["2026", "naive_seasonal_MAE"]), history_median=float(hist.median()), history_min=float(hist.min()), history_max=float(hist.max()))
M = pd.read_csv(DIAG/"csv/monthly_overforecast_diagnostic.csv"); res["test_calendar_month_counts"] = M.target_month.str[-2:].value_counts().sort_index().to_dict()
# training data that WAS available to the four-driver / target-history features but not used (not a model; counting only)
cnt = {}; 
for t_ in [M.target_month.iloc[0], M.target_month.iloc[-1]]:
    cnt[t_] = dict(used_in_54row_study=int((common54().month.map(mi) <= mi(t_)-15).sum()), available_in_154row_four_driver_candidate=int((c.index.map(mi) <= mi(t_)-15).sum()))
res["training_rows_used_vs_available_four_driver"] = cnt
# loss-differential inference
def dm_stat(d, L):
    d = np.asarray(d, float); n = len(d); m = d.mean(); g = [((d-m)[k:]*(d-m)[:n-k]).sum()/n for k in range(L+1)]; var = (g[0]+2*sum((1-k/(L+1))*g[k] for k in range(1, L+1)))/n
    var = max(var, 1e-12); S = m/np.sqrt(var); hln = np.sqrt((n+1-2*1+ (1*(1-1))/n)/n); S2 = S*hln; return S2, 2*stats.t.sf(abs(S2), n-1)
def block_ci(d, L, B=4000):
    d = np.asarray(d); n = len(d); out = []
    for _ in range(B): nb = int(np.ceil(n/L)); i = rng.integers(0, n-L+1, nb); out.append(np.concatenate([d[j:j+L] for j in i])[:n].mean())
    return np.quantile(out, [.025, .975]).tolist()
pairs = {"F4 - F5 (does buyer demand help; +ve = F5 better)": ("RIDGE_F4", "RIDGE_F5"), "F5 - BASE (+ve = target-history better)": ("RIDGE_F5", "RIDGE_BASE"), "F4 - BASE (+ve = target-history better)": ("RIDGE_F4", "RIDGE_BASE"), "F5 - NAIVE_SEASONAL (+ve = naive better)": ("RIDGE_F5", "NAIVE_SEASONAL"), "XGB_F4 - XGB_F5": ("XGB_F4", "XGB_F5")}
inf = []
for nm, (a, b) in pairs.items():
    for loss in ("abs", "sq"):
        ea = (w[a]-act); eb = (w[b]-act); d_ = (ea.abs()-eb.abs()) if loss == "abs" else (ea**2-eb**2); d_ = d_.values
        r = dict(comparison=nm, loss=loss, n=len(d_), mean_diff=float(d_.mean()), sd=float(d_.std(ddof=1)), acf1=float(pd.Series(d_).autocorr(1)), acf2=float(pd.Series(d_).autocorr(2)), n_eff_bartlett=float(len(d_)*(1-pd.Series(d_).autocorr(1))/(1+pd.Series(d_).autocorr(1))) if pd.Series(d_).autocorr(1) > 0 else float(len(d_)))
        r["naive_t_p"] = float(stats.ttest_1samp(d_, 0).pvalue)
        for L in (0, 2, 5): s_, p_ = dm_stat(d_, L); r[f"DM_HAC_L{L}_p"] = float(p_)
        for L in (3, 6): r[f"block{L}_CI95"] = [round(v, 3) for v in block_ci(d_, L)]
        r["wilcoxon_p"] = float(stats.wilcoxon(d_).pvalue); r["share_months_a_worse"] = float((d_ > 0).mean()); r["MDE_approx_(2.8*sd/sqrt(n_eff))"] = float(2.8*d_.std(ddof=1)/np.sqrt(max(r["n_eff_bartlett"], 3)))
        inf.append(r)
I = pd.DataFrame(inf); I.to_csv(DIAG/"csv/loss_differential_inference.csv", index=False); res["loss_differential_inference"] = I.round(4).to_dict("records")
# residual autocorrelation of forecast errors
res["error_acf"] = {m: {k: round(float((w[m]-act).autocorr(k)), 3) for k in (1, 2, 3, 6, 12)} for m in ["NAIVE_SEASONAL", "RIDGE_BASE", "RIDGE_F4", "RIDGE_F5"]}
# fold-level F4->F5 MAE changes (from saved fold_results)
f_ = dm[(dm.dataset == PRIMARY)&(dm.model.isin(["RIDGE_F4", "RIDGE_F5", "RIDGE_BASE", "NAIVE_SEASONAL"]))].pivot(index="fold", columns="model", values="MAE"); f_["F5_vs_F4_pct"] = 100*(f_.RIDGE_F5/f_.RIDGE_F4-1); res["fold_MAE"] = f_.round(3).to_dict("index")
# publication lag evidence (from FEATURE_AVAILABILITY_REPORT: 26 Tea Board PDFs uploaded 1-6 months after their month: 8x1, 13x2, 2x3, 1x4, 1x5, 1x6)
lagc = {1: 8, 2: 13, 3: 2, 4: 1, 5: 1, 6: 1}; tot = sum(lagc.values()); res["tea_board_lag_evidence"] = dict(n=tot, share_le_2=(8+13)/tot, share_le_3=(8+13+2)/tot, share_le_4=(8+13+2+1)/tot, note="26 PDF upload dates 2021-08..2023-10 (folder dates, not table-publication dates); no information on post-2023 behaviour")
save_json(res, "csv/d03_results.json"); from dcommon import _k
print(json.dumps(_k(res), indent=1, default=float)[:22000])
