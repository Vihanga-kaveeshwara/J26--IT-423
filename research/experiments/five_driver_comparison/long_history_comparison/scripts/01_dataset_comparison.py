"""Dataset and sample comparison: hashes, row counts per origin, row identity, availability rule checks. Read-only."""
from lh_common import *
res = {}
L = load(FOUR).set_index("month", drop=False); R = load(FIVE_COMMON).set_index("month", drop=False); L6 = load(FOUR_L6)
res["hashes"] = {str(p.name): sha(p) for p in [FOUR, FIVE_COMMON, FOUR_L6, EXPDIR/"predictions.csv"]}
res["long"] = dict(rows=len(L), first=L.month.min(), last=L.month.max(), F4_complete_rows=int(L[F4+[TARGET]].notna().all(axis=1).sum()), F4_incomplete_months=L.month[L[F4].isna().any(axis=1)].tolist(),
                   seas_n_terms=L.y_seas_n_terms.value_counts().sort_index().to_dict(), target_provenance=L.target_provenance.value_counts().to_dict(),
                   rows_with_derived_target_inputs=L.month[L.n_derived_target_inputs > 0].tolist(), rows_with_masked_inputs=L.month[L.n_masked_suspect_inputs > 0].tolist())
res["restricted"] = dict(rows=len(R), first=R.month.min(), last=R.month.max(), buyer_features_missing=int(R[BUY_DIR].isna().sum().sum()))
res["restricted_subset_of_long"] = bool(set(R.month) <= set(L.month))
sh = [c for c in L.columns if c in R.columns and c not in ("month",)]
Ls = L.loc[R.month, sh]; Rs = R[sh]
diff = {}
for c in sh:
    a, b = Ls[c], Rs[c]
    if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b): ok = np.allclose(a.astype(float).fillna(-9e9), b.astype(float).fillna(-9e9), atol=1e-9)
    else: ok = (a.astype(str) == b.astype(str)).all()
    if not ok: diff[c] = "DIFFERS"
res["shared_columns_compared"] = len(sh); res["shared_columns_that_differ_on_common_rows"] = diff
res["target_identical_on_common_rows"] = bool(np.allclose(Ls[TARGET].astype(float), Rs[TARGET].astype(float)))
res["missing_months_in_common54_vs_long_since_2021-05"] = sorted(set(L.month[L.month >= "2021-05"])-set(R.month))
rows = []
for t in TEST_MONTHS:
    Lt = complete(admissible(L.reset_index(drop=True), t), F4); Lb = admissible(L.reset_index(drop=True), t); Rt = admissible(R.reset_index(drop=True), t)
    rows.append(dict(target_month=t, n_long_BASE=len(complete(Lb, BASE)), n_long_F4=len(Lt), n_restricted=len(Rt), ratio=len(Lt)/len(Rt), long_first=Lt.month.min(), restricted_first=Rt.month.min(), last_admissible=Rt.month.max(),
                     long_mean=Lt[TARGET].mean(), restricted_mean=Rt[TARGET].mean(), long_share_2014_2019=(Lt.month <= "2019-12").mean(), test_row_in_long=t in L.index, test_row_in_restricted=t in R.index,
                     test_row_F4_complete=bool(L.loc[t, F4].notna().all())))
S = pd.DataFrame(rows); S.to_csv(LH/"training_sample_by_origin.csv", index=False)
res["sample_sizes"] = dict(long_F4_min=int(S.n_long_F4.min()), long_F4_max=int(S.n_long_F4.max()), restricted_min=int(S.n_restricted.min()), restricted_max=int(S.n_restricted.max()), ratio_min=float(S.ratio.min()), ratio_max=float(S.ratio.max()),
                           all_test_rows_in_both=bool(S.test_row_in_long.all() and S.test_row_in_restricted.all() and S.test_row_F4_complete.all()))
# availability-rule audit: every row's declared source months obey the lags; target source = month-15
v = {}
for nm, df in [("long", L), ("restricted", R)]:
    k_y = df.apply(lambda r: mi(r.month)-mi(r.y_source_month), axis=1); k_fx = df.apply(lambda r: mi(r.month)-mi(r.fx_source_month), axis=1); k_o = df.apply(lambda r: mi(r.month)-mi(r.oni_source_month), axis=1)
    k_r = df.apply(lambda r: mi(r.month)-mi(r.rain_source_month), axis=1); k_p = df.apply(lambda r: mi(r.month)-mi(r.price_source_month), axis=1)
    v[nm] = dict(target_lag_k=sorted(set(k_y)), fx_k=sorted(set(k_fx)), oni_k=sorted(set(k_o)), rain_k=sorted(set(k_r)), price_k=sorted(set(k_p)), origin_is_month_minus_12=bool(all(mi(r.month)-mi(r.origin_month) == 12 for r in df.itertuples())))
res["availability_audit"] = v
res["lag6_candidate"] = dict(rows=len(L6), extra_cols=[c for c in L6.columns if c not in L.columns], target_lag_k=sorted(set(L6.apply(lambda r: mi(r.month)-mi(r.y_source_month), axis=1))))
(LH/"dataset_comparison_results.json").write_text(json.dumps(res, indent=2, default=str)); print(json.dumps(res, indent=1, default=str)); print(S.iloc[[0, 6, 12, 21]].round(2).to_string())
