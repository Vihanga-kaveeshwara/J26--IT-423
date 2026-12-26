"""Load the experimental five-driver model and predict. Usage: predict(art, features_dict, baseline_features_dict=None) -> million kg.
Features must be built with scripts/fd_lib.py (tea_features + buyer_features, horizon 12) under the documented availability rules."""
import joblib, numpy as np
def load(path): return joblib.load(path)
def predict(art, f, fb=None):
    x = np.array([[f[k] for k in art["features"]]], float); r = float(art["model"].predict(x)[0])
    if art["family"] == "resid":
        b = float(art["baseline_model"].predict(np.array([[ (fb or f)[k] for k in art["baseline_features"]]], float))[0]); return b + r
    return r
