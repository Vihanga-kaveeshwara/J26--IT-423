"""Build processed/country_monthly_imports.csv (long), direct_sri_lanka_demand.csv, total_market_demand.csv from cached Comtrade previews
and getDA availability. No imputation: a month without a Comtrade row is labelled, never zero-filled.
status: OBSERVED | NO_ROW_DATASET_PRESENT (Comtrade dataset exists for reporter-month but no row for this partner) | DATASET_NOT_PUBLISHED.
quantity_kg: Comtrade `qty` when unit is kg (code 8) and > 0, else net weight (`netWgt`); basis column records which."""
import json, csv, glob
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
NAMES = {792:"TURKIYE",368:"IRAQ",364:"IRAN",643:"RUSSIA",784:"UAE",31:"AZERBAIJAN",156:"CHINA"}
PART = {0:"WORLD",144:"SRI_LANKA"}
months = [f"{y}-{m:02d}" for y in range(2014,2027) for m in range(1,13) if (y,m)<=(2026,10)]
av = {(r["reporter"], r["month"]): r for r in csv.DictReader(open(ROOT/"processed/buyer_demand_availability.csv", encoding="utf8"))}
obs = {}
for f in glob.glob(str(ROOT/"raw/un_comtrade/preview_months/*.json")):
    d = json.load(open(f, encoding="utf8"))
    for x in d["data"]:
        m = f"{x['period'][:4]}-{x['period'][4:]}"
        q, nw = x["qty"], x["netWgt"]
        if x["qtyUnitCode"] == 8 and q and q > 0: kg, basis = q, "qty_kg"
        elif nw and nw > 0: kg, basis = nw, "netWgt"
        else: kg, basis = None, "none"
        obs[(NAMES[x["reporterCode"]], m, PART[x["partnerCode"]])] = dict(kg=kg, basis=basis, usd=x["primaryValue"], cls=x["classificationCode"], est=x["isQtyEstimated"] or x["isNetWgtEstimated"])
rows = []
for c in NAMES.values():
    for m in months:
        a = av.get((c, m)); pub = a and a["comtrade_dataset_available"] == "True"
        for p in ("WORLD", "SRI_LANKA"):
            o = obs.get((c, m, p))
            if o: st = "OBSERVED" if o["kg"] else "ROW_WITHOUT_QUANTITY"
            else: st = "NO_ROW_DATASET_PRESENT" if pub else "DATASET_NOT_PUBLISHED"
            rows.append([c, m, p, "OBSERVED_COMTRADE_PREVIEW" if o else "UNAVAILABLE", st, o and o["kg"], o and o["usd"], o and o["basis"], (o and o["cls"]) or (a and a["classification"]) or "", o and o["est"],
                         a["first_released"] if pub else "", a["last_released"] if pub else ""])
with open(ROOT/"processed/country_monthly_imports.csv", "w", newline="", encoding="utf8") as f:
    w = csv.writer(f); w.writerow(["reporter","month","partner","provenance","status","quantity_kg","value_usd","quantity_basis","hs_revision","qty_is_estimated","comtrade_first_released","comtrade_last_released"]); w.writerows(rows)
for part, fn in (("SRI_LANKA","direct_sri_lanka_demand.csv"), ("WORLD","total_market_demand.csv")):
    with open(ROOT/"processed"/fn, "w", newline="", encoding="utf8") as f:
        w = csv.writer(f); w.writerow(["month"]+[f"{c}_{k}" for c in NAMES.values() for k in ("QTY_KG","VALUE_USD")])
        for m in months:
            line = [m]
            for c in NAMES.values():
                o = obs.get((c, m, part)); line += [o["kg"] if o and o["kg"] else "", o["usd"] if o and o["kg"] else ""]
            w.writerow(line)
print(len(rows), "rows;", len(obs), "observed partner-month records")
