"""Select (by inner chronological validation at the final window ONLY, never by the 22-month test) and save the best defensible EXPERIMENTAL five-driver model (h=12). Not a production artifact."""
from fd_lib import *
import joblib, sklearn, scipy, datetime
h = 12; fs = fsets(h); D = load_horizon(h); C = configs(h, True); MD = FD/"models"; MD.mkdir(exist_ok=True)
CAND = ["A_F5_DIRECT_RIDGE", "A_F5_DIRECT_ENET", "B_F5_RESID_RIDGE", "B_F5_RESID_ENET"]       # all five drivers, pre-declared; XGBoost excluded (not justified at n=54)
def final_rows(cfg):
    tr = D[D.complete_F5].copy()
    if cfg["family"] == "resid": tr = tr[tr["base_"+cfg["base"]].notna()].copy(); tr["_t"] = tr.target_y_mn_kg-tr["base_"+cfg["base"]]
    else: tr["_t"] = tr.target_y_mn_kg
    return tr.sort_values("month")
sel = []
for n in CAND:
    cfg = C[n]; tr = final_rows(cfg); algo = cfg["algo"]; p, ninner, imae = tune(tr, "_t", cfg["feats"], algo, RIDGE_GRID if algo == "ridge" else ENET_GRID, h)
    sel.append(dict(model=n, n_train=len(tr), n_inner_folds=ninner, inner_MAE=imae, params=json.dumps(p)))
S = pd.DataFrame(sel).sort_values("inner_MAE"); S.to_csv(FD/"final_model_selection_inner_validation.csv", index=False); print(S.to_string())
best = S.iloc[0].model; cfg = C[best]; tr = final_rows(cfg); params = json.loads(S.iloc[0].params); algo = cfg["algo"]
X = tr[cfg["feats"]].to_numpy(float); y = tr["_t"].to_numpy(float); assert not np.isnan(X).any() and not np.isnan(y).any()
model = pipe(algo, params).fit(X, y)
bf = fs["BASE"]; Bl = D[D.complete_BASE]; basem = pipe("ridge", dict(alpha=ALPHA_FIXED)).fit(Bl[bf].to_numpy(float), Bl.target_y_mn_kg.to_numpy(float)) if cfg["family"] == "resid" else None
metrics_json = json.load(open(FD/"metrics.json")); M12 = metrics_json["metrics"]["12"]
lin = model.named_steps["m"]; coefs = pd.DataFrame(dict(feature=cfg["feats"], group=[next((g for g in DRIVER_GROUPS if f in fs[g]), "TARGET_HISTORY") for f in cfg["feats"]], std_coef=lin.coef_, scaler_mean=model.named_steps["sc"].mean_, scaler_scale=model.named_steps["sc"].scale_)); coefs.to_csv(FD/"final_model_coefficients.csv", index=False)
art = dict(model=model, baseline_model=basem, family=cfg["family"], algorithm=algo, features=cfg["feats"], baseline_features=bf if basem is not None else None, hyperparameters=params, target="target_y_mn_kg (million kg, monthly Sri Lanka tea exports)", horizon_months=h)
joblib.dump(art, MD/"five_driver_experimental_model_h12.joblib")
tr_last = tr.month.max(); meta = dict(
    status="EXPERIMENTAL RESEARCH MODEL - NOT PRODUCTION. Production default remains v1.3.0 (ml-service/trained_models/default_version.json unchanged).", model_name=best, role=cfg["role"], family=cfg["family"], algorithm=algo, hyperparameters=params,
    selection_rule="lowest nested chronological inner-validation MAE at the final training window among four pre-declared five-driver candidates; the 22-month out-of-sample test was NOT used for selection", candidates_inner_validation=sel,
    drivers_included=[DRIVER_LABEL[g] for g in DRIVER_GROUPS], features=cfg["feats"], residual_model_features_are_drivers_only=cfg["family"] == "resid", baseline_stage=("Ridge(alpha=10) on 8 target-history features, long history 2014-01..2026-10 (154 rows)" if basem is not None else None),
    horizon_months=h, target="monthly tea export quantity, million kg", availability_rules=dict(target_lag_months=15, fx=13, oni=14, rain=13, price=13, buyer="Comtrade first-release date <= end of origin month (origin = target - 12), staleness <= 9 months, latest revised values"),
    training_rows=len(tr), training_target_months=[tr.month.min(), tr_last], training_origin_months=[im(mi(tr.month.min())-12), im(mi(tr_last)-12)], note_on_sample="only 54 five-driver-complete months (2021-05..2026-10, with gaps); not 154",
    dataset_hashes={p.name: sha(p) for p in [PRIMARY, CAND, PROV, BIDX]} if False else {p.name: sha(p) for p in [PRIMARY, ACQ/"processed/m1_real_data_training_candidate.csv", PROV, BIDX]},
    software=dict(python=platform.python_version(), sklearn=sklearn.__version__, pandas=pd.__version__, numpy=np.__version__, scipy=scipy.__version__, joblib=joblib.__version__), trained_on=str(datetime.date.today()),
    outer_validation_h12_22_test_months_2025_01_to_2026_10=M12[best], outer_validation_reference=dict(target_history_long=M12["D_BASE_RIDGE_LONG"], seasonal_naive=M12["E_NAIVE_SEASONAL"], four_driver_direct_restricted=M12["C_F4_DIRECT_RIDGE_RESTR"], four_driver_residual_restricted=M12["C_F4_RESID_RIDGE_RESTR"]),
    reproduce="python scripts/01_verify_and_build.py; 02_run_experiments.py; 05_train_final_model.py (fits are deterministic; seeds fixed)")
