"""Shared library for the five-driver model experiment. Pure functions; reads research datasets, writes only inside experiments/five_driver_model/.
Nothing from production (ml-service) is imported or modified."""
import sys, json, math, calendar, hashlib, warnings, platform
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
FD = Path(__file__).resolve().parents[1]; RES = FD.parents[1]; ACQ = RES/"data_acquisition"; BD = ACQ/"buyer_demand"
PRIMARY = BD/"processed/m1_five_driver_dataset_B1.csv"        # primary five-driver dataset (B1, Comtrade release-date rule, h=12)
CAND = ACQ/"processed/m1_real_data_training_candidate.csv"    # four-driver candidate (comparison / cross-check only)
PROV = ACQ/"processed/observation_provenance.csv"; BIDX = BD/"processed/buyer_demand_index.csv"
LAG = dict(y=3, fx=1, oni=2, rain=1, price=1); LAG_Y = 3
MIN_TRAIN = 20; MIN_INNER = 8; MIN_FOLDS = 4; MIN_BASE = 36; ALPHA_FIXED = 10.0
def mi(m): y, k = map(int, m.split("-")); return y*12+k-1
def im(i): return f"{i//12}-{i%12+1:02d}"
def eom(o): y, m = map(int, o.split("-")); return f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p): return pd.read_csv(p, keep_default_na=False, na_values=[""])
# ---------------------------------------------------------------- feature names (horizon h)
def fsets(h):
    yl = [f"y_m{h+3}", f"y_m{h+4}", f"y_m{h+5}"]
    FX = ["fx_logchg_3m", "fx_logchg_12m"]; ONI = ["oni_latest", "oni_chg_3m"]; RAIN = ["rain_latest", "rain_3m_mean"]; PRICE = ["price_usd_latest", "price_usd_logchg_3m"]; BUY = ["buyer_B1_dir_log3", "buyer_B1_dir_logchg3"]
    BASE = yl+["y_roll3_mean", "y_seas_mean", "y_seas_n_terms", "cal_sin", "cal_cos"]
    return dict(BASE=BASE, FX=FX, ONI=ONI, RAIN=RAIN, PRICE=PRICE, BUY=BUY, DRV4=FX+ONI+RAIN+PRICE, DRV5=FX+ONI+RAIN+PRICE+BUY, F4=BASE+FX+ONI+RAIN+PRICE, F5=BASE+FX+ONI+RAIN+PRICE+BUY)
DRIVER_GROUPS = ["FX", "ONI", "RAIN", "PRICE", "BUY"]; DRIVER_LABEL = dict(FX="USD/LKR", ONI="ONI (ENSO)", RAIN="Rainfall", PRICE="Tea auction price", BUY="Buyer Demand (B1)")
# ---------------------------------------------------------------- builder (re-implementation of the verified construction, parameterised by horizon)
def load_series():
    pv = pd.read_csv(PROV, keep_default_na=False); ok = pv[(pv.usable_in_candidate.astype(str) == "True") & (pv.value != "")]
    names = dict(y="TEA_EXPORT_QTY_KG", fx="USD_LKR", oni="ONI", rain="RAINFALL_MM", price="TEA_AUCTION_PRICE_USD")
    S = {k: {r.month: float(r.value) for r in ok[ok.variable == v].itertuples()} for k, v in names.items()}
    tgt = {r.month: (float(r.value)/1e6, r.provenance_class) for r in pv[pv.variable == "TEA_EXPORT_QTY_KG"].itertuples() if r.value != ""}
    return S, tgt
