"""Observation-level provenance (long format) -> processed/observation_provenance.csv  (+ provenance_summary.csv).
Original source values are NEVER modified here. Classes: ORIGINAL (value exactly as published), DERIVED (computed by us from published components/pixels),
MANUALLY_TRANSCRIBED (read by a person from a document; needs source document+page via processed/provenance_manual_overrides.csv), ESTIMATED (value estimated/imputed by us),
UNAVAILABLE (no value). `provider_modelled` marks values that are model/satellite estimates produced by the data provider (not by us).
`usable_in_candidate` is False only for documented exclusions (the original value stays in the `value` column)."""
import csv, statistics as st
from series_loader import *
tgt = target(); fx = cbsl_usd(RAW / "exchange_rate/cbsl_monthly_average_exchange_rates.xlsx"); fed = fred(RAW / "exchange_rate/fred_EXSLUS_retrieved_2026-12-24.csv")
oni = noaa(RAW / "climate/noaa_cpc_oni.ascii.txt", True); rain = rainfall(); wb = wb_colombo(RAW / "auction_price/worldbank_pink_sheet_monthly.xlsx")
fw = {r["month"]: r for r in csv.DictReader(open(PROC / "forbes_walker_monthly_v2.csv"))}
prelim = {r["month"]: r for r in csv.DictReader(open(REPORTS / "chirps_final_vs_prelim.csv"))} if (REPORTS / "chirps_final_vs_prelim.csv").exists() else {}
wb_sub = {r["month"]: r for r in csv.DictReader(open(PROC / "auction_price_monthly.csv"))}
manual = {}
mo = PROC / "provenance_manual_overrides.csv"
if mo.exists():
    for r in csv.DictReader(open(mo)):
        if r.get("variable") and not r["variable"].startswith("#"): manual[(r["variable"], r["month"])] = r
months = []
m = "2011-08"
while m <= "2026-11": months.append(m); m = add_months(m, 1)
rows = []
def add(var, m, value, cls, usable=True, reason="", src="", method="", corro="", flags="", provider_modelled=False):
    key = (var, m)
    if key in manual:
        r = manual[key]; value, cls, src, method = float(r["value"]), "MANUALLY_TRANSCRIBED", f"{r['source_document']} p.{r['page']}", "manual transcription"
    rows.append(dict(variable=var, month=m, value="" if value is None else value, provenance_class=cls if value is not None else "UNAVAILABLE", usable_in_candidate=usable and value is not None,
                     exclusion_reason=reason, source_ref=src, method=method, corroboration=corro, flags=flags, provider_modelled=provider_modelled))
for m in months:
    t = tgt.get(m)
    if t:
        tot = float(t["TEA_EXPORT_QTY_KG"]); pub = t["target_basis"] == "published_total"
        fwv = fw.get(m, {}).get("FW_EXPORT_TOTAL_KG", "")
        grand = float(t["TB_GRAND_TOTAL_KG"]) if t["TB_GRAND_TOTAL_KG"] else (tot + float(t["TEA_REEXPORT_QTY_KG"]) if t["TEA_REEXPORT_QTY_KG"] else None)
        if fwv and grand: d = abs(float(fwv) / grand - 1) * 100; corro = f"F&W total vs Tea Board exports+re-exports: {d:.3f}% diff"
        elif t["identity_abs_diff_kg"] != "": corro = f"Tea Board identity exports+reexports=grand: {t['identity_abs_diff_kg']} kg diff"
        else: corro = "none"
        add("TEA_EXPORT_QTY_KG", m, tot, "ORIGINAL" if pub else "DERIVED", src=t["source_file"],
            method="published 'Total Exports (Without RTD)'" if pub else "sum of published package-level rows (Tea Board total row blank); not imputed", corro=corro,
            flags="" if pub else "derived_total_row_blank")
    else: add("TEA_EXPORT_QTY_KG", m, None, "")
    add("USD_LKR", m, fx.get(m), "ORIGINAL", src="raw/exchange_rate/cbsl_monthly_average_exchange_rates.xlsx", method="CBSL monthly average, USD",
        corro=(f"Fed G.5 diff {abs(fx[m] / fed[m] - 1) * 100:.2f}%" if m in fx and m in fed else "none"))
    add("ONI", m, oni.get(m), "ORIGINAL", src="raw/climate/noaa_cpc_oni.ascii.txt", method="NOAA CPC ONI, centred-month key; overlapping 3-month mean", corro="none (single official source)", flags="overlapping_3m_mean")
    if m >= "2012-01":
        pv = prelim.get(m); fl = f"prelim_vs_final_pct={pv['prelim_vs_final_pct']}" if pv and pv.get("prelim_vs_final_pct") else ""
        add("RAINFALL_MM", m, rain.get(m), "DERIVED", src="raw: CHIRPS v3.0 final monthly GeoTIFF (Range-read) + raw/rainfall/geoBoundaries-LKA-ADM2.geojson", method="unweighted mean of 592 pixels in 9 tea districts",
            corro="none", flags=fl, provider_modelled=True)
    v = wb.get(m); bad = (m == "2023-07")
    add("TEA_AUCTION_PRICE_USD", m, v, "ORIGINAL", usable=not bad, reason=("suspect: 2.48 vs 3.23/3.58 neighbours; Forbes&Walker implies about 3.17 and Tea Board sub-district mean is continuous; value not replaced, only masked in the candidate" if bad else ""),
        src="raw/auction_price/worldbank_pink_sheet_monthly.xlsx", method="World Bank Pink Sheet 'Tea, Colombo' (weekly-quote mean, secondary compilation)",
        corro=("conflicts with Forbes&Walker (-27.7%) and Tea Board" if bad else "none"), flags="suspect" if bad else "")
    if "2014-01" <= m <= "2026-10":
        f = fw.get(m)
        st_ = f["price_status"] if f else "NOT_IN_SOURCE"
        add("TEA_AUCTION_PRICE_LKR_FW", m, float(f["TEA_AUCTION_PRICE_LKR_FW"]) if f and f["TEA_AUCTION_PRICE_LKR_FW"] else None, "ORIGINAL", usable=False,
            reason="not used in candidate: 14 months unavailable (2014 not published; 2016-05/06 'N/A' in source)", src="raw/auction_price/forbes_walker_national_sale_averages/*.pdf", method="F&W national tea sale average (LKR/kg), TOTAL row", flags=("" if st_ == "ORIGINAL" else st_))
with open(PROC / "observation_provenance.csv", "w", newline="") as f:
    w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
cnt = {}
for r in rows: cnt[(r["variable"], r["provenance_class"], r["usable_in_candidate"])] = cnt.get((r["variable"], r["provenance_class"], r["usable_in_candidate"]), 0) + 1
with open(PROC / "provenance_summary.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["variable", "provenance_class", "usable_in_candidate", "n"]); [w.writerow([*k, v]) for k, v in sorted(cnt.items())]
for k, v in sorted(cnt.items()): print(k, v)
