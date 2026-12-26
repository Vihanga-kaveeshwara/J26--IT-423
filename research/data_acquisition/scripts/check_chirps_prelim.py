"""Compare CHIRPS v3.0 FINAL monthly files with the PRELIMINARY monthly files (exist from 2025-01) over the same 592 tea-district pixels."""
import csv
from tea_mask import *
mask = build_mask(); print("pixels", len(mask), flush=True)
final = {r["month"]: float(r["RAINFALL_MM"]) for r in csv.DictReader(open(PROC / "rainfall_monthly.csv")) if r["RAINFALL_MM"]}
rows = []
for y, m in [(2025, k) for k in range(1, 13)] + [(2026, k) for k in range(1, 12)]:
    ym = f"{y}-{m:02d}"
    try: pv, n, lm = district_mean(PRELIM.format(y=y, m=m), mask)
    except Exception as e: rows.append((ym, final.get(ym), "", "", "", repr(e)[:60])); continue
    rows.append((ym, final.get(ym), round(pv, 3), round((pv / final[ym] - 1) * 100, 2), n, lm)); print(rows[-1], flush=True)
with open(REPORTS / "chirps_final_vs_prelim.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["month", "final_mm", "prelim_mm", "prelim_vs_final_pct", "n_pixels", "prelim_file_last_modified"]); w.writerows(rows)
d = [abs(r[3]) for r in rows if r[3] != ""]
print("n", len(d), "mean|%|", round(sum(d) / len(d), 2), "max|%|", max(d))