def tea_features(S, t, h):
    def g(var, k):
        assert k >= h+LAG[var], (var, k, h)
        return S[var].get(im(mi(t)-k))
    f = {}; y = [g("y", h+LAG["y"]+i) for i in range(3)]
    for i, v in enumerate(y): f[f"y_m{h+3+i}"] = None if v is None else v/1e6
    f["y_roll3_mean"] = sum(y)/3/1e6 if all(v is not None for v in y) else None
    ks = [k for k in (12, 24, 36, 48, 60) if k >= h+LAG["y"]][:3]; seas = [g("y", k) for k in ks]
    f["y_seas_mean"] = (sum(v for v in seas if v is not None)/max(1, sum(v is not None for v in seas))/1e6) if any(v is not None for v in seas) else None
    f["y_seas_n_terms"] = sum(v is not None for v in seas); mo = int(t[5:]); f["cal_sin"], f["cal_cos"] = math.sin(2*math.pi*mo/12), math.cos(2*math.pi*mo/12)
    k0 = h+LAG["fx"]; x0, x3, x12 = g("fx", k0), g("fx", k0+3), g("fx", k0+12)
    f["fx_logchg_3m"] = math.log(x0/x3) if x0 and x3 else None; f["fx_logchg_12m"] = math.log(x0/x12) if x0 and x12 else None
    k0 = h+LAG["oni"]; o0, o3 = g("oni", k0), g("oni", k0+3); f["oni_latest"] = o0; f["oni_chg_3m"] = (o0-o3) if o0 is not None and o3 is not None else None
    k0 = h+LAG["rain"]; r = [g("rain", k0+i) for i in range(3)]; f["rain_latest"] = r[0]; f["rain_3m_mean"] = sum(r)/3 if all(v is not None for v in r) else None
    k0 = h+LAG["price"]; p0, p3 = g("price", k0), g("price", k0+3); f["price_usd_latest"] = p0; f["price_usd_logchg_3m"] = math.log(p0/p3) if p0 and p3 else None
    return f
def buyer_series(poison_after=None, idx=None):
    idx = idx if idx is not None else {r["month"]: r for r in pd.read_csv(BIDX, keep_default_na=False).to_dict("records")}; S = {}
    for m, r in idx.items():
        if r["B1_DIRECT_QTY_KG"] != "":
            dq, tq, av = float(r["B1_DIRECT_QTY_KG"]), float(r["B1_TOTAL_QTY_KG"]), r["B1_first_available"]
            if poison_after and av > poison_after: dq = tq = 1e9
            S[m] = (dq, tq, av, r["B1_any_revised"])
    return S
def buyer_features(o, S, release_shift_days=0):
    """as-of rule: latest m (m>=o-9) whose 6-month window was first released by Comtrade on/before the last day of origin month o."""
    lim = eom(o)
    for k in range(0, 10):
        m = im(mi(o)-k); win = [im(mi(m)-j) for j in range(6)]
        if not all(w in S for w in win): continue
        if any(S[w][2] > lim for w in win): continue
        d = [S[w][0] for w in win]; t_ = [S[w][1] for w in win]; d3, d3p = sum(d[:3])/3, sum(d[3:])/3
        assert all(mi(w) <= mi(o) for w in win)
        return {"buyer_B1_dir_log3": math.log(d3), "buyer_B1_dir_logchg3": math.log(d3/d3p), "buyer_B1_source_month": m, "buyer_B1_first_available": max(S[w][2] for w in win), "buyer_B1_staleness_months": k, "buyer_B1_any_revised": S[m][3]}
    return None
def build_dataset(h, S=None, tgt=None, bS=None):
    if S is None: S, tgt = load_series()
    if bS is None: bS = buyer_series()
    fs = fsets(h); rows = []; m = "2014-01"
    while m <= "2026-10":
        f = tea_features(S, m, h); o = im(mi(m)-h); b = buyer_features(o, bS)
        r = dict(month=m, origin_month=o, target_y_mn_kg=tgt[m][0], target_provenance=tgt[m][1], **f)
        for k in fs["BUY"]+["buyer_B1_source_month", "buyer_B1_first_available", "buyer_B1_staleness_months", "buyer_B1_any_revised"]: r[k] = b[k] if b else None
        rows.append(r); m = im(mi(m)+1)
    df = pd.DataFrame(rows)
    for c in ["BASE", "F4", "F5"]: df[f"complete_{c}"] = df[fs[c]].notna().all(axis=1)
    return df
