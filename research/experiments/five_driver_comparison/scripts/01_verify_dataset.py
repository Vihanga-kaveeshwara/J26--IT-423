"""Dataset verification (read-only on all inputs). Writes dataset_verification_results.json."""
import json, sys, calendar
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *
R = {}
full, com, four = load(FIVE_FULL), load(FIVE_COMMON), load(FOUR)
R["hashes"] = {p.name: sha(p) for p in (FIVE_FULL, FIVE_COMMON, FIVE_FULL_L6, FIVE_COMMON_L6, FOUR, BD/"processed/buyer_demand_index.csv", BD/"processed/country_monthly_imports_qc.csv")}
# 1 all five drivers present
need = {"USD_LKR": FX, "ONI": ONI, "RAINFALL": RAIN, "AUCTION_PRICE": PRICE, "BUYER_DEMAND": BUY_DIR+BUY_TOT, "target": [TARGET]}
R["drivers_present_in_common"] = {k: all(c in com.columns for c in v) for k, v in need.items()}
# 2 common == complete_F5 subset of full; 54 rows; coverage
sub = full[full["complete_F5"] == True]
try:
    pd.testing.assert_frame_equal(sub.reset_index(drop=True), com, check_dtype=False); R["common_equals_complete_F5_subset"] = True
except AssertionError as e: R["common_equals_complete_F5_subset"] = False; R["common_subset_diff"] = str(e)[:300]
R["n_rows_common"] = len(com); R["span"] = [com["month"].iloc[0], com["month"].iloc[-1]]
span = [im(i) for i in range(mi(R["span"][0]), mi(R["span"][1])+1)]
R["months_in_span"] = len(span); R["months_missing_in_span"] = [m for m in span if m not in set(com["month"])]
# 3 target + dates identical to four-driver candidate on common rows; base columns identical
f = four.set_index("month"); c = com.set_index("month")
R["target_identical_to_four_driver"] = bool(np.array_equal(f.loc[c.index, TARGET].values, c[TARGET].values))
R["dates_subset_of_four_driver"] = bool(set(c.index) <= set(f.index))
cols = [x for x in four.columns if x in com.columns and x != "month"]
R["base_columns_identical_on_common_rows"] = bool(f.loc[c.index, cols].astype(str).equals(c[cols].astype(str)))
R["four_driver_candidate_rows"] = len(four)
# 4 no missing / zero-filled model inputs on common rows
allf = sorted(set(F5_FULL)); R["nan_in_model_features_common"] = int(com[allf].isna().sum().sum())
R["empty_strings_in_model_features_common"] = int((com[allf].astype(str) == "").sum().sum())
R["zero_values_in_buyer_features"] = {k: int((com[k] == 0).sum()) for k in BUY_DIR+BUY_TOT}
R["target_nan"] = int(com[TARGET].isna().sum()); R["target_range_mn_kg"] = [float(com[TARGET].min()), float(com[TARGET].max())]
R["target_provenance_counts"] = com["target_provenance"].value_counts().to_dict()
R["rows_with_derived_target_inputs"] = com.loc[com["n_derived_target_inputs"] > 0, "month"].tolist()
# 5 independent re-derivation of B1 buyer features from the index + country-level release dates
idx = pd.read_csv(BD/"processed/buyer_demand_index.csv", keep_default_na=False, na_values=[""]).set_index("month")
imp = pd.read_csv(BD/"processed/country_monthly_imports_qc.csv", keep_default_na=False, na_values=[""])
usable = imp[(imp["usable"] == True) & imp["reporter"].isin(["TURKIYE", "AZERBAIJAN"])]
def rederive(o):
    lim = eom(o)
    for k in range(0, 10):
        m = im(mi(o)-k); win = [im(mi(m)-j) for j in range(6)]; ok = True; d = []; t = []; av = []
        for w in win:
            u = usable[usable["month"] == w]
            if len(u) != 4: ok = False; break      # 2 countries x 2 partners all usable
            av.append(u["comtrade_first_released"].max()[:10])
            d.append(u[u["partner"] == "SRI_LANKA"]["quantity_kg"].sum()); t.append(u[u["partner"] == "WORLD"]["quantity_kg"].sum())
        if not ok or max(av) > lim: continue
        return m, np.log(np.mean(d[:3])), np.log(np.mean(d[:3])/np.mean(d[3:])), np.log(np.mean(t[:3])), np.log(np.mean(t[:3])/np.mean(t[3:])), max(av)
    return None
