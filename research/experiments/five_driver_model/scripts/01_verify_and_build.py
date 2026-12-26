"""Verify the primary five-driver dataset and build/validate horizon datasets. Read-only on inputs; writes data/ and verification JSON inside five_driver_model/."""
from fd_lib import *
res = {}; P = load(PRIMARY); C = load(CAND); fs = fsets(12)
res["hashes"] = {p.name: sha(p) for p in [PRIMARY, CAND, PROV, BIDX]}
res["primary"] = dict(rows=len(P), first=P.month.min(), last=P.month.max(), complete_F5_rows=int(P.complete_F5.astype(str).eq("True").sum()), complete_F4ref_rows=int(P.complete_F4ref.astype(str).eq("True").sum()), buyer_nonnull=int(P[fs["BUY"][0]].notna().sum()))
Pc = P[P.complete_F5.astype(str) == "True"]
res["all_five_drivers_present_in_complete_rows"] = {g: bool(Pc[fsets(12)[g]].notna().all().all()) for g in DRIVER_GROUPS}
res["no_nan_inf_zero_buyer_in_complete_rows"] = dict(nan=int(Pc[fs["F5"]].isna().sum().sum()), inf=int(np.isinf(Pc[fs["F5"]].to_numpy(float)).sum()), buyer_exact_zero=int((Pc[fs["BUY"]] == 0).sum().sum()))
months_ok = all(mi(r.origin_month) == mi(r.month)-12 for r in P.itertuples()) and P.month.is_unique and list(P.month) == [im(i) for i in range(mi("2014-01"), mi("2026-10")+1)]
res["dates_valid_continuous_unique_origin_is_month_minus_12"] = bool(months_ok)
merged = pd.read_csv(ACQ/"processed/m1_real_data_merged.csv").set_index("month"); res["target_equals_TeaBoard_merged_series_max_abs_diff_Mnkg"] = float((P.set_index("month").target_y_mn_kg-merged.TEA_EXPORT_QTY_KG/1e6).abs().max())
sh = [c for c in C.columns if c in P.columns and c != "month"]; d = {}
for c in sh:
    a, b = C[c], P[c]
    ok = np.allclose(a.astype(float).fillna(-9e9), b.astype(float).fillna(-9e9), atol=1e-9) if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b) else (a.astype(str) == b.astype(str)).all()
    if not ok: d[c] = "DIFFERS"
res["four_driver_candidate_cross_check"] = dict(shared_columns=len(sh), differing=d)
# timing audit on complete rows
v = []
for r in Pc.itertuples():
    if r.buyer_B1_first_available > eom(r.origin_month): v.append((r.month, "buyer released after origin"))
    if not (mi(r.origin_month)-mi(r.buyer_B1_source_month) in range(0, 10)): v.append((r.month, "buyer stale >9"))
    for col, lag in [("fx_source_month", 13), ("oni_source_month", 14), ("rain_source_month", 13), ("price_source_month", 13), ("y_source_month", 15)]:
        if mi(r.month)-mi(getattr(r, col)) != lag: v.append((r.month, col))
res["timing_violations"] = v; res["buyer_staleness_counts"] = Pc.buyer_B1_staleness_months.astype(int).value_counts().sort_index().to_dict(); res["buyer_any_revised_rows"] = int(Pc.buyer_B1_any_revised.astype(str).eq("True").sum())
# independent rebuild at h=12 must reproduce the primary dataset exactly (features, buyer features, flags)
S, tgt = load_series(); bS = buyer_series(); R12 = build_dataset(12, S, tgt, bS).set_index("month"); P2 = P.set_index("month"); mism = {}
for c in fs["F5"]:
    a = pd.to_numeric(R12[c], errors="coerce").astype(float).fillna(-9e9); b = pd.to_numeric(P2[c], errors="coerce").astype(float).fillna(-9e9)
    if not np.allclose(a, b, atol=1e-8): mism[c] = int((~np.isclose(a, b, atol=1e-8)).sum())
res["builder_reproduces_primary_h12"] = dict(feature_columns_compared=len(fs["F5"]), mismatching_columns=mism, complete_F5_identical=bool((R12.complete_F5.values == (P2.complete_F5.astype(str) == "True").values).all()),
                                           staleness_identical=bool((pd.to_numeric(R12.buyer_B1_staleness_months, errors="coerce").fillna(-1).values == pd.to_numeric(P2.buyer_B1_staleness_months, errors="coerce").fillna(-1).values).all()))
# poison test on the buyer rule: every Comtrade observation released after the origin replaced by 1e9 must not change features
bad = 0
for o in sorted(set(R12.origin_month)):
    a = buyer_features(o, bS); b = buyer_features(o, buyer_series(poison_after=eom(o)))
    if (a is None) != (b is None) or (a and any(abs(a[k]-b[k]) > 1e-12 for k in ("buyer_B1_dir_log3", "buyer_B1_dir_logchg3"))): bad += 1
res["buyer_release_poison_test_origins_failed"] = bad
# horizon datasets (derived by the validated builder; the primary file is NOT overwritten)
hz = {}
for h in (12, 6, 3):
    D = build_dataset(h, S, tgt, bS); D.to_csv(FD/f"data/five_driver_dataset_B1_h{h}.csv", index=False); f = fsets(h)
    hz[h] = dict(rows=len(D), complete_BASE=int(D.complete_BASE.sum()), complete_F4=int(D.complete_F4.sum()), complete_F5=int(D.complete_F5.sum()), first_F5=D.month[D.complete_F5].min(), last_F5=D.month[D.complete_F5].max(), sha256=sha(FD/f"data/five_driver_dataset_B1_h{h}.csv")[:16],
                 months_with_buyer_but_not_F4=D.month[D.buyer_B1_dir_log3.notna() & ~D.complete_F4].tolist(), max_staleness=int(D.buyer_B1_staleness_months.dropna().max()) if D.buyer_B1_staleness_months.notna().any() else None)
res["horizon_datasets"] = hz
(FD/"dataset_verification_results.json").write_text(json.dumps(res, indent=1, default=str)); print(json.dumps(res, indent=1, default=str))
