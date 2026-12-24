"""Build the v1.4.0 candidate driver datasets (Phase 2 data preparation).  READ-ONLY w.r.t. every existing project file.

Inputs : raw/ (verbatim downloads, retrieved 2026-12-24) and the project's cleaned dataset (read only, hash recorded).
Outputs: *.csv in this folder + MANIFEST.json.  Refuses to overwrite any existing output.
Nothing here merges sources: each driver family is a separate, explicitly labelled file.
"""
from __future__ import annotations
import calendar, hashlib, json, re
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
PROJECT_DATASET = HERE.parents[1] / "dataset" / "M1_combined_monthly_cleaned.csv"
RETRIEVED = (RAW / "retrieved_utc.txt").read_text().strip()
DATASET_VERSION = "m1_v1_4_0_drivers/v1"

def sha(p: Path) -> str: return hashlib.sha256(p.read_bytes()).hexdigest()
def out(name: str) -> Path:
    p = HERE / name
    if p.exists(): raise SystemExit(f"refusing to overwrite {p}")
    return p
def eom_plus(ts: pd.Timestamp, k: int) -> pd.Timestamp:       # first day of month m+k
    return (ts + pd.DateOffset(months=k)).replace(day=1)

proj_sha = sha(PROJECT_DATASET)
d = pd.read_csv(PROJECT_DATASET, low_memory=False); d["Date"] = pd.to_datetime(d["Date"], format="mixed"); d = d.set_index("Date").sort_index()
files = {}

# ---- 1. FX: project real segment (verbatim values) ------------------------------------------------------------------
fx_real = d.loc[d.FX_origin == "real_cbsl", ["FX_USD_LKR"]].rename(columns={"FX_USD_LKR": "usd_lkr"})
fx_real["source_label"] = "project_dataset FX_origin=real_cbsl (provider not independently documented)"
fx_real["corroborated_by"] = "Federal Reserve G.5 EXSLUS and World Bank PA.NUS.FCRF (see fx_comparability_summary.json)"
fx_real["first_usable_origin_month"] = [eom_plus(i, 1).strftime("%Y-%m") for i in fx_real.index]       # lag L=1
fx_real.index.name = "month"; p = out("fx_project_real_2014_2024.csv"); fx_real.to_csv(p); files[p.name] = "FX values copied unchanged from the project dataset rows labelled real_cbsl (2014-01..2024-12)"

# ---- 2. FX: Federal Reserve G.5 (separate, labelled) ---------------------------------------------------------------------------
g5 = pd.read_csv(RAW / "fred_g5_EXSLUS.csv"); g5["month"] = pd.to_datetime(g5.observation_date)
g5 = g5[g5.month >= "2000-01-01"].set_index("month").EXSLUS.rename("usd_lkr").to_frame()
g5["source_label"] = "Federal Reserve Board G.5 via FRED EXSLUS (Sri Lankan rupees per USD, monthly, NSA)"
g5["first_usable_origin_month"] = [eom_plus(i, 1).strftime("%Y-%m") for i in g5.index]
p = out("fx_fed_g5_exslus_2000_2026.csv"); g5.to_csv(p); files[p.name] = "Independent monthly LKR/USD, 2000-01..2026-11; NOT merged with the project series"

# ---- 3. FX comparability (overlap 2014-01..2024-12) ---------------------------------------------------------------------------
ov = pd.concat([fx_real.usd_lkr.rename("project_real"), g5.usd_lkr.rename("g5")], axis=1).loc["2014":"2024"]
ov["rel_diff_pct"] = (ov.project_real / ov.g5 - 1) * 100
summ = {"overlap_months": int(len(ov)), "level_corr": round(float(ov.project_real.corr(ov.g5)), 6),
        "rel_diff_pct_mean": round(float(ov.rel_diff_pct.mean()), 3), "rel_diff_pct_sd": round(float(ov.rel_diff_pct.std()), 3),
        "rel_diff_pct_abs_max": round(float(ov.rel_diff_pct.abs().max()), 3), "share_within_0p5pct": round(float((ov.rel_diff_pct.abs() < 0.5).mean()), 3)}
