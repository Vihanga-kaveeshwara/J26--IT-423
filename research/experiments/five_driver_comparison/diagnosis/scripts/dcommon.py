"""Shared helpers for the READ-ONLY diagnosis. Nothing here fits a forecasting model or writes outside diagnosis/."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
DIAG = Path(__file__).resolve().parents[1]
EXPDIR = DIAG.parent
sys.path.insert(0, str(EXPDIR/"scripts"))
from common import (FOUR, FIVE_COMMON, FIVE_FULL, ACQ, BD, BASE, FX, ONI, RAIN, PRICE, BUY_DIR, BUY_TOT, F4, F5_DIRECT, F5_FULL,
                    mi, im, load, train_rows_for, H, Y_LAG, TARGET)
OUT = DIAG; (DIAG/"charts").mkdir(exist_ok=True); (DIAG/"csv").mkdir(exist_ok=True)
PRIMARY = "primary_B1_asof_common54"
def preds():
    p = pd.read_csv(EXPDIR/"predictions.csv"); return p[p.dataset == PRIMARY]
def wide(col="predicted"):
    p = preds(); w = p.pivot(index="target_month", columns="model", values=col); return w
def actual():
    p = preds(); return p[p.model == "NAIVE_SEASONAL"].set_index("target_month")["actual"]
def common54(): return load(FIVE_COMMON)
def cand154(): return load(FOUR)
def merged(): return pd.read_csv(ACQ/"processed/m1_real_data_merged.csv")
def _k(o):
    if isinstance(o, dict): return {(" | ".join(map(str, k)) if isinstance(k, tuple) else str(k)): _k(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [_k(v) for v in o]
    return o
def save_json(o, name):
    (DIAG/name).write_text(json.dumps(_k(o), indent=2, default=float))
def season(m):
    k = int(m[-2:]); return {12:"NE monsoon (Dec-Feb)",1:"NE monsoon (Dec-Feb)",2:"NE monsoon (Dec-Feb)",3:"1st inter-monsoon (Mar-Apr)",4:"1st inter-monsoon (Mar-Apr)",
            5:"SW monsoon (May-Sep)",6:"SW monsoon (May-Sep)",7:"SW monsoon (May-Sep)",8:"SW monsoon (May-Sep)",9:"SW monsoon (May-Sep)",10:"2nd inter-monsoon (Oct-Nov)",11:"2nd inter-monsoon (Oct-Nov)"}[k]
def neff(x, y=None):
    """Bartlett-style effective sample size for the correlation of two autocorrelated series."""
    def r1(a):
        a = np.asarray(a, float); a = a - a.mean(); return float((a[1:]*a[:-1]).sum()/(a*a).sum()) if len(a) > 3 else 0.0
    n = len(x); rx = r1(x); ry = r1(y) if y is not None else rx
    return max(3.0, n*(1-rx*ry)/(1+rx*ry))
def corr_row(x, y):
    from scipy import stats
    x = np.asarray(x, float); y = np.asarray(y, float); k = ~(np.isnan(x)|np.isnan(y)); x, y = x[k], y[k]
    if len(x) < 8 or x.std() == 0 or y.std() == 0: return dict(n=len(x), pearson=np.nan, spearman=np.nan, n_eff=np.nan, p_neff=np.nan)
    r = stats.pearsonr(x, y)[0]; s = stats.spearmanr(x, y)[0]; ne = neff(x, y)
    t = r*np.sqrt((ne-2)/max(1e-9, 1-r*r)); p = 2*stats.t.sf(abs(t), ne-2)
    return dict(n=int(len(x)), pearson=r, spearman=s, n_eff=ne, p_neff=p)
