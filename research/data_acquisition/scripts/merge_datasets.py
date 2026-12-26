"""Merge the per-variable processed monthly files into processed/m1_real_data_merged.csv (2014-01 .. 2026-10 = 154 months).
Rules: one row per month, NO filling/interpolation (empty cell = not available), definitions never mixed, buyer demand is NOT merged unless every
month of every selected importer is available (see buyer_demand_coverage.csv)."""
import csv
from common import *
def load(name, key="month"): return {r[key]: r for r in csv.DictReader(open(PROC / name, encoding="utf-8"))}
tea, fx, enso, rain, price, fw = (load("tea_exports_monthly.csv"), load("usd_lkr_monthly.csv"), load("oni_roni_monthly.csv", "centred_month"),
                                  load("rainfall_monthly.csv"), load("auction_price_monthly.csv"), load("forbes_walker_monthly.csv"))
months = []
y, m = 2014, 1
while (y, m) <= (2026, 10): months.append(f"{y}-{m:02d}"); m += 1; y, m = (y + 1, 1) if m == 13 else (y, m)
cols = ["month", "TEA_EXPORT_QTY_KG", "USD_LKR", "ONI", "RONI", "RAINFALL_MM", "TEA_AUCTION_PRICE_USD", "TEA_AUCTION_PRICE_LKR_FW", "TEA_PRICE_SUBDISTRICT_MEAN_LKR"]
g = lambda d, mo, c: (d.get(mo) or {}).get(c, "")
with open(PROC / "m1_real_data_merged.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(cols)
    for mo in months:
        w.writerow([mo, g(tea, mo, "TEA_EXPORT_QTY_KG"), g(fx, mo, "USD_LKR"), g(enso, mo, "ONI"), g(enso, mo, "RONI"), g(rain, mo, "RAINFALL_MM"),
                    g(price, mo, "TEA_AUCTION_PRICE_USD"), g(fw, mo, "TEA_AUCTION_PRICE_LKR_FW"), g(price, mo, "TEA_PRICE_SUBDISTRICT_MEAN_LKR")])
print("rows", len(months))
