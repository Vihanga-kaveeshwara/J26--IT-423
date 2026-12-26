"""Parse Sri Lanka Tea Board monthly Export / Reexport tables -> processed/tea_exports_monthly.csv
TEA_EXPORT_QTY_KG   = published 'Total Exports (Without RTD)' (Sri Lankan-origin tea, all categories/packaging, excl. RTD litres).
                      If the Tea Board left that row blank (a few months), it is DERIVED as the sum of the published package-level rows
                      (never imputed) and flagged in `target_basis`.
TEA_REEXPORT_QTY_KG = published 'Total Imported Tea ...' row of the Reexport table only (blank when absent; never derived because some months
the Tea Board's Reexport query returns the Export table, e.g. 2022-08).
The package-level leaf sum is always computed as an independent internal consistency check.
The tables are per-month values (category sub-totals add up to the monthly total), not year-to-date cumulatives."""
import csv, json, re
from common import *

TD = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S | re.I)
TR = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
PKG = re.compile(r"^(Bags|Bulk|Packets\b.*)$", re.I)

def num(s):
    s = s.replace(",", "").strip()
    return float(s) if re.fullmatch(r"\d+(?:\.\d+)?", s) else None

def rows_of(h):
    h = h.replace("&gt;", ">").replace("&nbsp;", " ").replace("\\/", "/")
    for tr in TR.findall(h):
        cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip() for c in TD.findall(tr)]
        cells = [c for c in cells if c and not re.fullmatch(r"\d{4}-\d{1,2}", c)]
        yield cells

def parse(h, total_pat):
    leaf, published, grand, subs = 0.0, None, None, []
    for c in rows_of(h):
        if any(x.lower().startswith(("grand total", "total")) for x in c) and not re.match(total_pat, c[0], re.I):
            continue  # grand-total / other total rows (some months carry a stray 'Bulk' cell here)
        if len(c) >= 3 and c[-3].lower() == "sub total": subs.append(num(c[-2]))
        if len(c) >= 3 and num(c[-2]) is not None and num(c[-1]) is not None:
            label = c[-3]
            if PKG.match(label): leaf += num(c[-2])
            elif re.match(total_pat, label, re.I): published = num(c[-2])
            elif label.lower().startswith("grand total"): grand = num(c[-2])
    return leaf, published, grand, subs

rows = []
for f in sorted((RAW / "export/export").glob("*.json")):
    ym = f.stem
    el, ep, eg, es = parse(json.load(open(f))["htmloptions"], r"Total Exports")
    rf = RAW / "export/reexport" / f"{ym}.json"
    rl, rp, _, _ = parse(json.load(open(rf))["htmloptions"], r"Total Imported Tea") if rf.exists() else (None, None, None, [])
    basis = "published_total" if ep is not None else "derived_sum_of_published_package_rows (Tea Board total row blank)"
    rows.append(dict(month=ym, TEA_EXPORT_QTY_KG=ep if ep is not None else round(el, 2), target_basis=basis, export_leaf_sum_kg=round(el, 2),
                     leaf_vs_published_abs_diff_kg=(round(abs(el - ep), 2) if ep is not None else ""),
                     subtotal_sum_kg=(round(sum(x for x in es if x is not None), 2) if len(es) >= 3 and all(x is not None for x in es[:3]) else ""),
                     subtotal_vs_published_abs_diff_kg=(round(abs(sum(es[:3]) - ep), 2) if ep is not None and len(es) >= 3 and all(x is not None for x in es[:3]) else ""),
                     TEA_REEXPORT_QTY_KG=(rp if rp is not None else ""),
                     reexport_basis=("published_total" if rp is not None else "missing_not_derived (Tea Board re-export table empty/absent/duplicated)"),
                     status="REAL_BUT_PARTIALLY_VERIFIED", source=f"Sri Lanka Tea Board > Tea Statistics > Export/Reexport (raw/export/export/{ym}.json)"))
with open(PROC / "tea_exports_monthly.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, list(rows[0])); w.writeheader(); w.writerows(rows)
print("months", len(rows), rows[0]["month"], rows[-1]["month"])
print("derived (blank published total):", [r["month"] for r in rows if r["target_basis"] != "published_total"])
print("leaf vs published diff > 1 kg:", [(r["month"], r["leaf_vs_published_abs_diff_kg"]) for r in rows if r["leaf_vs_published_abs_diff_kg"] != "" and r["leaf_vs_published_abs_diff_kg"] > 1])
print("reexport not published:", [r["month"] for r in rows if r["reexport_basis"] != "published_total"])
print("min/max export:", min(r["TEA_EXPORT_QTY_KG"] for r in rows), max(r["TEA_EXPORT_QTY_KG"] for r in rows))
print("subtotal-sum vs published diff > 1 kg:", [(r["month"], r["subtotal_vs_published_abs_diff_kg"]) for r in rows if r["subtotal_vs_published_abs_diff_kg"] != "" and r["subtotal_vs_published_abs_diff_kg"] > 1])
print("subtotal check unavailable:", [r["month"] for r in rows if r["subtotal_vs_published_abs_diff_kg"] == ""])
