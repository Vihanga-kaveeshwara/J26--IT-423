"""CBSL monthly-average and end-of-month USD/LKR -> processed/usd_lkr_monthly.csv, plus comparison with FRED/Fed G.5 (independent)."""
import csv, calendar, statistics as st
from common import *
from xlsx_min import read_xlsx

MONTHS = {m: i for i, m in enumerate(calendar.month_name) if m}


def parse(path):
    sheet = next(iter(read_xlsx(path).values())); out = {}; year = None; ucol = None
    for r in sheet:
        r = [c.strip() if isinstance(c, str) else c for c in r] + [None] * 6
        if r[1] == "Year": ucol = r.index("USD"); continue
        if r[1] and r[1].isdigit(): year = int(r[1])
        if r[2] in MONTHS and year and ucol:
            v = r[ucol]
            try: out[f"{year}-{MONTHS[r[2]]:02d}"] = float(v)
            except (TypeError, ValueError): pass
    return out

avg = parse(RAW / "exchange_rate/cbsl_monthly_average_exchange_rates.xlsx")
eom = parse(RAW / "exchange_rate/cbsl_end_of_month_exchange_rates.xlsx")
fred = {}
for f in sorted((RAW / "exchange_rate").glob("fred_EXSLUS*.csv")):
    for r in csv.DictReader(open(f)):
        k = r.get("observation_date") or r.get("DATE")
        if k and r["EXSLUS"] not in (".", ""): fred[k[:7]] = float(r["EXSLUS"])
months = sorted(m for m in set(avg) | set(eom) if m >= "2014-01")
with open(PROC / "usd_lkr_monthly.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["month", "USD_LKR", "USD_LKR_END_OF_MONTH", "USD_LKR_FED_G5_VERIFICATION", "status", "definition"])
    for m in months:
        w.writerow([m, avg.get(m, ""), eom.get(m, ""), fred.get(m, ""), "VERIFIED_REAL" if m in fred else "REAL_BUT_PARTIALLY_VERIFIED",
                    "USD_LKR = CBSL monthly AVERAGE rate (LKR per USD); END_OF_MONTH = CBSL month-end rate; FED_G5 = Federal Reserve G.5 monthly average (independent)"])
# comparison
rows = []
for m in months:
    if m in avg and m in fred:
        rows.append((m, avg[m], fred[m], avg[m] - fred[m], (avg[m] / fred[m] - 1) * 100))
with open(REPORTS / "fx_cbsl_vs_fed_g5_comparison.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["month", "cbsl_monthly_avg", "fed_g5", "abs_diff", "pct_diff"]); w.writerows(rows)
pct = [abs(r[4]) for r in rows]
print("CBSL avg months >=2014:", sum(m in avg for m in months), "range", months[0], months[-1], "EOM", sum(m in eom for m in months), "FRED overlap", len(rows))
if rows: print("abs pct diff: mean %.3f median %.3f max %.3f (%s)" % (st.mean(pct), st.median(pct), max(pct), rows[pct.index(max(pct))][0]), "n>1%%: %d" % sum(p > 1 for p in pct))
print("missing avg months:", [m for m in months if m not in avg])
