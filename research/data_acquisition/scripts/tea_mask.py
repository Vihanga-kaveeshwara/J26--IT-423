"""Tea-district pixel mask + CHIRPS district-mean helper (same districts / polygons / method as process_rainfall.py). Import-safe."""
import json
from common import *
from chirps_lib import *
TEA = ["Nuwara Eliya", "Badulla", "Kandy", "Matale", "Kegalle", "Ratnapura", "Kalutara", "Galle", "Matara"]
R0, R1 = int((60 - 10) / 0.05), int((60 - 5.5) / 0.05)
C0, C1 = int((79.3 + 180) / 0.05), int((82.2 + 180) / 0.05)
FINAL = BASE
PRELIM = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/prelim/monthly/global/tifs/chirps-v3.0.{y}.{m:02d}.tif"

def _pip(x, y, ring):
    ins = False; j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][:2]; xj, yj = ring[j][:2]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi: ins = not ins
        j = i
    return ins

def _inside(x, y, g):
    for p in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
        if _pip(x, y, p[0]) and not any(_pip(x, y, h) for h in p[1:]): return True
    return False

def build_mask():
    gj = json.load(open(RAW / "rainfall/geoBoundaries-LKA-ADM2.geojson"))
    feats = {f["properties"]["shapeName"].replace(" District", ""): f["geometry"] for f in gj["features"]}
    mask = {}
    for r in range(R0, R1 + 1):
        lat = 60 - (r + 0.5) * 0.05
        for c in range(C0, C1 + 1):
            lon = -180 + (c + 0.5) * 0.05
            for t in TEA:
                if _inside(lon, lat, feats[t]): mask[(r, c)] = t; break
    return mask

def district_mean(url, mask):
    tags = read_structure(url); rows, hdr = read_rows(url, tags, R0, R1)
    v = [rows[r - R0][c] for (r, c) in mask if rows[r - R0][c] >= -9000]
    return (sum(v) / len(v) if v else None), len(v), hdr.get("Last-Modified", "")
