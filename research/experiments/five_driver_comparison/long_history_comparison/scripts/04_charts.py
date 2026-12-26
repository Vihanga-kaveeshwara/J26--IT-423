from lh_common import *
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
P = pd.read_csv(LH/"predictions.csv"); M = json.load(open(LH/"metrics.json")); T = P[P.dataset == "test22"]; W = T.pivot(index="target_month", columns="model", values="predicted"); act = T[T.model == "A_NAIVE_SEASONAL"].set_index("target_month").actual
fig, ax = plt.subplots(2, 1, figsize=(12, 8), sharex=True); x = np.arange(len(W))
ax[0].plot(x, act.values, "k-o", ms=3, label="actual")
for m, c, ls in [("A_NAIVE_SEASONAL", "gray", "--"), ("B_LONG_BASE", "tab:green", "-"), ("C_LONG_F4", "tab:orange", "-"), ("D_RESTR_F4", "tab:red", ":"), ("E_RESTR_F5", "tab:purple", ":")]: ax[0].plot(x, W[m].values, c=c, ls=ls, label=m)
ax[0].legend(ncol=3, fontsize=8); ax[0].set_ylabel("Mn kg"); ax[0].set_title("Actual vs forecasts (22 test months)")
for m, c in [("A_NAIVE_SEASONAL", "gray"), ("B_LONG_BASE", "tab:green"), ("C_LONG_F4", "tab:orange"), ("D_RESTR_F4", "tab:red"), ("E_RESTR_F5", "tab:purple")]: ax[1].plot(x, (W[m]-act).values, c=c, label=m)
ax[1].axhline(0, c="k", lw=.5); ax[1].set_xticks(x); ax[1].set_xticklabels(W.index, rotation=90, fontsize=7); ax[1].set_ylabel("error (pred - actual)"); ax[1].legend(ncol=3, fontsize=8)
plt.tight_layout(); plt.savefig(LH/"charts/01_predictions_and_errors.png", dpi=130); plt.close()
names = ["A_NAIVE_SEASONAL", "B_LONG_BASE", "RESTR_BASE", "C_LONG_F4", "D_RESTR_F4", "E_RESTR_F5", "LONG_F4-PRICE", "LONG_F4_matchedN", "RESID_F4_long", "RESID_F4_restr", "RESID_F5_restr"]
fig, ax = plt.subplots(figsize=(11, 4.5)); mae = [M["metrics_test22"][n]["MAE"] for n in names]; col = ["gray", "tab:green", "tab:green", "tab:orange", "tab:red", "tab:purple"]+["lightsteelblue"]*5
ax.bar(range(len(names)), mae, color=col); ax.set_xticks(range(len(names))); ax.set_xticklabels(names, rotation=40, ha="right", fontsize=8); ax.set_ylabel("MAE (Mn kg)")
for i, n in enumerate(names):
    g = T[T.model == n]; lab = f"n={int(g.n_train.min())}-{int(g.n_train.max())}" if g.n_train.notna().any() else ""; ax.text(i, mae[i]+.03, f"{mae[i]:.2f}\n{lab}", ha="center", fontsize=7)
ax.set_title("MAE on 22 test months (primary A–E in saturated colours; exploratory pale)"); plt.tight_layout(); plt.savefig(LH/"charts/02_mae_by_model.png", dpi=130); plt.close()
fig, ax = plt.subplots(figsize=(8, 4.5))
for fam, c in [("BASE", "tab:green"), ("F4", "tab:orange")]:
    pts = [(M["n_train_by_model"][f"LONG_{fam}_w{N}"]["mean"], M["metrics_test22"][f"LONG_{fam}_w{N}"]["MAE"]) for N in (24, 36, 60)]
    pts.append((M["n_train_by_model"][f"LONG_{fam}_matchedN"]["mean"], M["metrics_test22"][f"LONG_{fam}_matchedN"]["MAE"]))
    pts.append((M["n_train_by_model"]["B_LONG_BASE" if fam == "BASE" else "C_LONG_F4"]["mean"], M["metrics_test22"]["B_LONG_BASE" if fam == "BASE" else "C_LONG_F4"]["MAE"]))
    rp = "RESTR_BASE" if fam == "BASE" else "D_RESTR_F4"; pts.append((M["n_train_by_model"][rp]["mean"], M["metrics_test22"][rp]["MAE"]))
    pts = sorted(pts); ax.plot(*zip(*pts), "o-", c=c, label=f"Ridge {fam}")
ax.set_xlabel("mean training rows (most-recent-N windows, matched-N, restricted-54 and full history)"); ax.set_ylabel("MAE (Mn kg)"); ax.axhline(M["metrics_test22"]["A_NAIVE_SEASONAL"]["MAE"], c="gray", ls="--", label="seasonal naive"); ax.legend(); ax.set_title("MAE vs training-sample size (non-monotonic = noise-level differences)")
plt.tight_layout(); plt.savefig(LH/"charts/03_training_size_curve.png", dpi=130); plt.close()
y = pd.DataFrame({k: {yy: v["MAE"] for yy, v in M["extended_by_year"][k].items()} for k in ["A_NAIVE_SEASONAL", "B_LONG_BASE", "C_LONG_F4", "RESID_F4_long"]})
ax = y.plot.bar(figsize=(10, 4.5)); ax.set_ylabel("MAE (Mn kg)"); ax.set_title("Extended exploratory evaluation, long-history models, by target year (2018-04…2026-10)"); plt.tight_layout(); plt.savefig(LH/"charts/04_extended_mae_by_year.png", dpi=130); plt.close()
S = pd.read_csv(LH/"training_sample_by_origin.csv"); fig, ax = plt.subplots(figsize=(10, 3.8)); ax.plot(S.target_month, S.n_long_F4, "o-", label="long-history F4"); ax.plot(S.target_month, S.n_restricted, "s-", label="restricted (54-row) sample"); ax.set_xticks(range(len(S))); ax.set_xticklabels(S.target_month, rotation=90, fontsize=7); ax.set_ylabel("training rows"); ax.legend(); ax.set_title("Training rows per forecast origin")
plt.tight_layout(); plt.savefig(LH/"charts/05_training_rows_per_origin.png", dpi=130); plt.close(); print("ok")