# ---------------------------------------------------------------- models
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge, ElasticNet
XGB = dict(n_estimators=160, max_depth=2, learning_rate=0.05, subsample=0.9, colsample_bytree=0.9, objective="reg:squarederror", random_state=42, n_jobs=1)
RIDGE_GRID = [dict(alpha=a) for a in (1000.0, 300.0, 100.0, 30.0, 10.0, 3.0, 1.0)]                    # strongest regularisation first (ties -> stronger)
ENET_GRID = [dict(alpha=a, l1_ratio=l) for a in (1.0, 0.3, 0.1, 0.03, 0.01) for l in (0.2, 0.6)]
DEFAULTS = dict(ridge=dict(alpha=ALPHA_FIXED), enet=dict(alpha=0.1, l1_ratio=0.6), xgb={})
def pipe(algo, p):
    if algo == "ridge": return Pipeline([("sc", StandardScaler()), ("m", Ridge(alpha=p["alpha"]))])
    if algo == "enet": return Pipeline([("sc", StandardScaler()), ("m", ElasticNet(alpha=p["alpha"], l1_ratio=p["l1_ratio"], max_iter=200000, tol=1e-7, random_state=0))])
    from xgboost import XGBRegressor; return XGBRegressor(**XGB)
def fit_predict(algo, p, X, y, x):
    m = pipe(algo, p).fit(X, y); return float(m.predict(np.asarray(x, float).reshape(1, -1))[0])
def tune(tr, tcol, feats, algo, grid, h):
    """nested chronological validation INSIDE the training rows: inner target s is predicted by a model fitted on training rows with month <= s-h-LAG_Y."""
    mo = tr.month.map(mi).values; X = tr[feats].to_numpy(float); y = tr[tcol].to_numpy(float); inner = []
    for i in range(len(tr)):
        n = int((mo <= mo[i]-h-LAG_Y).sum())
        if n >= MIN_INNER: inner.append((i, n))
    if len(inner) < MIN_FOLDS: return None, len(inner), None
    sc = [np.mean([abs(fit_predict(algo, p, X[:n], y[:n], X[i])-y[i]) for i, n in inner]) for p in grid]
    return grid[int(np.argmin(sc))], len(inner), float(min(sc))
def add_base(df, h, kind="ridge"):
    """rolling out-of-sample baseline forecast for every row s: target-history Ridge (alpha 10) fitted on rows with month <= s-h-3 (needs >= MIN_BASE rows) or seasonal naive."""
    fs = fsets(h); out = []
    for s in df.month:
        if kind == "naive": out.append(float(df.loc[df.month == s, "y_seas_mean"].iloc[0])); continue
        a = df[(df.month.map(mi) <= mi(s)-h-LAG_Y) & df.complete_BASE]
        if len(a) < MIN_BASE: out.append(np.nan); continue
        out.append(fit_predict("ridge", dict(alpha=ALPHA_FIXED), a[fs["BASE"]].to_numpy(float), a["target_y_mn_kg"].to_numpy(float), df.loc[df.month == s, fs["BASE"]].iloc[0].to_numpy(float)))
    return np.array(out)
