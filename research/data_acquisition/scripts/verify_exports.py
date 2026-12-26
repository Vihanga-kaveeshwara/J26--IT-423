"""Cross-check Tea Board monthly export totals against Forbes & Walker (independent broker publication) and the project's earlier dataset."""
import csv, statistics as st
from common import *
tb = {r["month"]: r for r in csv.DictReader(open(PROC / "tea_exports_monthly.csv"))}
fw = {r["month"]: float(r["FW_EXPORT_TOTAL_KG"]) for r in csv.DictReader(open(PROC / "forbes_walker_monthly.csv")) if r["FW_EXPORT_TOTAL_KG"]}
rows = []
for m, r in sorted(tb.items()):
    if m not in fw: continue
    e = float(r["TEA_EXPORT_QTY_KG"]); re_ = float(r["TEA_REEXPORT_QTY_KG"]) if r["TEA_REEXPORT_QTY_KG"] != "" and r["reexport_basis"] == "published_total" else None
    g = e + re_ if re_ is not None else None
    rows.append(dict(month=m, fw_total_kg=fw[m], tb_exports_kg=e, tb_exports_plus_reexports_kg=g,
                     diff_fw_vs_exports_pct=(fw[m] / e - 1) * 100, diff_fw_vs_exp_plus_reexp_pct=((fw[m] / g - 1) * 100) if g else ""))
with open(REPORTS / "export_tea_board_vs_forbes_walker.csv", "w", newline="") as f:
    w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
d1 = [abs(r["diff_fw_vs_exports_pct"]) for r in rows]; d2 = [abs(r["diff_fw_vs_exp_plus_reexp_pct"]) for r in rows if r["diff_fw_vs_exp_plus_reexp_pct"] != ""]
print("overlap months", len(rows), rows[0]["month"], rows[-1]["month"])
print("FW vs TB own-origin exports: mean|%%| %.2f median %.2f max %.2f" % (st.mean(d1), st.median(d1), max(d1)))
print("FW vs TB exports+re-exports: mean|%%| %.3f median %.3f max %.3f n>0.5%%=%d  n>2%%=%d" % (st.mean(d2), st.median(d2), max(d2), sum(x > .5 for x in d2), sum(x > 2 for x in d2)))
bad = [(r["month"], round(r["diff_fw_vs_exp_plus_reexp_pct"], 2)) for r in rows if r["diff_fw_vs_exp_plus_reexp_pct"] != "" and abs(r["diff_fw_vs_exp_plus_reexp_pct"]) > 0.5]
print("months differing >0.5% (FW vs TB exports+reexports):", bad)
