# Fed G.5 source verification (retrieved 2026-12-24, direct from federalreserve.gov)
Primary pages saved here with sha256 (SHA256SUMS.txt): current G.5 release (Nov 2026), G.5 release of 2014-11-03.
Methodology statement (verbatim, both pages): "Averages are based on daily noon buying rates for cable transfers in New York City certified for customs purposes by the Federal Reserve Bank of New York." Table title: "Monthly (Rates in currency units per U.S. dollar ...) ... average rates of exchange in <MONTH>".
=> G.5 values are MONTHLY AVERAGES of daily noon buying rates (confirmed from the primary source; earlier report relied on search snippets).
Cross-check of FRED `EXSLUS` file used in `fx_fed_g5_exslus_2000_2026.csv` vs Fed primary SRI LANKA RUPEE row:
 2014-10 130.5618 = 130.5618; 2014-09 130.2562 = 130.2562; 2014-08 130.1748 = 130.1748;
 2026-11 332.5632 = 332.5632; 2026-10 331.4029 = 331.4029; 2026-09 329.4748 = 329.4748 (exact matches, 6 of 6).
Residual uncertainty: (1) only 6 months compared with the primary page (FRED is a mirror of the Fed series); (2) the noon-NY rate is a US-market reference, not CBSL's official rate; (3) series definition is in 'rupees per USD'; features use log-changes.
