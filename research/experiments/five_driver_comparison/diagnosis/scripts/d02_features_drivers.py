"""Target-history vs drivers, collinearity, effective model size, lag structure, driver-level diagnostics.
DESIGN-MATRIX and correlation diagnostics only; no forecasting model is fitted (no y is regressed on X)."""
from dcommon import *
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
res = {}; d = common54().set_index("month"); dfull = d.reset_index(); c = cand154().set_index("month"); w = wide(); act = actual()
test_months = list(act.index); NZ = lambda fs: [f for f in fs if f != "y_seas_n_terms"]
# ---- 1. effective model size per origin (SVD of the standardised training design; independent of y)
rows = []
for t in test_months:
    tr = train_rows_for(dfull, t)
    for nm, fs in [("BASE", BASE), ("F4", F4), ("F5", F5_DIRECT)]:
        X = tr[NZ(fs)].to_numpy(float); Xs = (X-X.mean(0))/X.std(0, ddof=0); s2 = np.linalg.svd(Xs, compute_uv=False)**2
        rank = int((s2 > 1e-9*s2.max()).sum()); r = dict(target_month=t, set=nm, n_train=len(tr), p_nominal=len(fs), p_nonconstant=len(NZ(fs)), rank=rank, n_over_p=len(tr)/len(fs), n_over_rank=len(tr)/rank,
                  cond_nonredundant=float(np.sqrt(s2.max()/s2[s2 > 1e-9*s2.max()].min())), smallest_nonzero_sv2=float(s2[s2 > 1e-9*s2.max()].min()))
        for a in [1, 10, 30, 100]: r[f"df_alpha{a}"] = float((s2/(s2+a)).sum())
        rows.append(r)
E1 = pd.DataFrame(rows); E1.to_csv(DIAG/"csv/effective_model_size_per_origin.csv", index=False)
res["effective_size_summary"] = E1.groupby("set")[["n_train","p_nominal","rank","n_over_p","df_alpha10","df_alpha30","cond_nonredundant"]].agg(["min","median","max"]).round(2).to_dict()
res["effective_size_first_last"] = {s: E1[E1.set==s].iloc[[0,-1]][["target_month","n_train","p_nominal","rank","df_alpha10","cond_nonredundant"]].round(2).to_dict("records") for s in ["BASE","F4","F5"]}
# exact collinearity inside BASE
res["roll3_exact_linear_combination_max_abs_dev"] = float((d.y_roll3_mean-(d.y_m15+d.y_m16+d.y_m17)/3).abs().max())
res["y_seas_n_terms_unique_values_54rows"] = sorted(d.y_seas_n_terms.unique().tolist()); res["y_seas_n_terms_unique_values_154rows"] = sorted(c.y_seas_n_terms.unique().tolist())
# ---- 2. VIF / correlation of features (54 rows; smallest and largest training windows)
def vif(df, fs):
    X = df[fs].to_numpy(float); R = np.corrcoef(X, rowvar=False); 
    try: V = np.diag(np.linalg.inv(R))
    except np.linalg.LinAlgError: V = np.full(len(fs), np.inf)
    return dict(zip(fs, V))
fsv = [f for f in F5_DIRECT if f not in ("y_seas_n_terms", "y_roll3_mean")]     # drop the exactly-redundant / constant columns so VIF is defined
res["VIF_54rows_excluding_roll3_and_constant"] = {k: round(v, 2) for k, v in vif(d, fsv).items()}
trL = train_rows_for(dfull, test_months[-1]); trS = train_rows_for(dfull, test_months[0])
res["VIF_largest_training_window_n%d" % len(trL)] = {k: round(v, 2) for k, v in vif(trL, fsv).items()}; res["VIF_smallest_training_window_n%d" % len(trS)] = {k: round(v, 2) for k, v in vif(trS, fsv).items()}
res["VIF_F4_154rows"] = {k: round(v, 2) for k, v in vif(c.dropna(subset=NZ(F4)), [f for f in NZ(F4) if f != "y_roll3_mean"]).items()}
Cm = d[fsv].corr(); Cm.to_csv(DIAG/"csv/feature_correlation_matrix_54rows.csv")
pairs = [(a, b, Cm.loc[a, b]) for i, a in enumerate(fsv) for b in fsv[i+1:] if abs(Cm.loc[a, b]) > 0.6]; res["feature_pairs_abs_corr_gt_0.6_54rows"] = [(a, b, round(v, 2)) for a, b, v in sorted(pairs, key=lambda x: -abs(x[2]))]
fig, ax = plt.subplots(figsize=(9, 7.5)); imh = ax.imshow(Cm.values, cmap="RdBu_r", vmin=-1, vmax=1); ax.set_xticks(range(len(fsv))); ax.set_xticklabels(fsv, rotation=90, fontsize=7); ax.set_yticks(range(len(fsv))); ax.set_yticklabels(fsv, fontsize=7); plt.colorbar(imh); ax.set_title("Feature correlation, 54 common rows"); plt.tight_layout(); plt.savefig(DIAG/"charts/04_feature_correlation_matrix.png", dpi=130); plt.close()
# ---- 3. univariate association of every feature with target: level / anomaly (y - seasonal-naive) / 12m change, on 54 rows and on the 154-row four-driver history
def assoc(df, label):
    out = []; df = df.copy(); df["anom"] = df[TARGET]-df["y_seas_mean"]
    ser = df[TARGET]; d12 = ser - ser.shift(12) if label == "154rows" else None
    for f in NZ([x for x in F5_DIRECT if x in df.columns]):
        a = corr_row(df[f], df[TARGET]); b = corr_row(df[f], df["anom"]); r = dict(set=label, feature=f, n=a["n"], r_level=a["pearson"], rho_level=a["spearman"], p_level_neff=a["p_neff"], r_anom=b["pearson"], rho_anom=b["spearman"], p_anom_neff=b["p_neff"], n_eff=b["n_eff"])
        if d12 is not None: e = corr_row((df[f]-df[f].shift(12)), d12); r["r_d12"] = e["pearson"]; r["p_d12_neff"] = e["p_neff"]
        out.append(r)
    return out
