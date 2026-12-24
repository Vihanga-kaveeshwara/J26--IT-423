"""READ-ONLY forensic comparison. Reads inputs, writes only into this folder (+ prints). No input is modified."""
import json, hashlib, sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
TR = HERE.parents[1]
SYN = Path(sys.argv[1])  # extracted zip dir (read-only use)
REAL = Path(r"D:/Final Research/dataset/M1/without colombo auction data set/M1_Tea_Exports_USD_LKR_Merged_2014_2024.csv")
SYN_COMB = Path(r"D:/Final Research/dataset/M1/synthetic dataset/M1_combined_monthly_raw.csv")
RAW = TR / "dataset/M1_combined_monthly_raw.csv"; CLN = TR / "dataset/M1_combined_monthly_cleaned.csv"
TBA = TR / "dataset_candidates/m1_v1_4_0_drivers_v1/target_tea_board_monthly_exports_2011_2026.csv"
MON = {m: i for i, m in enumerate(["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"], 1)}
def mnum(x):
    s = str(x).strip().lower()
    return int(s) if s.isdigit() else MON[s[:3]]
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
out = {}
real = pd.read_csv(REAL); real["Date"] = real.Date.astype(str).str[:7]
syn = pd.read_csv(SYN / "data/raw_sources/tea_board_exports_monthly.csv")
syn["Date"] = syn.Year.astype(int).astype(str) + "-" + syn.Month.map(mnum).astype(int).map("{:02d}".format)
key = pd.read_csv(SYN / "data/answer_key/clean_monthly_target_and_regime.csv")
raw = pd.read_csv(RAW, low_memory=False); cln = pd.read_csv(CLN, low_memory=False); scomb = pd.read_csv(SYN_COMB, low_memory=False)
tb = pd.read_csv(TBA); 
out["hashes"] = {"real_csv": sha(REAL), "synthetic_tea_board_csv(zip)": sha(SYN / "data/raw_sources/tea_board_exports_monthly.csv"), "synthetic_combined_raw_D": sha(SYN_COMB), "project_raw": sha(RAW), "project_cleaned": sha(CLN), "synthetic_zip": sha(r"D:/Final Research/dataset/M1/synthetic dataset/m1_synthetic_dataset.zip")}
out["rows"] = {"real": len(real), "syn_tea_board": len(syn), "syn_dup_months": syn.Date[syn.Date.duplicated()].tolist(), "project_raw": len(raw), "project_raw_dup_months": raw.Date[raw.Date.duplicated()].tolist(), "project_cleaned": len(cln), "answer_key": len(key)}
# (1) Project RAW vs synthetic tea_board file: column-wise exact comparison (first occurrence for duplicates)
pairs = [("TB_Bulk_Tea","Bulk_Tea"),("TB_Packets","Packets"),("TB_Tea_Bags","Tea_Bags"),("TB_Instant_Tea","Instant_Tea"),("TB_Green_Tea","Green_Tea"),("TB_Total_Exports","Total_Exports"),("TB_Export_Value_Rs_Mn","Export_Value_Rs_Mn")]
s1 = syn.drop_duplicates("Date").set_index("Date"); r1 = raw.drop_duplicates("Date").set_index("Date")
cmp = {}
for pc, sc in pairs:
    a, b = r1[pc], s1[sc].reindex(r1.index)
    both = a.notna() & b.notna(); nan_match = (a.isna() == b.isna())
    exact = (a[both] == b[both])
    cmp[pc] = {"months": len(a), "both_present": int(both.sum()), "exact_equal_both_present": int(exact.sum()), "exact_pct": round(100 * exact.mean(), 3),
               "max_abs_diff_where_present": float((a[both] - b[both]).abs().max()), "missingness_pattern_identical_months": int(nan_match.sum()), "NaN_in_project_not_in_syn": int((a.isna() & b.notna()).sum()), "NaN_in_syn_not_in_project": int((b.isna() & a.notna()).sum())}
out["project_raw_vs_synthetic_tea_board"] = cmp
out["project_raw_duplicates_identical_to_syn_dups"] = sorted(set(raw.Date[raw.Date.duplicated()])) == sorted(set(syn.Date[syn.Date.duplicated()]))
out["unit_col_equal"] = {"exact_pct": float((r1.TB_Quantity_Unit == s1.Quantity_Unit.reindex(r1.index)).mean() * 100), "unit_by_year_project": raw.groupby(raw.Date.str[:4]).TB_Quantity_Unit.agg(lambda s: ",".join(sorted(set(s)))).loc["2000":"2007"].to_dict()}
# (2) Project raw vs D:\ synthetic combined raw (all columns)
common = [c for c in raw.columns if c in scomb.columns]
r2 = raw.drop_duplicates("Date").set_index("Date"); s2 = scomb.drop_duplicates("Date").set_index("Date").reindex(r2.index)
eq = {}
for c in common[1:]:
    a, b = r2[c], s2[c]
    eq[c] = round(float(((a == b) | (a.isna() & b.isna())).mean() * 100), 2)
