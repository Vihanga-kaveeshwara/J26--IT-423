"""Shared definitions for the five-driver vs four-driver experiment (no production code is imported or modified)."""
import calendar, hashlib
from pathlib import Path
import numpy as np, pandas as pd
EXP = Path(__file__).resolve().parents[1]
RES = EXP.parents[1]/"research" if False else EXP.parents[1]          # .../research
ACQ = RES/"data_acquisition"; BD = ACQ/"buyer_demand"
FIVE_FULL = BD/"processed/m1_five_driver_dataset_B1.csv"
FIVE_COMMON = BD/"processed/m1_five_driver_common_B1.csv"
FIVE_FULL_L6 = BD/"processed/m1_five_driver_dataset_B1_fixedlag6.csv"
FIVE_COMMON_L6 = BD/"processed/m1_five_driver_common_B1_fixedlag6.csv"
FOUR = ACQ/"processed/m1_real_data_training_candidate.csv"
H = 12            # direct forecast horizon (months): origin = target month - 12 (project convention)
Y_LAG = 3         # assumed Tea Board publication lag (months), from the data-acquisition audit
TARGET = "target_y_mn_kg"
BASE = ["y_m15","y_m16","y_m17","y_roll3_mean","y_seas_mean","y_seas_n_terms","cal_sin","cal_cos"]
FX = ["fx_logchg_3m","fx_logchg_12m"]; ONI = ["oni_latest","oni_chg_3m"]; RAIN = ["rain_latest","rain_3m_mean"]; PRICE = ["price_usd_latest","price_usd_logchg_3m"]
BUY_DIR = ["buyer_B1_dir_log3","buyer_B1_dir_logchg3"]; BUY_TOT = ["buyer_B1_tot_log3","buyer_B1_tot_logchg3"]
F4 = BASE+FX+ONI+RAIN+PRICE
F5_DIRECT = F4+BUY_DIR             # PRIMARY five-driver configuration (pre-specified)
F5_FULL = F4+BUY_DIR+BUY_TOT       # exploratory
MIN_TRAIN = 20                     # pre-specified minimum training rows per refit
def mi(m): y, k = map(int, m.split("-")); return y*12+k-1
def im(i): return f"{i//12}-{i%12+1:02d}"
def eom(o): y, m = map(int, o.split("-")); return f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p): return pd.read_csv(p, keep_default_na=False, na_values=[""])
def train_rows_for(df, t):
    """Rows usable for training when predicting target month t: their TARGETS must have been published by the origin of t,
    i.e. month <= t - H - Y_LAG (strictly chronological, no overlap with t)."""
    return df[df["month"].map(mi) <= mi(t)-H-Y_LAG]

# ---------------- models (all preprocessing fitted on training rows only, inside the pipeline) ----------------
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
XGB_PARAMS = dict(n_estimators=160, max_depth=2, learning_rate=0.05, subsample=0.9, colsample_bytree=0.9, objective="reg:squarederror", random_state=42, n_jobs=1)  # = v1.3.0 XGBoost settings
RIDGE_ALPHA = 10.0   # fixed a priori (not tuned); alphas 1 and 30 are reported only as exploratory sensitivity
# name -> (tier, algorithm, feature list or None for naive)
MODELS = {
    "NAIVE_SEASONAL":   ("primary", "naive", "y_seas_mean"),
    "NAIVE_PERSIST":    ("exploratory", "naive", "y_m15"),
    "RIDGE_BASE":       ("exploratory", "ridge", BASE),
    "RIDGE_F4":         ("primary", "ridge", F4),
    "RIDGE_F5":         ("primary", "ridge", F5_DIRECT),
    "RIDGE_F5_FULL":    ("exploratory", "ridge", F5_FULL),
    "RIDGE_F4_a1":      ("exploratory", "ridge1", F4), "RIDGE_F5_a1": ("exploratory", "ridge1", F5_DIRECT),
    "RIDGE_F4_a30":     ("exploratory", "ridge30", F4), "RIDGE_F5_a30": ("exploratory", "ridge30", F5_DIRECT),
    "XGB_F4":           ("exploratory", "xgb", F4), "XGB_F5": ("exploratory", "xgb", F5_DIRECT),
}
def fit_predict(name, train, test_row):
    tier, algo, feats = MODELS[name]
    if algo == "naive": return float(test_row[feats]), None
    X, y = train[feats].to_numpy(float), train[TARGET].to_numpy(float)
    assert not np.isnan(X).any() and not np.isnan(y).any()
    if algo.startswith("ridge"):
        a = {"ridge": RIDGE_ALPHA, "ridge1": 1.0, "ridge30": 30.0}[algo]
        m = Pipeline([("sc", StandardScaler()), ("r", Ridge(alpha=a))]).fit(X, y)
        coef = np.r_[m.named_steps["r"].coef_, m.named_steps["r"].intercept_, m.named_steps["sc"].mean_, m.named_steps["sc"].scale_]
    else:
        from xgboost import XGBRegressor
        m = XGBRegressor(**XGB_PARAMS).fit(X, y); coef = None
    return float(m.predict(test_row[feats].to_numpy(float).reshape(1, -1))[0]), coef
