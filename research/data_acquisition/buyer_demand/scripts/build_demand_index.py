"""Quality control + fixed-basket Buyer Demand indices. No imputation, no zero-fill, no invented weights.
QC exclusions (quantity is excluded, original rows kept in country_monthly_imports.csv):
  AZERBAIJAN 2015-01..2018-12 : implied unit value 14..226 USD/kg in 45 of 48 months (physically impossible for tea) -> quantity unreliable (block excluded).
  TURKIYE   2014-01..2015-12 : Turkish-reported imports from Sri Lanka are 5-7 % of Sri Lanka's own reported exports (mirror, annual) vs 29-55 % from 2016 -> under-capture break.
Baskets (fixed membership, summed kg => volume weights by construction; month valid only if EVERY member is usable):
  B1 = TURKIYE + AZERBAIJAN ; B2 = TURKIYE + RUSSIA + CHINA.
Index series: DIRECT_QTY_KG (sum of imports from Sri Lanka), TOTAL_QTY_KG (sum of imports from all origins), DIRECT_VALUE_USD, DIRECT_SHARE = DIRECT/TOTAL."""
import csv, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
rows = list(csv.DictReader(open(ROOT/"processed/country_monthly_imports.csv", encoding="utf8")))
EXCL = {"AZERBAIJAN": ("2015-01","2018-12","implied unit value 14-226 USD/kg; quantity unit/reporting problem"),
        "TURKIYE": ("2014-01","2015-12","reported direct imports 5-7% of Sri Lanka's mirror exports (29-55% from 2016); under-capture break")}
UV_LO, UV_HI = 1.0, 12.0
qc = []
for x in rows:
    ok = x["status"] == "OBSERVED"; reason = ""
    if ok:
        q, v = float(x["quantity_kg"]), float(x["value_usd"]); uv = v/q
        if not (UV_LO <= uv <= UV_HI): ok, reason = False, f"unit value {uv:.2f} USD/kg outside [{UV_LO},{UV_HI}]"
        e = EXCL.get(x["reporter"])
        if ok and e and e[0] <= x["month"] <= e[1]: ok, reason = False, e[2]
    else: reason = x["status"]
    qc.append(dict(x, usable=ok, qc_reason=reason))
with open(ROOT/"processed/country_monthly_imports_qc.csv", "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=list(qc[0])); w.writeheader(); w.writerows(qc)
D = {(x["reporter"], x["month"], x["partner"]): x for x in qc if x["usable"]}
months = sorted({x["month"] for x in rows})
BASK = {"B1": ["TURKIYE","AZERBAIJAN"], "B2": ["TURKIYE","RUSSIA","CHINA"]}
out, prov = [], []
for m in months:
    rec = {"month": m}
    for b, mem in BASK.items():
        ok = all((c, m, p) in D for c in mem for p in ("SRI_LANKA","WORLD"))
        if ok:
            dq = sum(float(D[(c,m,"SRI_LANKA")]["quantity_kg"]) for c in mem); tq = sum(float(D[(c,m,"WORLD")]["quantity_kg"]) for c in mem)
            dv = sum(float(D[(c,m,"SRI_LANKA")]["value_usd"]) for c in mem)
            avail = max(max(D[(c,m,p)]["comtrade_first_released"] for p in ("SRI_LANKA","WORLD")) for c in mem)[:10]
            revised = any(D[(c,m,p)]["comtrade_last_released"][:10] > D[(c,m,p)]["comtrade_first_released"][:10] for c in mem for p in ("SRI_LANKA","WORLD"))
            rec.update({f"{b}_DIRECT_QTY_KG": dq, f"{b}_TOTAL_QTY_KG": tq, f"{b}_DIRECT_VALUE_USD": dv, f"{b}_DIRECT_SHARE": dq/tq, f"{b}_first_available": avail, f"{b}_any_revised": revised})
            prov.append([b, m, "DERIVED", "+".join(mem), "sum of importer-reported HS0902 quantities (kg), partner=Sri Lanka (DIRECT) / World (TOTAL); DIRECT_SHARE=DIRECT/TOTAL", "|".join(f"{c}:{D[(c,m,'SRI_LANKA')]['hs_revision']}" for c in mem), avail, revised])
        else:
            rec.update({f"{b}_DIRECT_QTY_KG":"", f"{b}_TOTAL_QTY_KG":"", f"{b}_DIRECT_VALUE_USD":"", f"{b}_DIRECT_SHARE":"", f"{b}_first_available":"", f"{b}_any_revised":""})
    out.append(rec)
with open(ROOT/"processed/buyer_demand_index.csv", "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
with open(ROOT/"processed/buyer_demand_index_provenance.csv", "w", newline="", encoding="utf8") as f:
    w = csv.writer(f); w.writerow(["basket","month","provenance_class","members","formula","hs_revision_by_member","first_available_date_max_over_members","any_component_revised_after_first_release"]); w.writerows(prov)
for b in BASK: print(b, BASK[b], "valid months:", sum(1 for r in out if r[f"{b}_DIRECT_QTY_KG"] != ""), [r["month"] for r in out if r[f"{b}_DIRECT_QTY_KG"] != ""][::40])