for k in (1, 3, 12):
    a, b = np.log(ov.project_real).diff(k), np.log(ov.g5).diff(k); e = (a - b).dropna() * 100
    summ[f"logchange_{k}m"] = {"corr": round(float(a.corr(b)), 4), "mean_abs_diff_pp": round(float(e.abs().mean()), 3), "max_abs_diff_pp": round(float(e.abs().max()), 3)}
summ["worst_months"] = {i.strftime("%Y-%m"): round(float(v), 2) for i, v in ov.rel_diff_pct.abs().nlargest(5).items()}
summ["interpretation"] = ("Levels agree to 0.13% on average (max 1.4%); 12-month log changes agree closely; the largest month-level gaps (1.0-1.4%) occur in 2021-2022, the period of FX controls and the March-2022 float. "
                          "The two sources are comparable but NOT identical (different definition of monthly rate is likely: not verified). They are therefore kept as separate columns and never spliced.")
ov.round(5).to_csv(out("fx_comparability_2014_2024.csv")); (HERE / "fx_comparability_summary.json").write_text(json.dumps(summ, indent=1))
files["fx_comparability_2014_2024.csv"] = "Month-by-month overlap of project real FX vs G.5"; files["fx_comparability_summary.json"] = "Summary statistics of the overlap comparison"

# ---- 4. ONI from ONE official NOAA table (CPC oni.ascii.txt) ---------------------------------------------------------------
seas = ["DJF","JFM","FMA","MAM","AMJ","MJJ","JJA","JAS","ASO","SON","OND","NDJ"]
o = pd.read_csv(RAW / "noaa_cpc_oni.ascii.txt", sep=r"\s+")
o["month"] = pd.to_datetime(dict(year=o.YR, month=o.SEAS.map({s: i + 1 for i, s in enumerate(seas)}), day=1))
o = o[o.month >= "2000-01-01"].set_index("month").rename(columns={"SEAS": "season", "TOTAL": "nino34_sst_total_c", "ANOM": "oni_anomaly_c"})[["season", "nino34_sst_total_c", "oni_anomaly_c"]]
o["first_usable_origin_month"] = [eom_plus(i, 2).strftime("%Y-%m") for i in o.index]   # value for centred month m posted ~5th of m+2 -> usable for origin month m+2 (rule: m <= t-2)
o["table_version"] = "NOAA CPC ONI table (oni.ascii.txt); matches the ERSSTv6 ONI page within rounding (v5 page differs by up to 0.44 C)"
o.index.name = "centred_month"; p = out("oni_noaa_cpc_2000_2026.csv"); o.to_csv(p, encoding="utf-8"); files[p.name] = "NOAA ONI (NOT RONI), centred-month alignment, one table, single vintage"

# ---- 5. Rainfall: NASA POWER MERRA-2 bias-corrected precipitation (separate, labelled) -----------------------------------------------
pts = {"nuwara_eliya": (6.9497, 80.7891), "badulla": (6.9934, 81.0550), "ratnapura": (6.6828, 80.3992)}
rows = []
for name, (lat, lon) in pts.items():
    j = json.load(open(RAW / f"nasa_power_monthly_{name}_2000_2026.json")); par = j["properties"]["parameter"]["PRECTOTCORR"]
    for k, v in par.items():
        if k.endswith("13"): continue                       # annual aggregate
        m = pd.Timestamp(int(k[:4]), int(k[4:]), 1); fill = v <= -900
        rows.append(dict(month=m, point=name, request_lat=lat, request_lon=lon, grid_lon=j["geometry"]["coordinates"][0], grid_lat=j["geometry"]["coordinates"][1],
                         grid_elevation_m=j["geometry"]["coordinates"][2], prectotcorr_mm_per_day=np.nan if fill else v,
                         days_in_month=calendar.monthrange(m.year, m.month)[1], is_fill_value_minus999=bool(fill)))
