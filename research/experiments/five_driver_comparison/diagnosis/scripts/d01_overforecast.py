"""Month-by-month over-forecasting diagnosis. Uses SAVED predictions only; no model is fitted.
Exact identity (StandardScaler+Ridge, fit_intercept): intercept == mean(training y), so
   error = pred - actual = (train_mean - actual) [level offset] + (pred - train_mean) [model/feature contribution]."""
from dcommon import *
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
d = common54().set_index("month"); w = wide(); act = actual(); res = {}
rows = []
for t in act.index:
    tr = train_rows_for(d.reset_index(), t); ym = tr[TARGET].mean()
    r = dict(target_month=t, season=season(t), actual=act[t], n_train=len(tr), train_mean=ym, train_last6_mean=tr.sort_values("month")[TARGET].tail(6).mean(),
             train_first_month=tr.month.min(), train_last_month=tr.month.max(), share_train_in_2021=(tr.month.str[:4]=="2021").mean())
    for m in ["NAIVE_SEASONAL","RIDGE_BASE","RIDGE_F4","RIDGE_F5","XGB_F4","XGB_F5"]:
        r["pred_"+m] = w.loc[t, m]; r["err_"+m] = w.loc[t, m]-act[t]
    for m in ["RIDGE_BASE","RIDGE_F4","RIDGE_F5"]:       # exact decomposition
        r["levelOffset_"+m] = ym-act[t]; r["modelContrib_"+m] = w.loc[t, m]-ym
    r["driverIncrement_F4_minus_BASE"] = w.loc[t,"RIDGE_F4"]-w.loc[t,"RIDGE_BASE"]
    r["buyerIncrement_F5_minus_F4"] = w.loc[t,"RIDGE_F5"]-w.loc[t,"RIDGE_F4"]
    rows.append(r)
M = pd.DataFrame(rows); M.to_csv(DIAG/"csv/monthly_overforecast_diagnostic.csv", index=False)
# --- feature z-scores of each test row relative to ITS training window (what the scaler sees)
zrows = []
for t in act.index:
    tr = train_rows_for(d.reset_index(), t); mu, sd = tr[F5_DIRECT].mean(), tr[F5_DIRECT].std(ddof=0).replace(0, np.nan)
    z = (d.loc[t, F5_DIRECT].astype(float)-mu)/sd
    zz = z.to_dict(); zz["target_month"] = t
    zz["n_outside_train_range"] = int(((d.loc[t, F5_DIRECT].astype(float) < tr[F5_DIRECT].min())|(d.loc[t, F5_DIRECT].astype(float) > tr[F5_DIRECT].max())).sum())
    zrows.append(zz)
