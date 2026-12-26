"""Automated validation of the processed datasets -> reports/validation_results.json (+ console summary). Exit code 1 if a HARD check fails."""
import csv, json, math, statistics as st, sys
from common import *

def load(name): return list(csv.DictReader(open(PROC / name, encoding="utf-8")))
def fl(x): return float(x) if x not in ("", None) else None
res, hard_fail = {}, []

merged = load("m1_real_data_merged.csv"); months = [r["month"] for r in merged]
exp = []
y, m = 2014, 1
while (y, m) <= (2026, 10): exp.append(f"{y}-{m:02d}"); m += 1; y, m = (y + 1, 1) if m == 13 else (y, m)
res["continuity"] = dict(rows=len(months), expected=len(exp), missing_months=sorted(set(exp) - set(months)), duplicate_months=sorted({x for x in months if months.count(x) > 1}))
if res["continuity"]["missing_months"] or res["continuity"]["duplicate_months"] or len(months) != 154: hard_fail.append("month continuity")

res["columns"] = {}
for c in [c for c in merged[0] if c != "month"]:
    v = [fl(r[c]) for r in merged]; ok = [x for x in v if x is not None]
    med = st.median(ok); mad = st.median(abs(x - med) for x in ok) or 1e-9
    out = [(r["month"], fl(r[c])) for r in merged if fl(r[c]) is not None and abs(0.6745 * (fl(r[c]) - med) / mad) > 4]
    res["columns"][c] = dict(n=len(ok), missing=len(v) - len(ok), first=next(r["month"] for r in merged if r[c] != ""), last=[r["month"] for r in merged if r[c] != ""][-1],
                             min=min(ok), max=max(ok), mean=round(st.mean(ok), 4), negatives=sum(x < 0 for x in ok), zeros=sum(x == 0 for x in ok), n_robust_outliers=len(out), robust_outliers=out[:12])
    if c in ("TEA_EXPORT_QTY_KG", "USD_LKR", "RAINFALL_MM", "TEA_AUCTION_PRICE_USD", "TEA_AUCTION_PRICE_LKR_FW", "TEA_PRICE_SUBDISTRICT_MEAN_LKR") and res["columns"][c]["negatives"]: hard_fail.append(f"negative {c}")
    if c == "TEA_EXPORT_QTY_KG" and res["columns"][c]["missing"]: hard_fail.append("target missing values")

# target authenticity / definition
tea = load("tea_exports_monthly.csv")
res["target"] = dict(n=len(tea), basis_counts={k: sum(r["target_basis"] == k for r in tea) for k in {r["target_basis"] for r in tea}},
                     derived_months=[r["month"] for r in tea if r["target_basis"] != "published_total"],
                     subtotal_vs_published_gt_1kg=[(r["month"], r["subtotal_vs_published_abs_diff_kg"]) for r in tea if r["subtotal_vs_published_abs_diff_kg"] not in ("",) and float(r["subtotal_vs_published_abs_diff_kg"]) > 1],
                     monthly_not_cumulative_check="max monthly total %.1f Mn kg, min %.1f Mn kg (a cumulative series would grow monotonically within a year)" % (max(float(r["TEA_EXPORT_QTY_KG"]) for r in tea) / 1e6, min(float(r["TEA_EXPORT_QTY_KG"]) for r in tea) / 1e6))
mono = sum(1 for yr in range(2014, 2026) if all(float(next(r for r in tea if r["month"] == f"{yr}-{k+1:02d}")["TEA_EXPORT_QTY_KG"]) > float(next(r for r in tea if r["month"] == f"{yr}-{k:02d}")["TEA_EXPORT_QTY_KG"]) for k in range(1, 12)))
res["target"]["years_with_monotonic_increase_jan_to_dec"] = mono   # 0 expected for monthly (non-cumulative) data

def cmp(a, b):
    n = len(a); d = [x - y for x, y in zip(a, b)]; p = [abs(x / y - 1) * 100 for x, y in zip(a, b)]
    ma, mb = st.mean(a), st.mean(b); corr = sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return dict(n=n, mean_abs_diff=round(st.mean(abs(x) for x in d), 4), mean_abs_pct=round(st.mean(p), 4), median_abs_pct=round(st.median(p), 4), max_abs_pct=round(max(p), 4), corr=round(corr, 5))