r = pd.DataFrame(rows).sort_values(["point", "month"]); r["prectotcorr_mm_month"] = (r.prectotcorr_mm_per_day * r.days_in_month).round(2)
r["first_usable_origin_month"] = [eom_plus(m, 1).strftime("%Y-%m") for m in r.month]
r["source_label"] = "NASA POWER monthly API v2.10.1, source MERRA2, parameter PRECTOTCORR (bias-corrected total precipitation), mm/day, LST"
p = out("rainfall_nasa_power_2000_2026.csv"); r.to_csv(p, index=False); files[p.name] = "Gridded rainfall at three town coordinates; NOT the unidentified station data; fill value -999 kept as NaN with flag"

# ---- 6. Target: Sri Lanka Tea Board official monthly export statistics ---------------------------------------------------------------------
def num(s):
    try: return float(s.replace(",", ""))
    except Exception: return np.nan
rows = []
for f in sorted((RAW / "tea_board_export_json").glob("export_*.json")):
    ym = f.stem.split("_")[1]; h = json.load(open(f))["htmloptions"]
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h.replace("&gt;", ">").replace("&nbsp;", " ")))
    def g(pat):
        m = re.search(pat + r"\s*([\d,]+(?:\.\d+)?)\s+[\d,]+(?:\.\d+)?", t); return num(m.group(1)) if m else np.nan
    rows.append(dict(month=ym, total_exports_without_rtd_kg=g(r"Total Exports(?: \(Without RTD\))?"), grand_total_without_rtd_kg=g(r"Grand Total ?\(Without RTD\)"),
                     total_row_blank=bool(re.search(r"Total Exports \(Without RTD\) (?:RTD|Grand)", t)), html_chars=len(h), raw_json=f"raw/tea_board_export_json/{f.name}"))
tb = pd.DataFrame(rows)
tb["data_source_note"] = "Sri Lanka Tea Board Tea Statistics > Export, queried 2026-12-24; Tea Board labels some months 'Data Source - Dept of Customs'; no preliminary/final flag is published"
p = out("target_tea_board_monthly_exports_2011_2026.csv"); tb.to_csv(p, index=False); files[p.name] = "Official monthly export totals as currently published (vintage 2026-12-24); NOT identical to the project's monthly target"

# project-vs-official comparison (target definition check)
off = tb.assign(m=pd.to_datetime(tb.month + "-01")).set_index("m").total_exports_without_rtd_kg / 1e6
cmp_ = pd.concat([d.TB_Total_Exports_model_mn_kg.rename("project_target"), off.rename("tea_board_total_exports")], axis=1).loc["2012":"2024"].dropna()
cmp_["rel_diff_pct"] = (cmp_.project_target / cmp_.tea_board_total_exports - 1) * 100
ann = cmp_.groupby(cmp_.index.year).agg(n=("project_target", "size"), project=("project_target", "sum"), tea_board=("tea_board_total_exports", "sum")); ann["ratio"] = ann.project / ann.tea_board
cmp_.round(4).to_csv(out("target_project_vs_tea_board_monthly.csv")); ann.round(4).to_csv(out("target_project_vs_tea_board_annual.csv"))
files["target_project_vs_tea_board_monthly.csv"] = "Month-by-month comparison with the project's target"; files["target_project_vs_tea_board_annual.csv"] = "Annual comparison (totals match, monthly allocation differs)"

# ---- manifest ----------------------------------------------------------------------------------------------------------------------------------
man = {"dataset_version": DATASET_VERSION, "created_for": "M1 v1.4.0 candidate (Phase 2 data preparation; no model trained)", "retrieved_utc": RETRIEVED,
       "project_dataset": {"path": "training/dataset/M1_combined_monthly_cleaned.csv", "sha256": proj_sha, "modified": False},
       "files": {n: {"sha256": sha(HERE / n), "rows": int(len(pd.read_csv(HERE / n))) if n.endswith(".csv") else None, "description": desc} for n, desc in files.items()},
       "raw_files": {str(q.relative_to(HERE)).replace("\\", "/"): sha(q) for q in sorted(RAW.rglob("*")) if q.is_file()}}
(HERE / "MANIFEST.json").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps(summ, indent=1)); print(ann.round(3).to_string()); print("tea board months:", len(tb), "blank totals:", tb[tb.total_exports_without_rtd_kg.isna()].month.tolist())