Z = pd.DataFrame(zrows).set_index("target_month"); Z.to_csv(DIAG/"csv/test_feature_zscores_vs_training_window.csv")
groups = {"target_history(BASE)": [f for f in BASE if f!="y_seas_n_terms"], "FX": FX, "ONI": ONI, "rain": RAIN, "price": PRICE, "buyer": BUY_DIR}
G = pd.DataFrame({g: Z[f].abs().mean(axis=1) for g, f in groups.items()}); G.to_csv(DIAG/"csv/mean_abs_z_by_driver_group.csv")
# --- summaries
def s(col): return float(M[col].mean())
res["mean_error"] = {m: s("err_"+m) for m in ["NAIVE_SEASONAL","RIDGE_BASE","RIDGE_F4","RIDGE_F5","XGB_F4","XGB_F5"]}
res["decomposition_mean"] = {m: dict(levelOffset=s("levelOffset_"+m), modelContrib=s("modelContrib_"+m), total=s("err_"+m)) for m in ["RIDGE_BASE","RIDGE_F4","RIDGE_F5"]}
res["train_mean_minus_actual_mean"] = s("levelOffset_RIDGE_F4")
res["driver_increment_mean_F4_minus_BASE"] = s("driverIncrement_F4_minus_BASE"); res["buyer_increment_mean"] = s("buyerIncrement_F5_minus_F4")
# by fold/year/season
M["year"] = M.target_month.str[:4]
res["by_year"] = M.groupby("year")[["actual","train_mean","err_NAIVE_SEASONAL","err_RIDGE_BASE","err_RIDGE_F4","err_RIDGE_F5","err_XGB_F4","err_XGB_F5","levelOffset_RIDGE_F4","modelContrib_RIDGE_F4","driverIncrement_F4_minus_BASE"]].mean().round(3).to_dict("index")
sea = M.groupby("season")[["err_NAIVE_SEASONAL","err_RIDGE_BASE","err_RIDGE_F4","err_RIDGE_F5","err_XGB_F4"]].agg(["mean", lambda x: x.abs().mean()]); sea.columns = [f"{a}_{'bias' if b=='mean' else 'MAE'}" for a,b in sea.columns]
sea["n"] = M.groupby("season").size(); sea.to_csv(DIAG/"csv/error_by_season.csv"); res["by_season"] = sea.round(3).to_dict("index")
M["cal_month"] = M.target_month.str[-2:]; cm = M.groupby("cal_month")[["actual","err_NAIVE_SEASONAL","err_RIDGE_BASE","err_RIDGE_F4","err_RIDGE_F5"]].mean().round(2); cm["n"]=M.groupby("cal_month").size(); cm.to_csv(DIAG/"csv/error_by_calendar_month.csv")
# correlation of error with level offset and with driver z-groups (association only)
from scipy import stats
res["corr_err_F4_with_levelOffset"] = float(np.corrcoef(M.err_RIDGE_F4, M.levelOffset_RIDGE_F4)[0,1])
res["corr_err_BASE_with_levelOffset"] = float(np.corrcoef(M.err_RIDGE_BASE, M.levelOffset_RIDGE_BASE)[0,1])
res["corr_err_F4_with_group_absz"] = {g: float(np.corrcoef(M.err_RIDGE_F4.abs(), G[g].values)[0,1]) for g in G}
res["mean_abs_z_by_group_overall"] = G.mean().round(3).to_dict(); res["mean_abs_z_by_group_by_year"] = G.assign(year=G.index.str[:4]).groupby("year").mean().round(2).to_dict("index")
res["mean_z_per_feature_overall"] = Z[F5_DIRECT].mean().round(2).to_dict()
res["mean_z_per_feature_2025"] = Z[Z.index.str[:4]=="2025"][F5_DIRECT].mean().round(2).to_dict()
res["mean_z_per_feature_2026"] = Z[Z.index.str[:4]=="2026"][F5_DIRECT].mean().round(2).to_dict()
res["n_rows_with_any_feature_outside_train_range"] = int((Z.n_outside_train_range>0).sum()); res["mean_n_features_outside_range"] = float(Z.n_outside_train_range.mean())
# annual mean target (full history) and training-level vs test-level
c = cand154().set_index("month"); ann = c.groupby(c.index.str[:4])[TARGET].agg(["mean","std","count"]).round(2); ann.to_csv(DIAG/"csv/annual_target_mean_2014_2026.csv"); res["annual_target"] = ann.to_dict("index")
# how much of F4 mean error is the training-level offset?
res["share_of_F4_bias_from_level_offset"] = s("levelOffset_RIDGE_F4")/s("err_RIDGE_F4")
res["share_of_F5_bias_from_level_offset"] = s("levelOffset_RIDGE_F5")/s("err_RIDGE_F5")
# naive-persistence-of-training-mean ("always predict training mean") MAE as a no-feature reference computed from saved info only (not a trained model)
res["MAE_predict_training_mean"] = float((M.actual-M.train_mean).abs().mean()); res["bias_predict_training_mean"] = float((M.train_mean-M.actual).mean())
res["MAE_seasonal_naive"] = float(M.err_NAIVE_SEASONAL.abs().mean())
save_json(res, "csv/d01_results.json")
# ---------------- charts
fig, ax = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
x = np.arange(len(M)); ax[0].plot(x, M.actual, "k-o", ms=3, label="actual"); ax[0].plot(x, M.pred_NAIVE_SEASONAL, "--", c="tab:gray", label="seasonal naive")
ax[0].plot(x, M.pred_RIDGE_BASE, c="tab:green", label="Ridge target-history"); ax[0].plot(x, M.pred_RIDGE_F4, c="tab:orange", label="Ridge 4-driver"); ax[0].plot(x, M.pred_RIDGE_F5, c="tab:red", label="Ridge 5-driver")
ax[0].plot(x, M.train_mean, ":", c="tab:blue", label="training-window mean (= Ridge intercept)"); ax[0].set_ylabel("Mn kg"); ax[0].legend(ncol=3, fontsize=8); ax[0].set_title("Actual vs forecasts and the training-window mean")
b = 0.4; ax[1].bar(x-b/2, M.levelOffset_RIDGE_F4, b, label="level offset (training mean - actual)", color="tab:blue"); ax[1].bar(x-b/2, M.modelContrib_RIDGE_F4, b, bottom=np.where(np.sign(M.modelContrib_RIDGE_F4)==np.sign(M.levelOffset_RIDGE_F4), M.levelOffset_RIDGE_F4, 0), label="model contribution (pred - training mean)", color="tab:orange", alpha=.8)
ax[1].plot(x, M.err_RIDGE_F4, "k.-", label="total F4 error"); ax[1].plot(x, M.err_RIDGE_BASE, c="tab:green", label="target-history error"); ax[1].axhline(0, c="k", lw=.5); ax[1].set_ylabel("error (Mn kg)")
ax[1].set_xticks(x); ax[1].set_xticklabels(M.target_month, rotation=90, fontsize=7); ax[1].legend(fontsize=8); ax[1].set_title("Four-driver Ridge error = level offset + feature contribution (exact decomposition)")
plt.tight_layout(); plt.savefig(DIAG/"charts/01_overforecast_decomposition.png", dpi=130); plt.close()
fig, ax = plt.subplots(figsize=(11, 6)); zz = Z[[f for f in F5_DIRECT if f!="y_seas_n_terms"]]; im_ = ax.imshow(zz.T.values, aspect="auto", cmap="RdBu_r", vmin=-4, vmax=4)
ax.set_yticks(range(zz.shape[1])); ax.set_yticklabels(zz.columns, fontsize=8); ax.set_xticks(range(len(zz))); ax.set_xticklabels(zz.index, rotation=90, fontsize=7); plt.colorbar(im_, label="z vs training window"); ax.set_title("Test-row features in units of their training window's SD (what the scaler/Ridge sees)")
plt.tight_layout(); plt.savefig(DIAG/"charts/02_feature_zscore_heatmap.png", dpi=130); plt.close()
fig, ax = plt.subplots(figsize=(11, 4.5)); full = cand154()[["month", TARGET]]; ax.plot(full.month, full[TARGET], c="k", lw=.8)
for yr, g in full.groupby(full.month.str[:4]): ax.hlines(g[TARGET].mean(), g.month.iloc[0], g.month.iloc[-1], colors="tab:red", lw=2)
ax.set_xticks(full.month[::6]); ax.set_xticklabels(full.month[::6], rotation=90, fontsize=7); ax.axvspan("2021-05", "2023-10", color="tab:blue", alpha=.12, label="earliest training window of the 5-driver study (2021-05..2023-10)")
ax.axvspan("2025-01", "2026-10", color="tab:orange", alpha=.12, label="test window"); ax.set_ylabel("Mn kg"); ax.legend(fontsize=8); ax.set_title("Monthly exports with annual means (red)")
plt.tight_layout(); plt.savefig(DIAG/"charts/03_target_series_annual_means.png", dpi=130); plt.close()
print(json.dumps({k: res[k] for k in ["mean_error","decomposition_mean","driver_increment_mean_F4_minus_BASE","buyer_increment_mean","share_of_F4_bias_from_level_offset","share_of_F5_bias_from_level_offset","MAE_predict_training_mean","bias_predict_training_mean","MAE_seasonal_naive","corr_err_F4_with_levelOffset","corr_err_BASE_with_levelOffset","corr_err_F4_with_group_absz","mean_abs_z_by_group_overall","mean_abs_z_by_group_by_year","n_rows_with_any_feature_outside_train_range","mean_n_features_outside_range"]}, indent=1, default=float))
print(json.dumps(res["by_year"], indent=1)); print(json.dumps(res["mean_z_per_feature_2025"])); print(json.dumps(res["mean_z_per_feature_2026"])); print(sea.round(2).to_string()); print(json.dumps(res["annual_target"]))
print(M[["target_month","actual","train_mean","err_RIDGE_BASE","err_RIDGE_F4","levelOffset_RIDGE_F4","modelContrib_RIDGE_F4","driverIncrement_F4_minus_BASE","err_RIDGE_F5"]].round(2).to_string())
