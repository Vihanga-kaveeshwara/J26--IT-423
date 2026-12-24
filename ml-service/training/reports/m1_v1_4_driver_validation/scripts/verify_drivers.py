"""Phase 2 driver verification (READ-ONLY w.r.t. the project dataset). Writes CSV evidence next to this script's report.

Inputs : training/dataset/M1_combined_monthly_cleaned.csv (never modified) and evidence/ snapshots of external sources.
Outputs: coverage_by_driver.csv, fx_vs_independent_sources.csv, oni_vs_noaa.csv, rainfall_checks.csv
Run    : ml-service/.venv/Scripts/python.exe -B training/reports/m1_v1_4_driver_validation/scripts/verify_drivers.py
"""
from __future__ import annotations
import calendar, json
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent.parent
ML = HERE.parents[2]
EV = HERE / "evidence"
d = pd.read_csv(ML / "training/dataset/M1_combined_monthly_cleaned.csv", low_memory=False)
d["Date"] = pd.to_datetime(d["Date"], format="mixed"); d = d.set_index("Date").sort_index()

# ---- coverage -----------------------------------------------------------------------------------
cols = {"Rainfall":["RAIN_Badulla","RAIN_Nuwara_Eliya","RAIN_Ratnapura"], "FX":["FX_USD_LKR"],
        "Auction":["AUC_High_price_mean","AUC_Medium_price_mean","AUC_Low_price_mean"], "ENSO":["ONI_anom"],
        "ExportsWorld(CT_*)":["CT_World_netWgt"], "GDP":["GDP_Japan","GDP_Azerbaijan"], "INF":["INF_Japan","INF_Azerbaijan"]}
rows = []
for drv, cs in cols.items():
    for c in cs:
        s = d[c]; bad = int((s < -900).sum()) if s.dtype != object else 0
        rows.append(dict(driver=drv, column=c, first=str(s.first_valid_index())[:7], last=str(s.last_valid_index())[:7],
                         n_months=len(s), n_missing=int(s.isna().sum()), n_sentinel_minus999=bad))
pd.DataFrame(rows).to_csv(HERE / "coverage_by_driver.csv", index=False)

# ---- FX vs FRED G.5 monthly + World Bank annual -----------------------------------------------------
f = pd.read_csv(EV / "fred_g5_EXSLUS_monthly_snapshot.csv"); f["Date"] = pd.to_datetime(f.observation_date); f = f.set_index("Date").EXSLUS
x = d[["FX_USD_LKR", "FX_origin"]].join(f.rename("FRED_G5_EXSLUS"))
x["rel_diff_pct"] = (x.FX_USD_LKR / x.FRED_G5_EXSLUS - 1) * 100
wb = {int(r["date"]): r["value"] for r in json.load(open(EV / "worldbank_PA.NUS.FCRF_annual_snapshot.json"))[1]}
x["WB_annual_avg"] = [wb.get(i.year) for i in x.index]
x.round(4).to_csv(HERE / "fx_vs_independent_sources.csv")

# ---- ONI vs NOAA PSL table --------------------------------------------------------------------------------
rows = []
for l in (EV / "noaa_psl_oni_wide_snapshot.txt").read_text().splitlines()[1:]:
    p = l.split()
    if len(p) == 13 and p[0].isdigit():
        for m, v in enumerate(p[1:], 1):
            if float(v) > -90: rows.append((pd.Timestamp(int(p[0]), m, 1), float(v)))
noaa = pd.Series(dict(rows)); o = pd.concat([d.ONI_anom, noaa], axis=1, keys=["dataset_ONI_anom", "noaa_ONI_2026-12-24"]).dropna()
o["diff"] = o.iloc[:, 0] - o.iloc[:, 1]; o.round(3).to_csv(HERE / "oni_vs_noaa.csv")

# ---- Rainfall vs NASA POWER (gridded, 0.5deg; independent but coarse) -------------------------------------
rows = []
for st in ("Nuwara_Eliya", "Badulla", "Ratnapura"):
    p = json.load(open(EV / f"nasa_power_monthly_PRECTOTCORR_{st}.json"))["properties"]["parameter"]["PRECTOTCORR"]
    s = pd.Series({pd.Timestamp(int(k[:4]), int(k[4:]), 1): v for k, v in p.items() if not k.endswith("13") and v > -900})
    s = s * [calendar.monthrange(t.year, t.month)[1] for t in s.index]
    r, u = d[f"RAIN_{st}"], d[f"RAIN_unit_{st}"]; ok = (r >= 0) & (u == "mm")
    a = pd.concat([r[ok], s], axis=1, keys=["st", "pw"]).dropna()
    v = r[ok]
    rows.append(dict(station=st, n_mm_rows=int(ok.sum()), n_cm_label=int((u == "cm").sum()), n_minus999=int((r < -900).sum()), n_nan=int(r.isna().sum()),
                     mean_mm=round(v.mean(), 1), median_mm=round(v.median(), 1), max_mm=v.max(), implied_annual_mm=round(v.mean() * 12),
                     pearson_vs_POWER=round(a.corr().iloc[0, 1], 3), spearman_vs_POWER=round(a.corr(method="spearman").iloc[0, 1], 3),
                     mean_ratio_station_over_POWER=round(a.st.mean() / a.pw.mean(), 2)))
pd.DataFrame(rows).to_csv(HERE / "rainfall_checks.csv", index=False)
print(pd.read_csv(HERE / "coverage_by_driver.csv").to_string()); print(pd.DataFrame(rows).to_string())
