"""Build processed/m1_real_data_training_candidate.csv (one row per TARGET month t, direct 12-month horizon: forecast origin o = t-12).
EVERY feature is computed only from source months m <= o - LAG[var]  (i.e. months t-k with k >= 12 + LAG[var]).
LAG (months, information available at the end of the origin month):
  y (Tea Board target) 3 : measured PDF upload lag median 2, p90 4, max 6 (reports/tea_board_publication_lag_evidence.csv); 2026-12-26 latest month online = 2026-10. 3 is a compromise, 6 = sensitivity.
  fx (CBSL monthly average) 1 : month-average cannot exist before the month ends.
  oni (NOAA 3-month centred) 2 : value for centred month m needs month m+1; latest table row on 2026-12-26 was centred 2026-10.
  rain (CHIRPS FINAL) 1 : README: final data typically complete during the third week of the following month. Preliminary files are NOT used (they differ from final by 18% on average).
  price (World Bank Pink Sheet) 1 : published at the start of the following month (file dated 2026-12-02 contains 2026-11).
Suspect/missing observations are masked to NaN (never replaced): WB 2023-07. Nothing is filled or interpolated."""
import csv, json, math, argparse
from series_loader import *
ap = argparse.ArgumentParser(); ap.add_argument("--y-lag", type=int, default=3); ap.add_argument("--out", default="m1_real_data_training_candidate.csv"); a = ap.parse_args()
LAG = dict(y=a.y_lag, fx=1, oni=2, rain=1, price=1)
H = 12
prov = {}
for r in csv.DictReader(open(PROC / "observation_provenance.csv")):
    prov[(r["variable"], r["month"])] = r
def series(var):
    return {m: float(r["value"]) for (v, m), r in prov.items() if v == var and r["value"] != "" and r["usable_in_candidate"] == "True"}
S = dict(y=series("TEA_EXPORT_QTY_KG"), fx=series("USD_LKR"), oni=series("ONI"), rain=series("RAINFALL_MM"), price=series("TEA_AUCTION_PRICE_USD"))
VAR = dict(y="TEA_EXPORT_QTY_KG", fx="USD_LKR", oni="ONI", rain="RAINFALL_MM", price="TEA_AUCTION_PRICE_USD")

def features(S, t, log=None):
    """Pure function of series S and target month t. `log` collects (var, source_month)."""
    def g(var, k):
        assert k >= H + LAG[var], (var, k)                    # availability rule
        m = add_months(t, -k); v = S[var].get(m)
        if log is not None: log.append((var, m, v is not None))
        return v
    f = {}
    y = [g("y", k) for k in (H + LAG["y"], H + LAG["y"] + 1, H + LAG["y"] + 2)]
    f["y_m%d" % (H + LAG["y"])], f["y_m%d" % (H + LAG["y"] + 1)], f["y_m%d" % (H + LAG["y"] + 2)] = [None if v is None else v / 1e6 for v in y]
    f["y_roll3_mean"] = sum(v for v in y) / 3 / 1e6 if all(v is not None for v in y) else None
    seas = [g("y", k) for k in (24, 36, 48)]
    # seasonal same-calendar-month terms (t-24, t-36, t-48); t-12 is not allowed by the availability rule when y-lag > 0
    f["y_seas_mean"] = (sum(v for v in seas if v is not None) / max(1, sum(v is not None for v in seas)) / 1e6) if any(v is not None for v in seas) else None
    f["y_seas_n_terms"] = sum(v is not None for v in seas)
    mo = int(t[5:]); f["cal_sin"], f["cal_cos"] = math.sin(2 * math.pi * mo / 12), math.cos(2 * math.pi * mo / 12)
    k0 = H + LAG["fx"]; x0, x3, x12 = g("fx", k0), g("fx", k0 + 3), g("fx", k0 + 12)
    f["fx_logchg_3m"] = math.log(x0 / x3) if x0 and x3 else None; f["fx_logchg_12m"] = math.log(x0 / x12) if x0 and x12 else None
    k0 = H + LAG["oni"]; o0, o3 = g("oni", k0), g("oni", k0 + 3)
    f["oni_latest"] = o0; f["oni_chg_3m"] = (o0 - o3) if o0 is not None and o3 is not None else None
    k0 = H + LAG["rain"]; r = [g("rain", k0 + i) for i in range(3)]
    f["rain_latest"] = r[0]; f["rain_3m_mean"] = sum(r) / 3 if all(v is not None for v in r) else None
    k0 = H + LAG["price"]; p0, p3 = g("price", k0), g("price", k0 + 3)
    f["price_usd_latest"] = p0; f["price_usd_logchg_3m"] = math.log(p0 / p3) if p0 and p3 else None
    return f

