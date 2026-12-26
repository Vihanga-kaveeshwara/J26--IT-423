"""NOAA CPC ONI and RONI -> processed/oni_roni_monthly.csv (rows keyed by CENTRED month of each overlapping 3-month season).
Seasons are overlapping 3-month running means (DJF = Dec-Jan-Feb centred on Jan), so adjacent rows share two months and are NOT
independent monthly observations. Selected primary variable: ONI (official long-standing index, identical definition across the full
period); RONI (relative index, removes tropical-mean warming) is kept alongside for sensitivity use."""
import csv
from common import *
SEAS = ["DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"]
def read(path, has_total):
    out = {}
    for line in open(path):
        p = line.split()
        if len(p) < 3 or p[0] not in SEAS: continue
        s, yr = p[0], int(p[1]); c = SEAS.index(s) + 1  # centred month number
        key = f"{yr + (1 if s == 'NDJ' and False else 0):04d}-{c:02d}"
        out[key] = dict(season=s, total=float(p[2]) if has_total else None, anom=float(p[3] if has_total else p[2]))
    return out
oni = read(RAW / "climate/noaa_cpc_oni.ascii.txt", True)
roni = read(RAW / "climate/noaa_cpc_roni.ascii.txt", False)
months = sorted(m for m in set(oni) | set(roni) if m >= "2014-01")
with open(PROC / "oni_roni_monthly.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["centred_month", "season", "ONI", "RONI", "ONI_minus_RONI", "first_usable_origin_month", "status", "definition"])
    for m in months:
        o, r = oni.get(m), roni.get(m)
        y, mo = int(m[:4]), int(m[5:]); idx = y * 12 + mo - 1 + 2  # 3-month window completes after month m+1; conservative availability = m+2
        w.writerow([m, (o or r)["season"], o["anom"] if o else "", r["anom"] if r else "", round(o["anom"] - r["anom"], 3) if o and r else "",
                    f"{idx // 12}-{idx % 12 + 1:02d}", "VERIFIED_REAL (single official source; ONI/RONI cross-checked against each other only)",
                    "ONI/RONI = 3-month running mean Nino-3.4 SST anomaly (deg C), centred month; first_usable_origin_month is a conservative publication-lag assumption (2 months)"])
d = [abs(oni[m]["anom"] - roni[m]["anom"]) for m in months if m in oni and m in roni]
print("months", len(months), months[0], months[-1], "ONI n", sum(m in oni for m in months), "RONI n", sum(m in roni for m in months))
print("mean abs ONI-RONI %.3f max %.3f" % (sum(d) / len(d), max(d)))
