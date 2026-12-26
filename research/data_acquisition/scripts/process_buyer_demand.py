"""UN Comtrade (public preview) HS 0902 monthly imports -> processed/buyer_demand_monthly.csv (wide, per importer) and buyer_demand_coverage.csv.
 *_FROM_LK_*  = imports reported by the importer with Sri Lanka as partner (DIRECT trade with Sri Lanka)
 *_WORLD_*    = imports from all origins (overall market demand). The two are never summed or mixed.
Only months actually returned by the API are filled; a month with an empty response is kept as 'no_data' (not zero)."""
import csv, json, collections
from common import *
cache = RAW / "buyer_demand/comtrade_cache.jsonl"
recs = [json.loads(l) for l in open(cache)] if cache.exists() else []
ISO = {792: "TURKIYE", 156: "CHINA", 31: "AZERBAIJAN", 643: "RUSSIA", 784: "UAE"}
cell, cov = {}, collections.defaultdict(lambda: collections.Counter())
for r in recs:
    ym = r["period"][:4] + "-" + r["period"][4:]; key = ISO.get(r["reporter"], str(r["reporter"])); kind = "FROM_LK" if r["partner"] == 144 else "WORLD"
    if r["http"] != 200: cov[(key, kind)]["http_error"] += 1; continue
    d = r["data"] or []
    if not d: cell[(ym, f"{key}_{kind}_QTY_KG")] = ""; cov[(key, kind)]["no_data"] += 1; continue
    x = d[0]
    q = x.get("netWgt") or x.get("qty") or 0
    cell[(ym, f"{key}_{kind}_QTY_KG")] = q if x.get("qtyUnitAbbr") in ("kg", None) or x.get("netWgt") else ""
    cell[(ym, f"{key}_{kind}_VALUE_USD")] = x.get("primaryValue", "")
    cov[(key, kind)]["data"] += 1
cols = sorted({c for _, c in cell}); months = sorted({m for m, _ in cell})
with open(PROC / "buyer_demand_monthly.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["month"] + cols)
    for m in months: w.writerow([m] + [cell.get((m, c), "") for c in cols])
with open(PROC / "buyer_demand_coverage.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["importer", "measure", "months_with_data", "months_no_data", "http_errors", "months_requested_total"])
    for (k, kind), c in sorted(cov.items()): w.writerow([k, kind, c["data"], c["no_data"], c["http_error"], sum(c.values())])
print(len(recs), "cached responses;", {k: dict(v) for k, v in cov.items()})