months = []
m = "2014-01"
while m <= "2026-10": months.append(m); m = add_months(m, 1)
CONFIG = json.load(open(ROOT / "processed/feature_configurations.json")) if (ROOT / "processed/feature_configurations.json").exists() else None
rows, leak_fail = [], []
for t in months:
    log = []; f = features(S, t, log)
    # poison test: replace every observation that is NOT allowed at the origin by an absurd value and require identical features
    poisoned = {v: {mm: (1e9 if mm > add_months(t, -(H + LAG[v])) else val) for mm, val in S[v].items()} for v in S}
    for v in S:                                              # also add poisoned values for months that are absent
        for k in range(0, H + LAG[v]): poisoned[v][add_months(t, -k)] = 1e9
    fp = features(poisoned, t)
    for k in f:
        if (f[k] is None) != (fp[k] is None) or (f[k] is not None and abs(f[k] - fp[k]) > 1e-9): leak_fail.append((t, k))
    yrow = prov[("TEA_EXPORT_QTY_KG", t)]
    derived_inputs = [(v, mm) for v, mm, ok in log if ok and v == "y" and prov.get((VAR[v], mm), {}).get("provenance_class") == "DERIVED"]
    masked_inputs = [(v, mm) for v, mm, ok in log if not ok and prov.get((VAR[v], mm), {}).get("exclusion_reason")]
    row = dict(month=t, origin_month=add_months(t, -H), target_y_mn_kg=float(yrow["value"]) / 1e6, target_provenance=yrow["provenance_class"], target_quality_flag=yrow["flags"],
               **f, n_derived_target_inputs=len(derived_inputs), n_masked_suspect_inputs=len(masked_inputs),
               fx_source_month=add_months(t, -(H + LAG["fx"])), oni_source_month=add_months(t, -(H + LAG["oni"])), rain_source_month=add_months(t, -(H + LAG["rain"])),
               price_source_month=add_months(t, -(H + LAG["price"])), y_source_month=add_months(t, -(H + LAG["y"])))
    rows.append(row)
CFG = {"baseline": ["y_m%d" % (H + LAG["y"]), "y_m%d" % (H + LAG["y"] + 1), "y_m%d" % (H + LAG["y"] + 2), "y_roll3_mean", "y_seas_mean", "y_seas_n_terms", "cal_sin", "cal_cos"]}
CFG["A"] = CFG["baseline"] + ["fx_logchg_3m", "fx_logchg_12m", "oni_latest", "oni_chg_3m"]
CFG["B"] = CFG["A"] + ["rain_latest", "rain_3m_mean"]
CFG["C"] = CFG["A"] + ["price_usd_latest", "price_usd_logchg_3m"]
for r in rows:
    for c, cols in CFG.items(): r[f"complete_{c}"] = all(r[k] is not None for k in cols)
cols = list(rows[0])
with open(PROC / a.out, "w", newline="") as fh:
    w = csv.DictWriter(fh, cols); w.writeheader()
    for r in rows: w.writerow({k: ("" if v is None else (round(v, 8) if isinstance(v, float) else v)) for k, v in r.items()})
json.dump(dict(lags_months=LAG, horizon=H, configs=CFG, rows=len(rows), leakage_poison_test_failures=leak_fail,
               complete_rows={c: sum(r[f"complete_{c}"] for r in rows) for c in CFG}), open(REPORTS / ("leakage_test_results_ylag%d.json" % LAG["y"]), "w"), indent=1)
print("rows", len(rows), "| poison-test failures:", leak_fail, "| complete rows:", {c: sum(r[f'complete_{c}'] for r in rows) for c in CFG})
print("rows with derived target inputs:", [r["month"] for r in rows if r["n_derived_target_inputs"]], "| rows with masked suspect inputs:", [r["month"] for r in rows if r["n_masked_suspect_inputs"]])