def run_origin(df, t, cfg, h, tune_on=True):
    """cfg: family direct|resid, algo, feats, rows 'own'|'F5', tuned bool, base ridge|naive. df must carry columns base_ridge/base_naive (rolling OOS baselines)."""
    fs = fsets(h); feats = cfg["feats"]; adm = df[df.month.map(mi) <= mi(t)-h-LAG_Y]
    tr = adm[adm.complete_F5] if cfg["rows"] == "F5" else adm[adm[feats].notna().all(axis=1)]
    row = df.loc[df.month == t].iloc[0]; assert not row[feats].isna().any(), (t, "test row features incomplete")
    if cfg["family"] == "resid":
        bc = "base_"+cfg["base"]; tr = tr[tr[bc].notna()].copy(); tr["_t"] = tr["target_y_mn_kg"]-tr[bc]; tcol = "_t"; base = float(row[bc]); assert not np.isnan(base)
    else: tr = tr.copy(); tr["_t"] = tr["target_y_mn_kg"]; tcol = "_t"; base = 0.0
    tr = tr.sort_values("month"); assert (tr.month.map(mi) <= mi(t)-h-LAG_Y).all()
    algo = cfg["algo"]; p = DEFAULTS[algo]; n_inner = 0; inner_mae = None
    if cfg.get("tuned") and algo in ("ridge", "enet") and tune_on:
        pp, n_inner, inner_mae = tune(tr, tcol, feats, algo, RIDGE_GRID if algo == "ridge" else ENET_GRID, h)
        if pp is not None: p = pp
    elif algo == "ridge" and cfg.get("alpha"): p = dict(alpha=cfg["alpha"])
    X = tr[feats].to_numpy(float); y = tr[tcol].to_numpy(float); assert not np.isnan(X).any() and not np.isnan(y).any()
    m = pipe(algo, p).fit(X, y); x = row[feats].to_numpy(float).astype(float); res = float(m.predict(x.reshape(1, -1))[0])
    info = dict(pred=base+res, resid_pred=res if cfg["family"] == "resid" else None, baseline=base if cfg["family"] == "resid" else None, n_train=len(tr), train_first=tr.month.min(), train_last=tr.month.max(), train_target_mean=float(y.mean()),
                params=json.dumps(p), n_inner_folds=n_inner, inner_mae=inner_mae, tuned_default=bool(cfg.get("tuned") and n_inner < MIN_FOLDS and algo != "xgb"))
    if algo in ("ridge", "enet"):
        sc, lm = m.named_steps["sc"], m.named_steps["m"]; z = (x-sc.mean_)/np.where(sc.scale_ == 0, 1, sc.scale_); info["lin"] = dict(coef=lm.coef_.copy(), intercept=float(lm.intercept_), z=z, feats=list(feats), scaler_mean=sc.mean_.copy(), scaler_scale=sc.scale_.copy())
    else: info["imp"] = dict(zip(feats, m.feature_importances_))
    return info
# ---------------------------------------------------------------- metrics / inference
def metrics(a, p):
    a = np.asarray(a, float); p = np.asarray(p, float); e = p-a; ss = ((a-a.mean())**2).sum()
    return dict(n=int(len(a)), MAE=float(np.abs(e).mean()), RMSE=float(np.sqrt((e**2).mean())), MAPE_pct=float((np.abs(e)/np.abs(a)).mean()*100), sMAPE_pct=float((2*np.abs(e)/(np.abs(a)+np.abs(p))).mean()*100), bias=float(e.mean()), R2=float(1-(e**2).sum()/ss) if ss > 0 else None)
FOLDS = {"F1": ("2025-01", "2025-06"), "F2": ("2025-07", "2025-12"), "F3": ("2026-01", "2026-06"), "F4": ("2026-07", "2026-10")}
def fold_of(t):
    for k, (a, b) in FOLDS.items():
        if a <= t <= b: return k
    return "OUT"
# ---------------------------------------------------------------- experiment definitions
def load_horizon(h):
    """h=12 -> the PRIMARY dataset file itself (flags recomputed from non-null features); h=6,3 -> derived by the validated builder."""
    fs = fsets(h)
    if h == 12:
        D = load(PRIMARY)
        for c in D.columns:
            if c not in ("month", "origin_month", "target_provenance", "target_quality_flag", "buyer_B1_source_month", "buyer_B1_first_available", "buyer_B1_any_revised") and not c.startswith("complete_") and "source_month" not in c:
                D[c] = pd.to_numeric(D[c], errors="coerce")
        for c in ["BASE", "F4", "F5"]: D[f"complete_{c}"] = D[fs[c]].notna().all(axis=1)
    else:
        D = load(FD/f"data/five_driver_dataset_B1_h{h}.csv")
        for c in ["BASE", "F4", "F5"]: D[f"complete_{c}"] = D[fs[c]].notna().all(axis=1)
    D["base_ridge"] = add_base(D, h, "ridge"); D["base_naive"] = D["y_seas_mean"].astype(float)
    return D
