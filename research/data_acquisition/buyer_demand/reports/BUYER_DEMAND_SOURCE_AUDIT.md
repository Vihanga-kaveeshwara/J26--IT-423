# Buyer Demand - source audit (2026-12-26)

## Sources tested
| Source | Method | Result |
|---|---|---|
| UN Comtrade **public preview API** (no key) | `getDA` availability for 7 reporters x 154 months; `preview/C/M/HS` monthly imports HS 0902, partners World(0) + Sri Lanka(144), one request per month with all reporters | **Works.** 154 monthly requests, 0 errors, 0 HTTP 429. Several reporters and partners per request are accepted; only one period per request (API message: "Maximum number of periods for preview is 1"). Response row cap (500) was never approached (6-10 rows). Raw JSON and request log are kept in `raw/un_comtrade/`. |
| UN Comtrade **registered free API** | Not used | I have no subscription key and cannot register one for you; no key exists in the environment. It would not change the Iraq/Iran/UAE coverage result because `getDA` shows these datasets do not exist at monthly frequency, not that they are hidden by the preview limit. |
| UN Comtrade mirror data (Sri Lanka as reporter, annual exports) | 12 annual requests | Used **only for validation**, never as a feature (it is Sri Lanka's own export side, i.e. circular with the target). 2018 returned no rows. |
| ITC Trade Map | HTTP probe | 403 (account required). Not obtainable. |
| TurkStat, Azerbaijan stat committee, Iraq CBI/COSIT | HTTP probe of landing pages | Landing pages reachable; I did **not** find a machine-readable monthly tea-by-partner dataset in this bounded probe. TurkStat/Azerbaijan data are the same national sources that Comtrade republishes. |
| UAE FCSC, China customs | HTTP probe | 403 / 412 (blocked for automated access). |
| Iran customs/TPO, Russia FCS | HTTP probe | host unresolved / timeout. |
| World Bank WITS SDMX | HTTP probe | HTTP 400 for my query form; WITS is annual only in any case. Not pursued. |
(Probe log: `raw/other_official_sources/alternative_source_probes.csv`; script `scripts/download_alternative_sources.py`.)

## Facts established
- Monthly datasets exist in Comtrade for **Turkiye, Azerbaijan, Russia, China, UAE** only. **Iraq and Iran have no monthly dataset** (getDA monthly returns 0 records); annual datasets exist for some years. Both are among Sri Lanka's largest tea markets (Sri Lanka's mirror exports: Iraq 25-43 Mn kg/yr, Iran 30 Mn kg in 2014 falling to 6.5 in 2023).
- Reporting windows (monthly datasets published by Comtrade): Turkiye 2014-01..2026-08 (152), Azerbaijan 2014-01..2026-09 (153), China 2016-01..2024-12 (108), Russia 2014-01..2021-12 (96), UAE 2017-01..2019-12 (36).
- HS revisions in the data: H4 (to 2016), H5 (2017-2021), H6 (2022+), reporter-specific start months (Azerbaijan H5 from 2019-01, H6 from 2022-05). Tea 0902 is the same commodity across these revisions; revision-date effects were examined only descriptively (see VALIDATION). Classifications are recorded per observation, not silently merged.
- Comtrade release timestamps (first/last release per reporter-month) are published in `getDA` and are used for the availability rule.
- All values are the **latest revision** as of 2026-12-26; Comtrade preview exposes no vintages.

## Limits of this audit
Only the public preview was used; national databases were probed for reachability, not exhaustively mined. No claim is made that Iraq/Iran monthly import data do not exist at their national agencies.
