"""Load full-history monthly series from raw/processed files (import-safe)."""
import csv, calendar, re
from common import *
from xlsx_min import read_xlsx
MN = {m: i for i, m in enumerate(calendar.month_name) if m}
def cbsl_usd(path):
    sheet = next(iter(read_xlsx(path).values())); out = {}; year = None; ucol = None
    for r in sheet:
        r = [c.strip() if isinstance(c, str) else c for c in r] + [None] * 6
        if r[1] == "Year": ucol = r.index("USD"); continue
        if r[1] and r[1].isdigit(): year = int(r[1])
        if r[2] in MN and year and ucol:
            try: out[f"{year}-{MN[r[2]]:02d}"] = float(r[ucol])
            except (TypeError, ValueError): pass
    return out
def fred(path):
    out = {}
    for r in csv.DictReader(open(path)):
        k = r.get("observation_date") or r.get("DATE")
        if k and r["EXSLUS"] not in (".", ""): out[k[:7]] = float(r["EXSLUS"])
    return out
SEAS = ["DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"]
def noaa(path, has_total):
    out = {}
    for line in open(path):
        p = line.split()
        if len(p) >= 3 and p[0] in SEAS: out[f"{int(p[1]):04d}-{SEAS.index(p[0]) + 1:02d}"] = float(p[3] if has_total else p[2])
    return out
def wb_colombo(path):
    sh = read_xlsx(path)["Monthly Prices"]; hdr = next(r for r in sh if r and "Tea, Colombo" in [x for x in r if isinstance(x, str)]); ic = hdr.index("Tea, Colombo"); out = {}
    for r in sh:
        if r and r[0] and re.fullmatch(r"\d{4}M\d{2}", str(r[0])) and len(r) > ic and r[ic] not in (None, "…", "..", ""): out[f"{r[0][:4]}-{r[0][5:]}"] = float(r[ic])
    return out
def rainfall():
    out = {}
    for f, key in [("rainfall_monthly_pre2014.csv", "month"), ("rainfall_monthly.csv", "month")]:
        for r in csv.DictReader(open(PROC / f)):
            if r["RAINFALL_MM"]: out[r[key]] = float(r["RAINFALL_MM"])
    return out
def target():
    return {r["month"]: r for r in csv.DictReader(open(PROC / "tea_exports_v2_2011_2026.csv"))}
def add_months(ym, k):
    y, m = int(ym[:4]), int(ym[5:]); i = y * 12 + m - 1 + k; return f"{i // 12:04d}-{i % 12 + 1:02d}"
