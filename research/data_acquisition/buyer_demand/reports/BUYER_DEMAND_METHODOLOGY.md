# Buyer Demand index methodology

## Measures (kept separate)
- **DIRECT** = importer-reported HS 0902 quantity (kg) with partner = Sri Lanka (demand for Sri Lankan tea).
- **TOTAL** = same, partner = World (all origins; overall market demand).
- Quantity = Comtrade `qty` when the unit is kg, otherwise `netWgt`; the basis is recorded per row (Azerbaijan/Russia H4-era rows use net weight).
- Values (USD) are stored too (`DIRECT_VALUE_USD`), but quantity is primary because USD mixes price (already a separate driver).

## Baskets (fixed membership, no weights invented)
| Basket | Members | Months with all members usable |
|---|---|---|
| **B1** | Turkiye + Azerbaijan | 2019-01..2026-08 (92, contiguous) |
| **B2** | Turkiye + Russia + China | 2016-01..2021-12 (72, contiguous) |
Iraq, Iran: no monthly data. UAE (36 months, 2017-2019): too short for a basket. The Russia/China baskets end when those reporters stopped publishing.

Month valid only if **every member** is usable; otherwise blank (a changing country set is not allowed to masquerade as a level change).
Formulas (month m, basket members c): `DIRECT_QTY(m) = sum_c kg_direct(c,m)`, `TOTAL_QTY(m) = sum_c kg_total(c,m)`, `DIRECT_SHARE = DIRECT/TOTAL`. Summing kg is the volume-weighted aggregate: each market weighs by its actual import volume in the same month, with no external weights, no use of Sri Lanka's export shares, and no use of the target. A separately weighted index (e.g. fixed base-period export shares) was **not** built: base shares would have to come from Sri Lanka's export side (circular with the target) or from a period later than early forecast origins.

## Model features (per row, origin o = t-12)
Source month m* = latest month such that the 6-month window m*-5..m* is fully usable and each component was **first released by Comtrade on or before the last day of o**, with m* >= o-9. Features: `dir_log3` = ln(mean3 DIRECT), `dir_logchg3` = ln(mean3(m*)/mean3(m*-3)), `tot_log3`, `tot_logchg3` (diagnostic: `share3`). Windows of 3 months are used to dampen strong monthly volatility.
Sensitivity (`*_fixedlag6.csv`): ignore release dates, require m* <= o-6. For B2 this is **an assumption** that national data were obtainable earlier than Comtrade first-released them; not verified.

## Missing-data policy
No imputation, interpolation, zero-fill or annual-to-monthly allocation. Gaps stay blank; rows lacking features are excluded from five-driver subsets via `complete_F5`.

## Provenance
Every index value is DERIVED and listed in `processed/buyer_demand_index_provenance.csv` (members, formula, HS revision by member, first-available date, revised flag). Raw importer values are OBSERVED (importer-reported, via Comtrade). Nothing is ESTIMATED.
