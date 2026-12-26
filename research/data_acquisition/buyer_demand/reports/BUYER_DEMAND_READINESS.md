# Buyer Demand readiness (2026-12-26)

## Outcome
Five-driver integration **succeeded for a restricted sample**; a full 154-month Buyer Demand series is **not possible** from the sources reachable here.
1. **Countries with usable data:** Turkiye (2016-01..2026-08), Azerbaijan (2014; 2019-01..2026-09), Russia (2014-2021), China (2016-2024), UAE (2017-2019). Iraq and Iran: none (no monthly Comtrade dataset).
2. **Periods obtained:** see COUNTRY_COVERAGE_REPORT. Direct (Sri Lanka) and total (World) imports, quantity and USD, are both stored for every observed reporter-month.
3. **Sources tested:** UN Comtrade public preview (worked), getDA (worked), mirror annual (validation), Trade Map (403), UAE FCSC (403), China customs (412), TurkStat/Azerbaijan/Iraq landing pages (reachable, no monthly tea-by-partner file found), Iran/Russia customs (unreachable), WITS (annual only, query failed). **Failed:** monthly Iraq/Iran (do not exist in Comtrade), UAE after 2019, Russia after 2021, China 2025+, Turkiye/Azerbaijan latest 1-2 months (not yet released).
4. **Five-driver experiment possible?** Yes, shorter: basket B1 (Turkiye+Azerbaijan), **54 rows 2021-05..2026-10** under the as-of release rule (69 rows 2020-12..2026-10 under fixed lag 6). B2 is retrospective only.
5. **Needed for full coverage:** monthly national import data for Iraq and Iran (not in Comtrade; would need their customs/statistics offices or a commercial trade-data provider such as ITC Trade Map with an account); a Comtrade registered key would speed downloads but would not create missing monthly data; first-published vintages (a Comtrade premium/bulk archive or periodic snapshots) to remove revision risk; clarification of why Turkiye reports only 30-55 percent of Sri Lanka's mirror exports.

## Readiness verdict
**Ready for exploratory, small-sample experimental comparison only** (F4ref vs F5 on the same 54 rows with rolling-origin validation). Not suitable for any production decision because: only 54 rows; the basket covers two markets that make up only 22-30 percent of Sri Lanka's mirror exports to the seven candidate markets in 2023-2025, while Iraq and Iran (30-38 percent) are absent; all 54 rows use data that Comtrade later revised (size of revision unknown); 12 of 66 months in the span are lost to release delays/price mask; buyer features correlate with the target only weakly-to-moderately in-sample (0.19-0.45 on levels), which proves nothing about forecasting.
No model was trained or promoted; production v1.3.0 and its pointer are untouched.
