"""Add Buyer Demand features to the (unchanged) four-driver training candidate -> separate five-driver datasets.
Availability rule (primary, 'asof'): forecast origin o = t-12; buyer month m is usable at o iff every component month in the 6-month window
m-5..m was FIRST RELEASED by Comtrade on/before the last day of month o (per-observation `comtrade_first_released`), all components passed QC,
and m >= o-9 (not stale). Latest such m is used. Sensitivity ('fixed'): latest valid m <= o-LAG (default 6), release dates ignored.
Caveat: values are the latest revision (Comtrade preview exposes no vintages); `any_revised` is recorded."""
import csv, math, sys, json, calendar
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CAND = ROOT.parent/"processed/m1_real_data_training_candidate.csv"
MODE = sys.argv[1] if len(sys.argv) > 1 else "asof"; FIXED = int(sys.argv[2]) if len(sys.argv) > 2 else 6
def mi(m): y, k = map(int, m.split("-")); return y*12+k-1
def im(i): return f"{i//12}-{i%12+1:02d}"
idx = {r["month"]: r for r in csv.DictReader(open(ROOT/"processed/buyer_demand_index.csv"))}
def eom(o): y, m = map(int, o.split("-")); return f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"
def series(b, poison_after=None):
    S = {}
    for m, r in idx.items():
        if r[f"{b}_DIRECT_QTY_KG"] != "":
            dq, tq, av = float(r[f"{b}_DIRECT_QTY_KG"]), float(r[f"{b}_TOTAL_QTY_KG"]), r[f"{b}_first_available"]
            if poison_after and MODE == "asof" and av > poison_after: dq = tq = 1e9
            if poison_after and MODE == "fixed" and mi(m) > mi(poison_after[:7]) : dq = tq = 1e9
            S[m] = (dq, tq, av)
    return S
def feats(b, o, S):
    """o = origin month; returns dict of features and source month (or None)."""
    lim = eom(o)
    for k in range(0, 10):
        m = im(mi(o)-k)
        if MODE == "fixed" and k < FIXED: continue
        win = [im(mi(m)-j) for j in range(6)]
        if not all(w in S for w in win): continue
        if MODE == "asof" and any(S[w][2] > lim for w in win): continue
        d = [S[w][0] for w in win]; t = [S[w][1] for w in win]
        d3, d3p, t3, t3p = sum(d[:3])/3, sum(d[3:])/3, sum(t[:3])/3, sum(t[3:])/3
        assert all(mi(w) <= mi(o) for w in win)
        return dict(m=m, dir_log3=math.log(d3), dir_logchg3=math.log(d3/d3p), tot_log3=math.log(t3), tot_logchg3=math.log(t3/t3p), share3=sum(d[:3])/sum(t[:3]),
                    avail=max(S[w][2] for w in win), stale=k)
    return None
cand = list(csv.DictReader(open(CAND)))
tag = "" if MODE == "asof" else f"_fixedlag{FIXED}"
fails = []; outrows = {"B1": [], "B2": []}
for b in ("B1", "B2"):
    S = series(b)
    for r in cand:
        o = r["origin_month"]; f = feats(b, o, S)
        # leakage poison test: corrupt everything not allowed at origin o; features must be identical
        Sp = series(b, poison_after=eom(o)); fp = feats(b, o, Sp)
        if (f is None) != (fp is None) or (f and any(abs(f[k]-fp[k]) > 1e-12 for k in ("dir_log3","dir_logchg3","tot_log3","tot_logchg3","share3"))): fails.append((b, o))
        row = dict(r)
        for k in ("dir_log3","dir_logchg3","tot_log3","tot_logchg3","share3"): row[f"buyer_{b}_{k}"] = f[k] if f else ""
        row[f"buyer_{b}_source_month"] = f["m"] if f else ""; row[f"buyer_{b}_first_available"] = f["avail"] if f else ""
        row[f"buyer_{b}_staleness_months"] = f["stale"] if f else ""
        rev = idx[f["m"]][f"{b}_any_revised"] if f else ""; row[f"buyer_{b}_any_revised"] = rev
        c4 = r["complete_B"] == "True" and r["complete_C"] == "True"
        row["complete_F4ref"] = c4; row["complete_F5"] = c4 and f is not None
        outrows[b].append(row)
for b in ("B1", "B2"):
    rows = outrows[b]
    with open(ROOT/f"processed/m1_five_driver_dataset_{b}{tag}.csv", "w", newline="", encoding="utf8") as fo:
        w = csv.DictWriter(fo, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    sub = [r for r in rows if r["complete_F5"]]
    with open(ROOT/f"processed/m1_five_driver_common_{b}{tag}.csv", "w", newline="", encoding="utf8") as fo:
        w = csv.DictWriter(fo, fieldnames=list(rows[0])); w.writeheader(); w.writerows(sub)
    print(b, MODE, "rows", len(rows), "five-driver complete", len(sub), (sub[0]["month"], sub[-1]["month"]) if sub else None, "max staleness", max((int(r[f'buyer_{b}_staleness_months']) for r in sub), default=None))
print("poison-test failures:", fails)
json.dump({"mode": MODE, "fixed_lag": FIXED, "poison_test_failures": fails}, open(ROOT/f"reports/buyer_leakage_test_{MODE}{FIXED if MODE=='fixed' else ''}.json", "w"))
