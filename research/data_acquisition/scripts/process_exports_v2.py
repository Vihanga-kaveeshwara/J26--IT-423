"""Corrected/extended Tea Board parse (does NOT overwrite processed/tea_exports_monthly.csv): 2011-08..2026-10 -> processed/tea_exports_v2_2011_2026.csv
Adds: TB grand total (exports + re-exports, excl. RTD), re-export total incl. older label variant ('Total Exports (Without RTD)' in the Reexport table),
duplicate detection (Reexport query returning the Export table), and the identity check |exports + reexports - grand|."""
import csv, glob
from common import *
from tb_parse import *
files = {}
for f in glob.glob(str(RAW / "export_pre2014/*.json")): files[f.replace("\\", "/").split("/")[-1][:-5]] = ("export_pre2014", f)
for f in glob.glob(str(RAW / "export/export/*.json")): files[f.replace("\\", "/").split("/")[-1][:-5]] = ("export/export", f)
rows = []
for ym in sorted(files):
    e = parse(load(files[ym][1])); rf = RAW / "export/reexport" / f"{ym}.json"
    r = parse(load(rf)) if rf.exists() else None
    reexp, rbasis = None, "not_downloaded_pre2014" if r is None else ""
    if r is not None:
        if r["total"] is None: rbasis = "total row blank/absent"
        elif e["total"] is not None and abs(r["total"] - e["total"]) < 0.01 and r["total_label"] and r["total_label"].startswith("Total Exports") and abs((r["grand"] or 0) - (e["grand"] or 0)) < 0.01: rbasis = "duplicate_of_export_table (Tea Board returned Export table)"
        else: reexp, rbasis = r["total"], "published_total"
    total, basis = e["total"], "published_total"
    if total is None:
        total, basis = round(e["leaf"], 2), "derived_sum_of_published_package_rows (Tea Board total row blank)"
    ident = abs(total + reexp - e["grand"]) if (reexp is not None and e["grand"] is not None) else None
    rows.append(dict(month=ym, TEA_EXPORT_QTY_KG=total, target_basis=basis, TB_GRAND_TOTAL_KG=e["grand"] if e["grand"] is not None else "", TEA_REEXPORT_QTY_KG=reexp if reexp is not None else "",
                     reexport_basis=rbasis, identity_abs_diff_kg=round(ident, 2) if ident is not None else "", source_file=("raw/" + files[ym][0] + "/" + ym + ".json")))
with open(PROC / "tea_exports_v2_2011_2026.csv", "w", newline="") as f:
    w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
old = {r["month"]: r for r in csv.DictReader(open(PROC / "tea_exports_monthly.csv"))}
diff = [(r["month"], r["TEA_EXPORT_QTY_KG"], old[r["month"]]["TEA_EXPORT_QTY_KG"]) for r in rows if r["month"] in old and abs(float(r["TEA_EXPORT_QTY_KG"]) - float(old[r["month"]]["TEA_EXPORT_QTY_KG"])) > 0.01]
print("rows", len(rows), rows[0]["month"], rows[-1]["month"], "| target differences vs v1 file (2014+):", diff)
print("derived:", [r["month"] for r in rows if r["target_basis"] != "published_total"])
print("grand missing:", [r["month"] for r in rows if r["TB_GRAND_TOTAL_KG"] == ""])
print("reexport basis counts:", {k: sum(r["reexport_basis"] == k for r in rows) for k in {r["reexport_basis"] for r in rows}})
bad = [(r["month"], r["identity_abs_diff_kg"]) for r in rows if r["identity_abs_diff_kg"] != "" and r["identity_abs_diff_kg"] > 1]
print("identity |exports+reexports-grand|>1kg:", bad, "| checked:", sum(r["identity_abs_diff_kg"] != "" for r in rows))