A = pd.DataFrame(assoc(d, "54rows")+assoc(c, "154rows")); A.to_csv(DIAG/"csv/feature_target_association.csv", index=False)
res["assoc_54rows_anom"] = A[A.set=="54rows"].set_index("feature")[["r_level","r_anom","rho_anom","p_anom_neff"]].round(3).to_dict("index")
res["assoc_154rows_anom"] = A[A.set=="154rows"].set_index("feature")[["r_level","r_anom","rho_anom","p_anom_neff","r_d12","p_d12_neff"]].round(3).to_dict("index")
# ---- 4. do drivers explain what the target-history model missed?  (OOS residual of RIDGE_BASE vs feature at origin, 22 test months; association only)
errB = (w["RIDGE_BASE"]-act); errN = (w["NAIVE_SEASONAL"]-act); rows = []
for f in NZ(F5_DIRECT):
    if f in BASE: continue
    v = d.loc[test_months, f]; a = corr_row(v, errB); b = corr_row(v, errN); rows.append(dict(feature=f, r_with_BASE_error=a["pearson"], p=a["p_neff"], r_with_NAIVE_error=b["pearson"], p_naive=b["p_neff"], n=a["n"], n_eff=a["n_eff"]))
R = pd.DataFrame(rows); R.to_csv(DIAG/"csv/driver_vs_target_history_oos_residual.csv", index=False); res["driver_vs_BASE_oos_error"] = R.set_index("feature").round(3).to_dict("index")
# ---- 5. lag structure: ACF of target; cross-correlation of anomaly with each raw driver at lags 0..24 months
m = merged().set_index("month"); y = (m.TEA_EXPORT_QTY_KG/1e6)
c_anom = (c[TARGET]-c["y_seas_mean"]); res["ACF_target_level"] = {k: round(float(y.autocorr(k)), 3) for k in [1, 2, 3, 6, 12, 15, 24]}
res["ACF_anomaly_vs_seasonal_naive"] = {k: round(float(c_anom.autocorr(k)), 3) for k in [1, 2, 3, 6, 12, 15, 24]}
res["corr_y_with_y_lag15_and_seasMean"] = dict(y_vs_y_m15=float(c[TARGET].corr(c.y_m15)), y_vs_y_seas_mean=float(c[TARGET].corr(c.y_seas_mean)), y_vs_y_roll3=float(c[TARGET].corr(c.y_roll3_mean)))
srs = {"USD_LKR 12m log-change": np.log(m.USD_LKR).diff(12), "USD_LKR 3m log-change": np.log(m.USD_LKR).diff(3), "ONI": m.ONI, "ONI 3m change": m.ONI.diff(3), "Rainfall (monthly)": m.RAINFALL_MM, "Rainfall 3m mean": m.RAINFALL_MM.rolling(3).mean(),
       "Auction price USD (level)": m.TEA_AUCTION_PRICE_USD, "Auction price USD 3m log-change": np.log(m.TEA_AUCTION_PRICE_USD).diff(3)}
Dd = pd.read_csv(BD/"processed/direct_sri_lanka_demand.csv").set_index("month"); bi = pd.read_csv(BD/"processed/buyer_demand_index.csv").set_index("month")
srs["Buyer B1 direct qty (log, 3m mean)"] = np.log(bi.B1_DIRECT_QTY_KG.rolling(3).mean()); srs["Buyer B1 direct qty 3m log-change"] = np.log(bi.B1_DIRECT_QTY_KG.rolling(3).mean()).diff(3)
anom = c_anom.reindex(m.index); lagrows = []
for nm, s in srs.items():
    for k in range(0, 25):
        r = corr_row(s.shift(k).reindex(anom.dropna().index), anom.dropna()); lagrows.append(dict(driver=nm, lag_k=k, **r))
