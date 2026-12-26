"""Leakage tests for the long-history experiment: (1) corrupt every target/feature after the training cutoff (except the test row's own features) with 1e9 and require identical predictions;
(2) negative control: admit rows up to origin (target-12) and corrupt them -> predictions must change; (3) static scan for forbidden splitting/selection calls."""
import warnings; warnings.filterwarnings("ignore")
from lh_common import *
src = open(Path(__file__).with_name("02_run_long_history.py")).read().split("rows = []\nfor t in TEST_MONTHS:")[0]
exec(src)
BIG = 1e9; res = {}; FEATCOLS = lambda df: [c for c in df.columns if c not in ("month", "origin_month") and pd.api.types.is_float_dtype(df[c])]
def corrupt(df, t, lag, keep_test=True):
    d = df.copy(); late = d.month.map(mi) > mi(t)-H-lag
    if keep_test: late &= d.month != t
    for c in FEATCOLS(d): d.loc[late, c] = BIG
    return d
names = [n for n in S if S[n]["kind"] != "naive"]; maxdiff = {n: 0.0 for n in names}; neg_changed = {n: 0 for n in names}; ncheck = 0
orig = dict(DATA)
for t in TEST_MONTHS:
    base = {n: run_one(n, t)[0] for n in names}
    DATA.update({k: (corrupt(v[0], t, 3 if k != "lag6" else 6), None) for k, v in orig.items()})
    for k in DATA: DATA[k] = (DATA[k][0], DATA[k][0].set_index("month", drop=False))
    cor = {n: run_one(n, t)[0] for n in names}
    for n in names: maxdiff[n] = max(maxdiff[n], abs(base[n]-cor[n]))
    # negative control: rows with month in (t-15, t-12] are wrongly admitted AND corrupted -> predictions of full-history Ridge models must move
    for n in names:
        sp = S[n]
        if sp["kind"] != "ridge" or sp["window"] is not None or sp["data"] == "lag6": continue
        d = orig[sp["data"]][0].copy(); wrong = (d.month.map(mi) > mi(t)-H-Y_LAG) & (d.month.map(mi) <= mi(t)-H)
        for c in FEATCOLS(d): d.loc[wrong, c] = BIG
        tr = complete(d[d.month.map(mi) <= mi(t)-H], sp["feats"]); row = orig[sp["data"]][1].loc[t]
        neg_changed[n] += int(abs(ridge_fit_predict(tr, row, sp["feats"], sp["alpha"])-base[n]) > 1e-6)
    DATA.update(orig); ncheck += 1
res["origins_checked"] = ncheck; res["max_abs_prediction_difference_after_corrupting_all_post_cutoff_data"] = maxdiff; res["overall_max_diff"] = max(maxdiff.values())
res["negative_control_origins_where_prediction_changed"] = neg_changed
res["PASS_corruption"] = res["overall_max_diff"] == 0.0
res["negative_control_models"] = [k for k, v in neg_changed.items() if S[k]["kind"] == "ridge" and S[k]["window"] is None and S[k]["data"] != "lag6"]
res["PASS_negative_control"] = all(neg_changed[k] == 22 for k in res["negative_control_models"])
# static scan
bad = ["train_test_split", "KFold", "shuffle", "cross_val", "GridSearch", "RandomizedSearch", "SelectKB", "RFE", "LassoCV", "RidgeCV", "fillna(0", "interpolate", "SimpleImputer"]
scan = {}
for f in Path(__file__).parent.glob("0[12]_*.py"):
    s = f.read_text(); scan[f.name] = [b for b in bad if b in s]
res["static_scan_forbidden_calls_found"] = scan
# chronology assertion over all runs: training rows <= t-15 already asserted inside run_one; confirm from saved predictions
P = pd.read_csv(LH/"predictions.csv"); P = P[P.train_last.notna()]; ok = True
for r in P.itertuples():
    lag = 6 if r.model.startswith("LAG6") else 3
    ok &= mi(r.train_last) <= mi(r.target_month)-H-lag
res["PASS_saved_train_last_month_within_cutoff_all_predictions"] = bool(ok); res["n_predictions_checked"] = int(len(P))
(LH/"leakage_test_results.json").write_text(json.dumps(res, indent=1, default=float)); print(json.dumps(res, indent=1, default=float))