out["project_raw_vs_synthetic_combined_D_equal_pct_by_col"] = {k: v for k, v in eq.items() if k.startswith(("TB_","FX","ONI","RAIN"))}
out["project_raw_vs_synthetic_combined_D_cols_not_100pct"] = {k: v for k, v in eq.items() if v < 100}
# (3) Real CSV vs everything (2014-2024)
real1 = real.set_index("Date").Export_Quantity_Kg.astype(float)
cl = cln.set_index("Date")
def cmpser(name, ser, ref=real1):
    idx = ref.index.intersection(ser.dropna().index); a, b = ser.loc[idx].astype(float), ref.loc[idx]
    d = (a - b)
    return {"n": len(idx), "exact_equal": int((d == 0).sum()), "exact_pct": round(100 * float((d == 0).mean()), 3), "mean_abs_diff_kg": float(d.abs().mean()), "mean_abs_pct": float((d.abs() / b).mean() * 100), "max_abs_pct": float((d.abs() / b).max() * 100), "corr": float(a.corr(b))}
out["real_vs_project_cleaned"] = cmpser("cln", cl.TB_Total_Exports)
out["real_vs_project_raw"] = cmpser("raw", r1.TB_Total_Exports)
out["real_vs_synthetic_tea_board_total"] = cmpser("syn", s1.Total_Exports.where(s1.Quantity_Unit == "kg"))
out["real_vs_answer_key_true_total"] = cmpser("key", key.set_index("Date").True_Total_Exports_kg)
tba = tb.assign(m=tb.month.str[:7]).set_index("m").total_exports_without_rtd_kg
out["real_vs_tea_board_ajax_current"] = cmpser("tb", tba)
out["project_cleaned_vs_answer_key_true_total"] = cmpser("c-k", cl.TB_Total_Exports, key.set_index("Date").True_Total_Exports_kg)
out["project_cleaned_vs_synthetic_tea_board_total_2014_2024_kg"] = cmpser("c-s", cl.TB_Total_Exports.loc["2014":"2024"], s1.Total_Exports.where(s1.Quantity_Unit == "kg"))
# annual sums
def ann(s): return s.groupby(s.index.str[:4]).sum(min_count=1)
a = pd.DataFrame({"real_csv": ann(real1), "project_raw": ann(r1.TB_Total_Exports.where(r1.TB_Quantity_Unit == "kg")), "project_cleaned": ann(cl.TB_Total_Exports.where(cl.TB_Quantity_Unit == "kg")), "synthetic_tea_board": ann(s1.Total_Exports.where(s1.Quantity_Unit == "kg")), "answer_key_true": ann(key.set_index("Date").True_Total_Exports_kg), "tea_board_current_ajax": ann(tba)})
a.to_csv(HERE / "annual_totals_comparison.csv"); out["annual_2012_2013_2014"] = a.loc[["2012", "2013", "2014"]].round(1).to_dict()
# (4) Missing months
miss = {"project_raw_TB_Total_NaN": r1.index[r1.TB_Total_Exports.isna()].tolist(), "project_cleaned_TB_Total_NaN": cl.index[cl.TB_Total_Exports.isna()].tolist(), "project_cleaned_model_NaN": cl.index[cl.TB_Total_Exports_model_mn_kg.isna()].tolist(),
        "synthetic_tea_board_all_blank": s1.index[s1[["Bulk_Tea","Packets","Tea_Bags","Instant_Tea","Green_Tea","Total_Exports","Export_Value_Rs_Mn"]].isna().all(axis=1)].tolist(),
        "real_csv_missing_months_2014_2024": [m for m in pd.period_range("2014-01", "2024-12", freq="M").astype(str) if m not in real1.index], "real_csv_any_NaN": int(real1.isna().sum()),
        "tea_board_current_has_2017-01": bool(pd.notna(tba.get("2017-01", np.nan))), "tea_board_current_has_2022-11": bool(pd.notna(tba.get("2022-11", np.nan))),
        "project_raw_blank_all_TB_cols_for_missing": {m: bool(r1.loc[m, [p for p, _ in pairs]].isna().all()) for m in ["2003-12", "2017-01", "2022-11"]}}
