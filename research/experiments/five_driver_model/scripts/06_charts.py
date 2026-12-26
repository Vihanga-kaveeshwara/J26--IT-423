from fd_lib import *
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
P = pd.read_csv(FD/"predictions.csv"); M = json.load(open(FD/"metrics.json"))["metrics"]; L = pd.read_csv(FD/"lodo_results.csv"); Sd = pd.read_csv(FD/"driver_contribution_summary.csv"); meta = json.load(open(FD/"models/model_metadata.json")); best = meta["model_name"]
g12 = P[P.horizon == 12]; W = g12.pivot(index="target_month", columns="model", values="predicted"); act = g12[g12.model == "E_NAIVE_SEASONAL"].set_index("target_month").actual; x = np.arange(len(W))
sty = [("E_NAIVE_SEASONAL", "gray", "--", "E seasonal naive"), ("D_BASE_RIDGE_LONG", "tab:green", "-", "D target-history (long)"), ("C_F4_DIRECT_RIDGE_RESTR", "tab:orange", ":", "C four-driver direct (same rows)"), ("A_F5_DIRECT_RIDGE", "tab:red", "-", "A five-driver direct"), ("B_F5_RESID_RIDGE", "tab:purple", "-", "B five-driver baseline+residual")]
fig, ax = plt.subplots(2, 1, figsize=(13, 8.5), sharex=True); ax[0].plot(x, act.values, "k-o", ms=3.5, lw=1.6, label="actual")
for m, c, ls, lab in sty: ax[0].plot(x, W[m].values, c=c, ls=ls, label=lab); ax[1].plot(x, (W[m]-act).values, c=c, ls=ls, label=lab)
ax[0].set_ylabel("Mn kg"); ax[0].legend(ncol=3, fontsize=8); ax[0].set_title("h=12 out-of-sample forecasts, 22 test months (2025-01 .. 2026-10)"); ax[1].axhline(0, c="k", lw=.5); ax[1].set_ylabel("error (pred - actual)")
ax[1].set_xticks(x); ax[1].set_xticklabels(W.index, rotation=90, fontsize=7); plt.tight_layout(); plt.savefig(FD/"actual_vs_predicted.png", dpi=130); plt.close()
fig, ax = plt.subplots(1, 3, figsize=(17, 5)); lab = [DRIVER_LABEL[g] for g in DRIVER_GROUPS]
for k, (m, c) in enumerate([("B_F5_RESID_RIDGE", "tab:purple"), ("A_F5_DIRECT_RIDGE", "tab:red")]):
    s = Sd[(Sd.horizon == 12) & (Sd.model == m) & (Sd.group.isin(DRIVER_GROUPS))].set_index("group").reindex(DRIVER_GROUPS); ax[0].bar(np.arange(5)+(k-.5)*.38, s.mean_abs_contribution, .38, color=c, label=m)
ax[0].set_xticks(range(5)); ax[0].set_xticklabels(lab, rotation=20, fontsize=8); ax[0].set_ylabel("mean |standardised contribution| (Mn kg)"); ax[0].legend(fontsize=8); ax[0].set_title("Model contribution (association, not causal)")
for k, (m, c) in enumerate([("B_F5_RESID_RIDGE", "tab:purple"), ("A_F5_DIRECT_RIDGE", "tab:red")]):
    s = L[(L.horizon == 12) & (L.model == m)].set_index("dropped").reindex(DRIVER_GROUPS); ax[1].bar(np.arange(5)+(k-.5)*.38, s.delta_MAE_without_minus_full, .38, color=c, label=m)
ax[1].axhline(0, c="k", lw=.6); ax[1].set_xticks(range(5)); ax[1].set_xticklabels(lab, rotation=20, fontsize=8); ax[1].set_ylabel("MAE without driver - MAE with (Mn kg)"); ax[1].set_title("Leave-one-driver-out (+ = driver helps)"); ax[1].legend(fontsize=8)
for k, (m, c) in enumerate([("A_F5_DIRECT_RIDGE_A10", "tab:blue"), ("A_F5_DIRECT_RIDGE", "tab:cyan")]):
    s = L[(L.horizon == 6) & (L.model == m)].set_index("dropped").reindex(DRIVER_GROUPS); ax[2].bar(np.arange(5)+(k-.5)*.38, s.delta_MAE_without_minus_full, .38, color=c, label="h=6 "+m)
ax[2].axhline(0, c="k", lw=.6); ax[2].set_xticks(range(5)); ax[2].set_xticklabels(lab, rotation=20, fontsize=8); ax[2].set_title("h=6 leave-one-driver-out (exploratory)"); ax[2].legend(fontsize=8)
plt.tight_layout(); plt.savefig(FD/"feature_importance.png", dpi=130); plt.close()
fig, ax = plt.subplots(1, 3, figsize=(17, 4.6))
for m, c, ls, lab_ in sty: ax[0].plot(x, (W[m]-act).values, c=c, ls=ls, label=lab_)
ax[0].axhline(0, c="k", lw=.5); ax[0].set_title("Residuals over time"); ax[0].set_xticks(x[::3]); ax[0].set_xticklabels(W.index[::3], rotation=90, fontsize=7); ax[0].legend(fontsize=7)
for m, c, ls, lab_ in sty: ax[1].scatter(act.values, (W[m]-act).values, c=c, s=14, label=lab_)
ax[1].axhline(0, c="k", lw=.5); ax[1].set_xlabel("actual (Mn kg)"); ax[1].set_title("Residual vs actual")
ax[2].boxplot([(W[m]-act).values for m, *_ in sty], tick_labels=["naive", "target-hist", "4-drv dir", "5-drv dir", "5-drv resid"]); ax[2].axhline(0, c="k", lw=.5); ax[2].set_title("Residual distribution")
plt.tight_layout(); plt.savefig(FD/"residual_plots.png", dpi=130); plt.close()
F = pd.read_csv(FD/"fold_results.csv"); F = F[F.horizon == 12]; names = ["E_NAIVE_SEASONAL", "D_BASE_RIDGE_LONG", "C_F4_DIRECT_RIDGE_RESTR", "A_F5_DIRECT_RIDGE", "B_F5_RESID_RIDGE"]; piv = F[F.model.isin(names)].pivot(index="fold", columns="model", values="MAE")[names]
ax = piv.plot.bar(figsize=(9, 4.5)); ax.set_ylabel("MAE (Mn kg)"); ax.set_title("h=12 fold-level MAE"); plt.tight_layout(); plt.savefig(FD/"fold_mae.png", dpi=130); plt.close()
fig, ax = plt.subplots(figsize=(9, 4.5)); names = ["E_NAIVE_SEASONAL", "D_BASE_RIDGE_LONG", "D_BASE_RIDGE_RESTR", "C_F4_DIRECT_RIDGE_RESTR", "A_F5_DIRECT_RIDGE", "A_F5_DIRECT_RIDGE_A10", "B_F5_RESID_RIDGE"]
for m in names:
    ys = [M[str(h)][m]["MAE"] if m in M[str(h)] else np.nan for h in (3, 6, 12)]; ax.plot([3, 6, 12], ys, "o-", label=m)
ax.set_xticks([3, 6, 12]); ax.set_xlabel("horizon (months); results kept separate, same 22 test months"); ax.set_ylabel("MAE (Mn kg)"); ax.legend(fontsize=7); ax.set_title("MAE by horizon")
plt.tight_layout(); plt.savefig(FD/"mae_by_horizon.png", dpi=130); plt.close(); print("charts ok", best)