L = pd.DataFrame(lagrows); L.to_csv(DIAG/"csv/cross_correlation_driver_lags.csv", index=False)
best = L.loc[L.groupby("driver").pearson.apply(lambda s: s.abs().idxmax())][["driver","lag_k","pearson","n","n_eff","p_neff"]]; res["best_lag_per_driver"] = best.round(3).to_dict("records")
res["note_assumed_lags"] = "dataset uses source month = target - k with k=13 (FX, rain, price), 14 (ONI), 15 (target) for the latest-value features"
res["corr_at_assumed_lag"] = {r.driver: round(float(L[(L.driver==r.driver)&(L.lag_k==(14 if r.driver.startswith('ONI') else 13))].pearson.iloc[0]), 3) for r in best.itertuples() if not r.driver.startswith("Buyer")}
res["frac_lag_cells_p_lt_0.05_neff"] = float((L.p_neff<0.05).mean()); res["expected_by_chance"] = 0.05
fig, axs = plt.subplots(2, 5, figsize=(18, 6), sharey=True)
for ax, (nm, g) in zip(axs.ravel(), L.groupby("driver", sort=False)):
    ax.bar(g.lag_k, g.pearson, color=np.where(g.p_neff < 0.05, "tab:red", "tab:gray")); ax.axvspan(12.5, 15.5, color="tab:blue", alpha=.12); ax.set_title(nm, fontsize=8); ax.set_ylim(-.6, .6); ax.axhline(0, c="k", lw=.5)
for ax in axs.ravel()[len(L.driver.unique()):]: ax.axis("off")
fig.suptitle("Correlation of target anomaly (y - seasonal-naive) with driver at lag k months (red: p<.05 using effective n; blue band: lags 13-15 used by the h=12 design). Descriptive, in-sample, uncorrected for multiple lags."); plt.tight_layout(); plt.savefig(DIAG/"charts/05_cross_correlation_by_lag.png", dpi=120); plt.close()
# ---- 6. buyer demand vs actual exports (same-month sanity check) and coverage
b = bi.dropna(subset=["B1_DIRECT_QTY_KG"]); yy = y.reindex(b.index); res["buyer_B1_months"] = dict(first=b.index.min(), last=b.index.max(), n=len(b))
res["buyer_B1_direct_over_SL_exports_pct"] = dict(mean=float((b.B1_DIRECT_QTY_KG/1e6/yy).mean()*100), min=float((b.B1_DIRECT_QTY_KG/1e6/yy).min()*100), max=float((b.B1_DIRECT_QTY_KG/1e6/yy).max()*100))
for k in [0, 1, 2]:
    s = b.B1_DIRECT_QTY_KG.shift(k)  # imports k months earlier
    res[f"buyer_corr_importsLag{k}_vs_SLexports_level"] = corr_row(s, yy)
    res[f"buyer_corr_importsLag{k}_vs_SLexports_d12"] = corr_row(np.log(s).diff(12), yy.diff(12))
tk = Dd[["TURKIYE_QTY_KG","AZERBAIJAN_QTY_KG","IRAQ_QTY_KG","IRAN_QTY_KG","RUSSIA_QTY_KG","UAE_QTY_KG","CHINA_QTY_KG"]]; res["direct_import_nonnull_months"] = tk.notna().sum().to_dict()
res["direct_import_mean_share_of_SL_exports_pct_where_available"] = {k: round(float((tk[k]/1e6/y).mean()*100), 2) for k in tk.columns}
res["B1_share_of_total_imports_mean_min_max"] = [round(float(bi.B1_DIRECT_SHARE.mean()), 3), round(float(bi.B1_DIRECT_SHARE.min()), 3), round(float(bi.B1_DIRECT_SHARE.max()), 3)]
res["buyer_features_in_54rows"] = dict(staleness_counts=d.buyer_B1_staleness_months.value_counts().sort_index().to_dict(), any_revised=int((d.buyer_B1_any_revised.astype(str)=="True").sum()))
# ---- 7. driver coverage table (long history)
cov = []
for nm, col, lag in [("USD/LKR", "USD_LKR", 1), ("ONI", "ONI", 2), ("Rainfall", "RAINFALL_MM", 1), ("Auction price (USD)", "TEA_AUCTION_PRICE_USD", 1)]:
    s = m[col]; cov.append(dict(driver=nm, first=s.first_valid_index(), last=s.last_valid_index(), n_months=int(s.notna().sum()), n_missing_in_154=int(s.isna().sum()), assumed_publication_lag_months=lag))
cov.append(dict(driver="Buyer Demand B1 (Türkiye+Azerbaijan)", first=b.index.min(), last=b.index.max(), n_months=len(b), n_missing_in_154=154-len(b), assumed_publication_lag_months="variable 2-9 (as-of rule)"))
cov.append(dict(driver="Target (Tea Board)", first=m.index.min(), last=m.index.max(), n_months=len(m), n_missing_in_154=0, assumed_publication_lag_months=3))
pd.DataFrame(cov).to_csv(DIAG/"csv/driver_coverage.csv", index=False); res["coverage"] = cov
res["rows_with_missing_four_driver_features_in_154"] = {k: int(v) for k, v in c[F4].isna().sum().items() if v > 0}
save_json(res, "csv/d02_results.json")
from dcommon import _k
print(json.dumps(_k(res), indent=1, default=float)[:16000])