fx = [r for r in load("usd_lkr_monthly.csv") if r["USD_LKR_FED_G5_VERIFICATION"]]
res["cross_check_fx_cbsl_vs_fed_g5"] = cmp([float(r["USD_LKR"]) for r in fx], [float(r["USD_LKR_FED_G5_VERIFICATION"]) for r in fx])
ex = [r for r in csv.DictReader(open(REPORTS / "export_tea_board_vs_forbes_walker.csv")) if r["diff_fw_vs_exp_plus_reexp_pct"] != ""]
res["cross_check_exports_tb_exports_plus_reexports_vs_forbes_walker"] = cmp([float(r["fw_total_kg"]) for r in ex], [float(r["tb_exports_plus_reexports_kg"]) for r in ex])
res["cross_check_exports_tb_exports_vs_forbes_walker_total_(definitions_differ)"] = cmp([float(r["fw_total_kg"]) for r in ex], [float(r["tb_exports_kg"]) for r in ex])
pr = list(csv.DictReader(open(REPORTS / "auction_price_crosscheck.csv")))
res["cross_check_auction_wb_colombo_usd_x_fx_vs_tea_board_subdistrict_mean_lkr"] = cmp([float(r["tea_board_subdistrict_mean_lkr"]) for r in pr], [float(r["wb_colombo_usd_x_cbsl_fx_lkr"]) for r in pr])
fwp = [(r["TEA_AUCTION_PRICE_LKR_FW"], r["TEA_AUCTION_PRICE_USD"], r["USD_LKR"]) for r in merged if r["TEA_AUCTION_PRICE_LKR_FW"] and r["TEA_AUCTION_PRICE_USD"]]
res["cross_check_auction_forbes_walker_lkr_vs_wb_colombo_usd_x_fx"] = cmp([float(a) for a, b, c in fwp], [float(b) * float(c) for a, b, c in fwp])
o = [r for r in load("oni_roni_monthly.csv") if r["ONI"] and r["RONI"]]
res["cross_check_oni_vs_roni_(definitions_differ)"] = cmp([float(r["ONI"]) + 10 for r in o], [float(r["RONI"]) + 10 for r in o])
rain = load("rainfall_monthly.csv")
res["rainfall"] = dict(n=sum(1 for r in rain if r["RAINFALL_MM"]), months_missing=[r["month"] for r in rain if not r["RAINFALL_MM"]],
                       possibly_preliminary_months=[r["month"] for r in rain if r.get("possibly_preliminary") == "True"], n_pixels_range=sorted({r["n_pixels_used"] for r in rain}))
# availability / leakage rule check: every driver column has a documented lag; the merged file is keyed by the month a value DESCRIBES
res["availability_lags_assumed_months"] = {"TEA_EXPORT_QTY_KG": "target; Tea Board publishes the month after (vintage can be revised)", "USD_LKR": 1, "ONI/RONI": 2, "RAINFALL_MM": "1-2 (CHIRPS final lags ~1-2 months)",
                                           "TEA_AUCTION_PRICE_USD": 1, "TEA_AUCTION_PRICE_LKR_FW": 1, "TEA_PRICE_SUBDISTRICT_MEAN_LKR": 1}
res["leakage_note"] = "Merged file is keyed by the month each value describes. A same-month value of any driver must NOT be used to forecast that month's exports: apply the lags above relative to the forecast origin (target-12 for the M1 direct-12 design)."
bd = load("buyer_demand_coverage.csv") if (PROC / "buyer_demand_coverage.csv").exists() else []
res["buyer_demand_coverage"] = bd
json.dump(res, open(REPORTS / "validation_results.json", "w", encoding="utf-8"), indent=1, default=str)
print(json.dumps({k: res[k] for k in ("continuity", "target", "rainfall")}, indent=1, default=str)[:2500])
for c, v in res["columns"].items(): print(c, {k: v[k] for k in ("n", "missing", "first", "last", "min", "max", "n_robust_outliers", "zeros", "negatives")})
for k in res:
    if k.startswith("cross_check"): print(k, res[k])
print("HARD FAILS:", hard_fail); sys.exit(1 if hard_fail else 0)
