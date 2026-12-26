"""CHIRPS v3.0 FINAL monthly, same 592 tea-district pixels, 2012-01..2013-12 (history for lagged rainfall features) -> processed/rainfall_monthly_pre2014.csv"""
import csv
from concurrent.futures import ThreadPoolExecutor
from tea_mask import *
mask = build_mask(); assert len(mask) == 592, len(mask)
months = [(y, m) for y in (2012, 2013) for m in range(1, 13)]
def one(ym):
    y, m = ym
    for _ in range(3):
        try: v, n, lm = district_mean(FINAL.format(y=y, m=m), mask); return f"{y}-{m:02d}", v, n, lm
        except Exception as e: err = repr(e)[:80]
    return f"{y}-{m:02d}", None, 0, err
with ThreadPoolExecutor(5) as ex: res = list(ex.map(one, months))
with open(PROC / "rainfall_monthly_pre2014.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["month", "RAINFALL_MM", "n_pixels_used", "source_file_last_modified"])
    for ym, v, n, lm in res: w.writerow([ym, round(v, 3) if v is not None else "", n, lm])
print([r[:3] for r in res][:3], "missing:", [r[0] for r in res if r[1] is None])