bad = []; viol = []
for _, r in com.iterrows():
    z = rederive(r["origin_month"])
    if z is None: bad.append(r["month"]); continue
    m, a, b, c_, d_, av = z
    if m != r["buyer_B1_source_month"] or max(abs(a-r["buyer_B1_dir_log3"]), abs(b-r["buyer_B1_dir_logchg3"]), abs(c_-r["buyer_B1_tot_log3"]), abs(d_-r["buyer_B1_tot_logchg3"])) > 1e-9: bad.append(r["month"])
    if av != r["buyer_B1_first_available"]: bad.append(r["month"])
    # timing assertions straight from the data
    if r["buyer_B1_first_available"] > eom(r["origin_month"]): viol.append((r["month"], "buyer released after origin"))
    if mi(r["buyer_B1_source_month"]) > mi(r["origin_month"]): viol.append((r["month"], "buyer month after origin"))
    for k, lag in (("fx_source_month", 1), ("oni_source_month", 2), ("rain_source_month", 1), ("price_source_month", 1), ("y_source_month", Y_LAG)):
        if mi(r[k]) > mi(r["origin_month"])-lag+0: viol.append((r["month"], k))
R["buyer_rederivation_mismatches"] = sorted(set(bad)); R["timing_violations"] = viol
R["origin_equals_month_minus_12"] = bool(all(mi(r["month"])-mi(r["origin_month"]) == H for _, r in com.iterrows()))
# 6 every B1 component month behind the 54 rows is an OBSERVED Comtrade row (no synthetic)
need_months = set()
for _, r in com.iterrows():
    for j in range(6): need_months.add(im(mi(r["buyer_B1_source_month"])-j))
chk = imp[imp["month"].isin(need_months) & imp["reporter"].isin(["TURKIYE", "AZERBAIJAN"])]
R["components_all_observed_comtrade"] = bool((chk["provenance"] == "OBSERVED_COMTRADE_PREVIEW").all() and (chk["status"] == "OBSERVED").all() and (chk["usable"] == True).all())
R["component_months_checked"] = len(need_months)
R["buyer_any_revised_true_rows"] = int((com["buyer_B1_any_revised"] == True).sum())
R["buyer_staleness_months_counts"] = com["buyer_B1_staleness_months"].value_counts().sort_index().to_dict()
# 7 explanation of the 12 months missing from the span 2021-05..2026-10
expl = {}
for m in R["months_missing_in_span"]:
    row = full[full["month"] == m].iloc[0]; o = row["origin_month"]; lim = eom(o)
    if bool(row["complete_F4ref"]) is False:
        expl[m] = {"reason": "four-driver price features missing: World Bank 2023-07 price masked as suspect (feeds price_usd_latest for 2024-08 and price_usd_logchg_3m for 2024-08/2024-11)", "buyer_available": not pd.isna(row["buyer_B1_dir_log3"])}
    else:
        late = []
        for k in (0, 3, 6, 9):
            mm = im(mi(o)-k); win = [im(mi(mm)-j) for j in range(6)]
            late.append({"candidate_source_month": mm, "n_window_months_released_after_origin": int(sum(1 for w in win if str(idx.loc[w, "B1_first_available"]) > lim))})
        expl[m] = {"reason": "no 6-month window of Turkiye+Azerbaijan data within 9 months of the origin had been released by Comtrade at the origin", "origin": o, "diagnostic": late}
R["missing_months_explained"] = expl
json.dump(R, open(EXP/"dataset_verification_results.json", "w"), indent=1, default=str)
print(json.dumps({k: v for k, v in R.items() if k != "missing_months_explained"}, indent=1, default=str)[:4500])