out["missing_months"] = miss
# (5) Category-share fingerprint & 2000-2005 units
cat = ["TB_Bulk_Tea","TB_Packets","TB_Tea_Bags","TB_Instant_Tea","TB_Green_Tea"]
sh = cln[cat].div(cln[cat].sum(axis=1), axis=0); out["category_share_sd_across_months_2014_2024_pct"] = (sh.loc["2014":"2024"].std() * 100).round(3).to_dict(); out["category_share_mean_by_period_pct"] = {p: (sh.loc[a:b].mean() * 100).round(2).to_dict() for p, (a, b) in {"2000-2005": ("2000", "2005"), "2014-2024": ("2014", "2024")}.items()}
# (6) row-level report
rep = pd.DataFrame(index=pd.period_range("2000-01", "2024-12", freq="M").astype(str)); rep.index.name = "month"
rep["real_csv_kg"] = real1
rep["synthetic_tea_board_total_raw_unit"] = s1.Total_Exports; rep["synthetic_tea_board_unit"] = s1.Quantity_Unit
rep["answer_key_true_total_kg"] = key.set_index("Date").True_Total_Exports_kg
rep["project_raw_TB_Total_Exports"] = r1.TB_Total_Exports; rep["project_raw_unit"] = r1.TB_Quantity_Unit
rep["project_cleaned_TB_Total_Exports"] = cl.TB_Total_Exports; rep["project_cleaned_model_mn_kg"] = cl.TB_Total_Exports_model_mn_kg
rep["tea_board_current_ajax_kg"] = tba
rep["synthetic_combined_D_raw_total"] = s2.TB_Total_Exports
rep["project_raw_equals_synthetic_total_exact"] = (rep.project_raw_TB_Total_Exports == rep.synthetic_tea_board_total_raw_unit) | (rep.project_raw_TB_Total_Exports.isna() & rep.synthetic_tea_board_total_raw_unit.isna())
rep["project_raw_equals_synthetic_combined_D_exact"] = (rep.project_raw_TB_Total_Exports == rep.synthetic_combined_D_raw_total) | (rep.project_raw_TB_Total_Exports.isna() & rep.synthetic_combined_D_raw_total.isna())
rep["project_cleaned_equals_answer_key_within_1kg"] = (rep.project_cleaned_TB_Total_Exports - rep.answer_key_true_total_kg).abs().le(1)
rep["project_cleaned_equals_real_csv_exact"] = (rep.project_cleaned_TB_Total_Exports == rep.real_csv_kg).where(rep.real_csv_kg.notna())
rep["project_cleaned_minus_real_kg"] = rep.project_cleaned_TB_Total_Exports - rep.real_csv_kg
rep["project_cleaned_minus_real_pct"] = rep.project_cleaned_minus_real_kg / rep.real_csv_kg * 100
rep["project_cleaned_minus_answer_key_kg"] = rep.project_cleaned_TB_Total_Exports - rep.answer_key_true_total_kg
rep["real_csv_minus_tea_board_current_pct"] = (rep.real_csv_kg - rep.tea_board_current_ajax_kg) / rep.tea_board_current_ajax_kg * 100
rep["project_raw_missing"] = rep.project_raw_TB_Total_Exports.isna(); rep["synthetic_missing"] = rep.synthetic_tea_board_total_raw_unit.isna(); rep["real_missing"] = rep.real_csv_kg.isna() & (rep.index >= "2014-01")
rep.to_csv(HERE / "SYNTHETIC_ROW_MATCH_REPORT.csv")
out["row_report_summary"] = {"months": len(rep), "raw_total_equals_synthetic_exact_months": int(rep.project_raw_equals_synthetic_total_exact.sum()), "raw_equals_syn_combined_D_exact_months": int(rep.project_raw_equals_synthetic_combined_D_exact.sum()),
    "cleaned_within_1kg_of_answer_key_months": int(rep.project_cleaned_equals_answer_key_within_1kg.sum()), "cleaned_equals_real_exact_months": int(rep.project_cleaned_equals_real_csv_exact.sum()), "cleaned_vs_real_months_compared": int(rep.real_csv_kg.notna().sum())}
(HERE / "forensic_numbers.json").write_text(json.dumps(out, indent=1, default=str))
print(json.dumps(out, indent=1, default=str)[:9000])
