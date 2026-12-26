"""Independent validation of the Buyer Demand pipeline. Writes reports/buyer_demand_validation_results.json and prints a summary."""
import csv, json, glob, math, statistics as st, collections
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; P = ROOT/"processed"
res = {}
# 1. independent re-read of raw JSON (no shared code with process script) vs processed long file
raw = {}
for f in glob.glob(str(ROOT/"raw/un_comtrade/preview_months/*.json")):
    for x in json.load(open(f, encoding="utf8"))["data"]:
        raw[(x["reporterCode"], x["period"], x["partnerCode"])] = x
codes = {"TURKIYE":792,"AZERBAIJAN":31,"CHINA":156,"RUSSIA":643,"UAE":784,"IRAQ":368,"IRAN":364}
mism = n = 0
for r in csv.DictReader(open(ROOT/"processed/country_monthly_imports.csv", encoding="utf8")):
    if r["status"] != "OBSERVED": continue
    x = raw[(codes[r["reporter"]], r["month"].replace("-",""), 0 if r["partner"]=="WORLD" else 144)]
    kg = x["qty"] if x["qtyUnitCode"] == 8 and x["qty"] and x["qty"] > 0 else x["netWgt"]
    n += 1; mism += abs(kg-float(r["quantity_kg"])) > 1e-6 or abs(x["primaryValue"]-float(r["value_usd"])) > 1e-6
res["raw_vs_processed"] = {"records": n, "mismatches": mism}
# 2. phase-1 Turkey file vs new download (same preview API, earlier run)
old = {r["month"]: r for r in csv.DictReader(open(ROOT.parent/"processed/buyer_demand_monthly.csv"))}
new = {(r["reporter"], r["month"], r["partner"]): r for r in csv.DictReader(open(ROOT/"processed/country_monthly_imports.csv", encoding="utf8"))}
d = [m for m, o in old.items() if abs(float(o["TURKIYE_FROM_LK_QTY_KG"]) - float(new[("TURKIYE", m, "SRI_LANKA")]["quantity_kg"])) > 0.5]
res["phase1_turkey_vs_new"] = {"months_compared": len(old), "differences": d}
# 3. direct <= total, 4. index recompute from components
qc = list(csv.DictReader(open(ROOT/"processed/country_monthly_imports_qc.csv", encoding="utf8")))
U = {(x["reporter"], x["month"], x["partner"]): x for x in qc if x["usable"] == "True"}
viol = [(c, m) for (c, m, p), x in U.items() if p == "SRI_LANKA" and (c, m, "WORLD") in U and float(x["quantity_kg"]) > float(U[(c, m, "WORLD")]["quantity_kg"])]
res["direct_gt_total_violations"] = viol
idx = list(csv.DictReader(open(ROOT/"processed/buyer_demand_index.csv")))
bad = 0; cnt = 0
for r in idx:
    for b, mem in (("B1", ["TURKIYE","AZERBAIJAN"]), ("B2", ["TURKIYE","RUSSIA","CHINA"])):
        if r[f"{b}_DIRECT_QTY_KG"]:
            cnt += 1; s = sum(float(U[(c, r["month"], "SRI_LANKA")]["quantity_kg"]) for c in mem)
            bad += abs(s - float(r[f"{b}_DIRECT_QTY_KG"])) > 1e-6
        else:
            bad += all((c, r["month"], p) in U for c in mem for p in ("SRI_LANKA", "WORLD"))
res["index_recompute"] = {"values_checked": cnt, "mismatches": bad}
# 5. HS revision change continuity (importer-reported direct kg, mean of 3 months before/after the change)
chg = []
for c in ("TURKIYE", "CHINA", "AZERBAIJAN", "RUSSIA"):
    ms = sorted(m for (cc, m, p) in U if cc == c and p == "SRI_LANKA")
    for a, b in zip(ms, ms[1:]):
        if U[(c, a, "SRI_LANKA")]["hs_revision"] != U[(c, b, "SRI_LANKA")]["hs_revision"]:
            bef = [float(U[(c, m, "SRI_LANKA")]["quantity_kg"]) for m in ms if m <= a][-3:]; aft = [float(U[(c, m, "SRI_LANKA")]["quantity_kg"]) for m in ms if m >= b][:3]
            chg.append({"reporter": c, "from": U[(c, a, "SRI_LANKA")]["hs_revision"], "to": U[(c, b, "SRI_LANKA")]["hs_revision"], "at": b, "mean3_before_kg": round(sum(bef)/3), "mean3_after_kg": round(sum(aft)/3)})
res["hs_revision_changes"] = chg
# 6. mirror (Sri Lanka's reported exports) annual ratio, importer-reported / mirror
mir = {}
for f in glob.glob(str(ROOT/"raw/un_comtrade/mirror_annual/*.json")):
    y = Path(f).stem
    for x in json.load(open(f))["data"]: mir[(int(y), x["partnerCode"])] = (x["netWgt"] or x["qty"])
ratio = {}
for c, code in codes.items():
    for y in range(2014, 2026):
        q = [float(x["quantity_kg"]) for x in qc if x["reporter"] == c and x["partner"] == "SRI_LANKA" and x["status"] == "OBSERVED" and x["month"].startswith(str(y))]
        if len(q) == 12 and (y, code) in mir: ratio[f"{c}_{y}"] = round(sum(q)/mir[(y, code)], 3)
res["importer_reported_over_mirror_annual"] = ratio
# 7. publication lags (firstReleased - end of reference month), usable observations only
lags = collections.defaultdict(list)
import datetime as dt
for x in qc:
    if x["usable"] == "True" and x["partner"] == "SRI_LANKA":
        y, m = map(int, x["month"].split("-")); e = dt.date(y + (m == 12), m % 12 + 1, 1)
        lags[x["reporter"]].append((dt.date.fromisoformat(x["comtrade_first_released"][:10]) - e).days/30.4)
res["first_release_lag_months"] = {c: {"n": len(v), "median": round(st.median(v), 1), "p90": round(sorted(v)[int(.9*len(v))], 1), "max": round(max(v), 1)} for c, v in lags.items()}
res["share_revised_after_first_release"] = {c: round(sum(1 for x in qc if x["reporter"] == c and x["usable"] == "True" and x["partner"] == "SRI_LANKA" and x["comtrade_last_released"][:10] > x["comtrade_first_released"][:10]) / max(1, len(lags[c])), 2) for c in lags}
# 8. descriptive correlation of buyer features with target (in-sample, NOT evidence of predictive value)
def corr(a, b):
    n = len(a); ma, mb = sum(a)/n, sum(b)/n
    return sum((x-ma)*(y-mb) for x, y in zip(a, b)) / math.sqrt(sum((x-ma)**2 for x in a)*sum((y-mb)**2 for y in b))
cor = {}
for b in ("B1", "B2"):
    rows = [r for r in csv.DictReader(open(P/f"m1_five_driver_common_{b}.csv"))]
    if len(rows) > 5:
        cor[b] = {"n": len(rows), **{k: round(corr([float(r[f"buyer_{b}_{k}"]) for r in rows], [float(r["target_y_mn_kg"]) for r in rows]), 2) for k in ("dir_log3","dir_logchg3","tot_log3","tot_logchg3","share3")}}
res["descriptive_corr_with_target_asof_common_rows"] = cor
json.dump(res, open(ROOT/"reports/buyer_demand_validation_results.json", "w"), indent=1)
print(json.dumps(res, indent=1)[:6000])
