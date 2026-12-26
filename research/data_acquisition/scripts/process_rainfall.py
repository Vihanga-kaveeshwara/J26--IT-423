"""CHIRPS v3.0 monthly rainfall (mm/month) averaged over the 9 Tea Board tea-growing districts -> processed/rainfall_monthly.csv.
Districts: Nuwara Eliya, Badulla (high/Uva), Kandy, Matale, Kegalle (mid), Ratnapura, Kalutara, Galle, Matara (low).
Aggregation: unweighted mean of CHIRPS 0.05-degree pixels whose centre lies inside the union of those district polygons
(geoBoundaries gbOpen LKA ADM2, OSM-derived 2017). Ocean/no-data pixels (-9999) are excluded. This is a district-level (not estate-level) average, so
non-tea land inside the districts is included. Source GeoTIFFs are read with HTTP Range requests (only the rows covering Sri Lanka)."""
import argparse, csv, json, array, sys
from common import *
from chirps_lib import *

TEA = ["Nuwara Eliya", "Badulla", "Kandy", "Matale", "Kegalle", "Ratnapura", "Kalutara", "Galle", "Matara"]
ap = argparse.ArgumentParser(); ap.add_argument("--start", default="2014-01"); ap.add_argument("--end", default="2026-11"); a = ap.parse_args()

def pip(x, y, ring):
    ins = False; n = len(ring); j = n - 1
    for i in range(n):
        xi, yi = ring[i][:2]; xj, yj = ring[j][:2]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: ins = not ins
        j = i
    return ins

def inside(x, y, geom):
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    for p in polys:
        if pip(x, y, p[0]) and not any(pip(x, y, h) for h in p[1:]): return True
    return False

gj = json.load(open(RAW / "rainfall/geoBoundaries-LKA-ADM2.geojson"))
feats = {f["properties"]["shapeName"].replace(" District", ""): f["geometry"] for f in gj["features"]}
assert all(t in feats for t in TEA), [t for t in TEA if t not in feats]
R0, R1 = int((60 - 10) / 0.05), int((60 - 5.5) / 0.05)
C0, C1 = int((79.3 + 180) / 0.05), int((82.2 + 180) / 0.05)
mask = {}  # (row, col) -> district
for r in range(R0, R1 + 1):
    lat = 60 - (r + 0.5) * 0.05
    for c in range(C0, C1 + 1):
        lon = -180 + (c + 0.5) * 0.05
        for t in TEA:
            if inside(lon, lat, feats[t]): mask[(r, c)] = t; break
print("tea-district pixels:", len(mask), {t: sum(v == t for v in mask.values()) for t in TEA}, flush=True)

months = []
y, m = int(a.start[:4]), int(a.start[5:])
while f"{y}-{m:02d}" <= a.end: months.append((y, m)); m += 1; y, m = (y + 1, 1) if m == 13 else (y, m)
from concurrent.futures import ThreadPoolExecutor
def one(ym_):
    y, m = ym_; ym = f"{y}-{m:02d}"; url = BASE.format(y=y, m=m)
    for attempt in range(3):
        try:
            tags = read_structure(url); rows, hdr = read_rows(url, tags, R0, R1); break
        except Exception as e:
            err = repr(e)[:100]; rows = None
    if rows is None: print("FAIL", ym, err, flush=True); return ym, None, None, 0, ""
    vals = {t: [] for t in TEA}
    for (r, c), t in mask.items():
        v = rows[r - R0][c]
        if v >= -9000: vals[t].append(v)
    allv = [v for t in TEA for v in vals[t]]
    print(ym, round(sum(allv) / len(allv), 2) if allv else None, len(allv), hdr.get("Last-Modified"), flush=True)
    return ym, round(sum(allv) / len(allv), 3) if allv else "", [round(sum(vals[t]) / len(vals[t]), 2) if vals[t] else "" for t in TEA], len(allv), hdr.get("Last-Modified", "")
out, per = [], []
with ThreadPoolExecutor(5) as ex:
    for ym, v, pd_, n, lm in ex.map(one, months):
        out.append((ym, v if v is not None else "", n, lm))
        if pd_ is not None: per.append([ym] + pd_)
with open(PROC / "rainfall_monthly.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["month", "RAINFALL_MM", "n_pixels_used", "source_file_last_modified", "days_from_month_end_to_file_update", "possibly_preliminary", "status", "definition"])
    import email.utils, datetime as dt
    for ym, v, n, lm in out:
        yy, mm = int(ym[:4]), int(ym[5:]); end = dt.datetime(yy + (mm == 12), mm % 12 + 1, 1, tzinfo=dt.timezone.utc)
        lag = (email.utils.parsedate_to_datetime(lm) - end).days if lm else ""
        w.writerow([ym, v, n, lm, lag, (lag < 90) if lag != "" else "", "REAL_BUT_PARTIALLY_VERIFIED" if v != "" else "UNAVAILABLE",
                    "CHIRPS v3.0 monthly precipitation (mm/month), unweighted pixel mean over 9 tea-growing districts; recent months may be preliminary (see source_file_last_modified)"])
with open(PROC / "rainfall_by_district_monthly.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["month"] + [t.upper().replace(" ", "_") + "_MM" for t in TEA]); w.writerows(per)
