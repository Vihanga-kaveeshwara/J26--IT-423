"""Shared definitions for the long-history vs restricted-history experiment. Imports (read-only) the previous experiment's common.py
for paths and feature lists; nothing from production is imported or modified."""
import sys, json, hashlib
from pathlib import Path
import numpy as np, pandas as pd
LH = Path(__file__).resolve().parents[1]; EXPDIR = LH.parent
sys.path.insert(0, str(EXPDIR/"scripts"))
import common as C
from common import BASE, FX, ONI, RAIN, PRICE, BUY_DIR, F4, F5_DIRECT, TARGET, mi, im, H, Y_LAG, FOUR, FIVE_COMMON
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
ALPHA = 10.0
FOUR_L6 = C.ACQ/"processed/m1_real_data_training_candidate_ylag6.csv"
TEST_MONTHS = [im(i) for i in range(mi("2025-01"), mi("2026-10")+1)]
FOLDS = {"F1_2025H1": ("2025-01", "2025-06"), "F2_2025H2": ("2025-07", "2025-12"), "F3_2026H1": ("2026-01", "2026-06"), "F4_2026Jul-Oct": ("2026-07", "2026-10")}
def fold_of(t):
    for k, (a, b) in FOLDS.items():
        if a <= t <= b: return k
    return "EXT"
def admissible(df, t, lag=Y_LAG):
    """rows whose target had been published at origin t-12: month <= t-12-lag"""
    return df[df["month"].map(mi) <= mi(t)-H-lag]
def complete(df, feats): return df.dropna(subset=feats+[TARGET])
def ridge_fit_predict(train, test_row, feats, alpha=ALPHA):
    X = train[feats].to_numpy(float); y = train[TARGET].to_numpy(float); assert not np.isnan(X).any() and not np.isnan(y).any()
    m = Pipeline([("sc", StandardScaler()), ("r", Ridge(alpha=alpha))]).fit(X, y)
    return float(m.predict(test_row[feats].to_numpy(float).reshape(1, -1))[0])
def resid_fit_predict(train, test_row, feats, alpha=ALPHA, base="y_seas_mean"):
    """baseline-plus-residual: Ridge on (y - seasonal-naive baseline); baseline of each training row uses only targets published at that row's own origin"""
    X = train[feats].to_numpy(float); r = (train[TARGET]-train[base]).to_numpy(float); assert not np.isnan(X).any() and not np.isnan(r).any()
    m = Pipeline([("sc", StandardScaler()), ("r", Ridge(alpha=alpha))]).fit(X, r)
    return float(test_row[base]+m.predict(test_row[feats].to_numpy(float).reshape(1, -1))[0])
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p): return pd.read_csv(p, keep_default_na=False, na_values=[""])
def metrics(a, p):
    a = np.asarray(a, float); p = np.asarray(p, float); e = p-a; ss = ((a-a.mean())**2).sum()
    return dict(n=int(len(a)), MAE=float(np.abs(e).mean()), RMSE=float(np.sqrt((e**2).mean())), MAPE_pct=float((np.abs(e)/np.abs(a)).mean()*100), sMAPE_pct=float((2*np.abs(e)/(np.abs(a)+np.abs(p))).mean()*100), bias=float(e.mean()), R2=float(1-(e**2).sum()/ss) if len(a) > 2 and ss > 0 else None)
