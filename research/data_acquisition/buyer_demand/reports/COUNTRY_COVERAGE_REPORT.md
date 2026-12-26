# Country coverage (target window 2014-01..2026-10, 154 months)

`observed` = a Comtrade row with a positive quantity; `usable` = observed and passed QC (see below). Missing months are blank in all datasets, never zero.

| Reporter | Partner | Observed months | Observed span | Usable months | Usable span |
|---|---|---:|---|---:|---|
| Turkiye | Sri Lanka (direct) | 152 | 2014-01..2026-08 | 128 | 2016-01..2026-08 |
| Turkiye | World (total) | 152 | 2014-01..2026-08 | 128 | 2016-01..2026-08 |
| Azerbaijan | Sri Lanka | 152 | 2014-01..2026-09 | 105 | 2014-01..2014-12, 2019-01..2026-09 |
| Azerbaijan | World | 151 | 2014-01..2026-09 | 105 | same |
| China | Sri Lanka / World | 108 / 108 | 2016-01..2024-12 | 108 / 108 | 2016-01..2024-12 |
| Russia | Sri Lanka | 96 | 2014-01..2021-12 | 96 | 2014-01..2021-12 |
| Russia | World | 78 (+18 rows without quantity) | 2014-10..2021-12 | 78 | 2014-10..2021-12 |
| UAE | Sri Lanka / World | 36 / 36 | 2017-01..2019-12 | 36 / 36 | 2017-01..2019-12 |
| Iraq | both | 0 | no monthly dataset | 0 | - |
| Iran | both | 0 | no monthly dataset | 0 | - |

Per-month matrix: `processed/country_monthly_imports.csv` (status per reporter x month x partner) and `processed/country_monthly_imports_qc.csv`; dataset availability: `processed/buyer_demand_availability.csv`; wide quantity/value tables: `direct_sri_lanka_demand.csv`, `total_market_demand.csv`.
Phase-1 had 52 Turkiye months; the 52 old values equal the new download (0 differences).

## QC exclusions (original rows retained; flagged `usable=False`)
1. **Azerbaijan 2015-01..2018-12 quantity:** implied unit value 14-226 USD/kg in 45 of 48 months (tea is 2-6 USD/kg); reported kg is 4-6 percent of Sri Lanka's mirror exports in 2015 and 2017 while 2019+ matches within 3-12 percent. Values (USD) look plausible but quantity is not; excluded as a block.
2. **Turkiye 2014-01..2015-12:** Turkiye-reported direct imports are 5.0 and 7.3 percent of Sri Lanka's own reported exports to Turkiye, versus 30-55 percent from 2016. Unit values are normal, so this is a capture break rather than a unit error. Excluded; unexplained cause.
3. **Unit-value rule** applied to all rows: usable only if USD/kg lies in [1, 12]. Only Azerbaijan triggered it.
Flagged but **kept**: Turkiye direct is only 30-55 percent of the mirror even after 2016 (likely partial capture, e.g. inward-processing regimes - not verified); China 2016-2017 reports 1.5-1.7x Sri Lanka's mirror exports (unresolved).