(MD/"model_metadata.json").write_text(json.dumps(meta, indent=1, default=str)); (MD/"feature_configuration.json").write_text(json.dumps(dict(feature_sets=fsets(h), model_features=cfg["feats"], baseline_features=bf, drivers={g: fs[g] for g in DRIVER_GROUPS}), indent=1))
(MD/"training_configuration.json").write_text(json.dumps(dict(family=cfg["family"], algorithm=algo, hyperparameters=params, nested_grid=dict(ridge=[g["alpha"] for g in RIDGE_GRID], enet=ENET_GRID), min_inner_train=MIN_INNER, min_inner_folds=MIN_FOLDS, baseline_alpha=ALPHA_FIXED, lag_rule=LAG), indent=1))
(MD/"predict_five_driver.py").write_text('''"""Load the experimental five-driver model and predict. Usage: predict(art, features_dict, baseline_features_dict=None) -> million kg.
Features must be built with scripts/fd_lib.py (tea_features + buyer_features, horizon 12) under the documented availability rules."""
import joblib, numpy as np
def load(path): return joblib.load(path)
def predict(art, f, fb=None):
    x = np.array([[f[k] for k in art["features"]]], float); r = float(art["model"].predict(x)[0])
    if art["family"] == "resid":
        b = float(art["baseline_model"].predict(np.array([[ (fb or f)[k] for k in art["baseline_features"]]], float))[0]); return b + r
    return r
''')
# reproducibility: reload and compare; refit from scratch and compare
art2 = joblib.load(MD/"five_driver_experimental_model_h12.joblib"); sys.path.insert(0, str(MD)); import predict_five_driver as pf
pred_saved = [pf.predict(art2, r) for r in tr.to_dict("records")]; model_b = pipe(algo, params).fit(X, y); pred_refit = model_b.predict(X)
if cfg["family"] == "resid": pred_refit = pred_refit+np.array([float(basem.predict(np.array([[r[k] for k in bf]], float))[0]) for r in tr.to_dict("records")])
rep = dict(max_abs_diff_saved_vs_refit=float(np.abs(np.array(pred_saved)-pred_refit).max()), in_sample_MAE_not_a_performance_measure=float(np.abs(np.array(pred_saved)-tr.target_y_mn_kg.values).mean()))
(MD/"reproducibility_check.json").write_text(json.dumps(rep, indent=1)); print(json.dumps(dict(best=best, params=params, rep=rep, n=len(tr)), default=str)); print(coefs.round(4).to_string())