def configs(h, full=True):
    fs = fsets(h); B, D4, D5 = fs["BASE"], fs["DRV4"], fs["DRV5"]; F4, F5 = fs["F4"], fs["F5"]; C = {}
    def add(name, role, family, algo, feats, rows="own", tuned=True, base="ridge", alpha=None, expl=False):
        C[name] = dict(role=role, family=family, algo=algo, feats=feats, rows=rows, tuned=tuned, base=base, alpha=alpha, exploratory=expl)
    add("E_NAIVE_SEASONAL", "E seasonal naive", "naive", "naive", ["y_seas_mean"], tuned=False)
    add("D_BASE_RIDGE_LONG", "D target-history (long history, also the baseline stage of B/C-resid)", "direct", "ridge", B, tuned=False, alpha=ALPHA_FIXED)
    add("D_BASE_RIDGE_RESTR", "D target-history on the five-driver rows", "direct", "ridge", B, rows="F5", tuned=False, alpha=ALPHA_FIXED)
    add("A_F5_DIRECT_RIDGE", "A five-driver direct (nested-tuned alpha)", "direct", "ridge", F5, rows="F5")
    add("A_F5_DIRECT_RIDGE_A10", "A five-driver direct, alpha=10 fixed (reproduces earlier study)", "direct", "ridge", F5, rows="F5", tuned=False, alpha=ALPHA_FIXED)
    add("B_F5_RESID_RIDGE", "B five-driver baseline-plus-residual (nested-tuned alpha)", "resid", "ridge", D5, rows="F5")
    add("C_F4_DIRECT_RIDGE_RESTR", "C four-driver direct, identical rows to A", "direct", "ridge", F4, rows="F5")
    add("C_F4_DIRECT_RIDGE_RESTR_A10", "C four-driver direct, alpha=10 fixed (reproduces earlier study)", "direct", "ridge", F4, rows="F5", tuned=False, alpha=ALPHA_FIXED)
    add("C_F4_DIRECT_RIDGE_LONG", "C four-driver direct, long history", "direct", "ridge", F4)
    add("C_F4_RESID_RIDGE_RESTR", "C four-driver baseline-plus-residual, identical rows to B", "resid", "ridge", D4, rows="F5")
    add("C_F4_RESID_RIDGE_LONG", "C four-driver baseline-plus-residual, long history", "resid", "ridge", D4)
    add("A_F5_DIRECT_ENET", "A five-driver direct Elastic Net (nested-tuned)", "direct", "enet", F5, rows="F5")
    add("B_F5_RESID_ENET", "B five-driver residual Elastic Net (nested-tuned)", "resid", "enet", D5, rows="F5")
    if full:
        add("C_F4_DIRECT_ENET_RESTR", "C four-driver direct Elastic Net, identical rows to A", "direct", "enet", F4, rows="F5", expl=True)
        add("C_F4_RESID_ENET_RESTR", "C four-driver residual Elastic Net, identical rows to B", "resid", "enet", D4, rows="F5", expl=True)
        add("C_F4_RESID_ENET_LONG", "C four-driver residual Elastic Net, long history", "resid", "enet", D4, expl=True)
        add("A_F5_DIRECT_XGB", "A five-driver direct XGBoost (v1.3.0 settings, not tuned; not justified at this n)", "direct", "xgb", F5, rows="F5", tuned=False, expl=True)
        add("B_F5_RESID_XGB", "B five-driver residual XGBoost (not tuned; not justified at this n)", "resid", "xgb", D5, rows="F5", tuned=False, expl=True)
        add("B_F5_RESID_RIDGE_NAIVEBASE", "B five-driver residual Ridge on seasonal-naive baseline", "resid", "ridge", D5, rows="F5", base="naive", expl=True)
        add("B_F5_RESID_RIDGE_A10", "B five-driver residual Ridge, alpha=10 fixed", "resid", "ridge", D5, rows="F5", tuned=False, alpha=ALPHA_FIXED, expl=True)
    return C
def run_config(D, t, cfg, h):
    if cfg["family"] == "naive": return dict(pred=float(D.loc[D.month == t, "y_seas_mean"].iloc[0]), resid_pred=None, baseline=None, n_train=None, train_first=None, train_last=None, train_target_mean=None, params="", n_inner_folds=0, inner_mae=None, tuned_default=False)
    return run_origin(D, t, cfg, h)
def test_months(D, h):
    out = []
    for t in [im(i) for i in range(mi("2025-01"), mi("2026-10")+1)]:
        n = int(((D.month.map(mi) <= mi(t)-h-LAG_Y) & D.complete_F5).sum())
        if n >= MIN_TRAIN: out.append(t)
    return out
