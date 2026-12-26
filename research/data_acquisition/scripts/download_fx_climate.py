"""Download USD/LKR (CBSL official workbooks + FRED/Fed G.5 verification) and NOAA ENSO indices (ONI, RONI)."""
from common import *

FILES = [
 ("exchange_rate", "USD_LKR", "CBSL - Monthly Average Exchange Rates (xlsx)", "https://www.cbsl.gov.lk/sites/default/files/cbslweb_documents/statistics/sheets/IF_Monthly_Average_Exchange_Rates.xlsx", "cbsl_monthly_average_exchange_rates.xlsx"),
 ("exchange_rate", "USD_LKR", "CBSL - End of the Month Exchange Rates (xlsx)", "https://www.cbsl.gov.lk/sites/default/files/cbslweb_documents/statistics/sheets/IF_End_of_the_Month_Exchange_Rates.xlsx", "cbsl_end_of_month_exchange_rates.xlsx"),
 ("exchange_rate", "USD_LKR", "CBSL - Buying & Selling Exchange Rates (xlsx)", "https://www.cbsl.gov.lk/sites/default/files/cbslweb_documents/statistics/sheets/IF_Buying_Selling_Exchange_Rates.xlsx", "cbsl_buying_selling_exchange_rates.xlsx"),
 ("exchange_rate", "USD_LKR", "CBSL exchange-rate landing page", "https://www.cbsl.gov.lk/en/rates-and-indicators/exchange-rates", "cbsl_exchange_rates_page.html"),
 ("exchange_rate", "USD_LKR", "FRED EXSLUS (Fed G.5), verification", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=EXSLUS", "fred_EXSLUS.csv"),
 ("exchange_rate", "USD_LKR", "FRED EXSLUS series metadata", "https://fred.stlouisfed.org/series/EXSLUS", "fred_EXSLUS_meta.html"),
 ("climate", "ONI", "NOAA CPC ONI table (ERSSTv5-based official table)", "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt", "noaa_cpc_oni.ascii.txt"),
 ("climate", "RONI", "NOAA CPC Relative ONI table", "https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt", "noaa_cpc_roni.ascii.txt"),
 ("climate", "ONI", "NOAA CPC ONI description page", "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/ONI_v5.php", "noaa_cpc_oni_v5_page.html"),
 ("climate", "RONI", "NOAA CPC RONI explanation page", "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/ONI_change.shtml", "noaa_cpc_oni_change_page.html"),
]
for sub, var, name, url, fn in FILES:
    to = 90 if "fred" in url else 60
    st, b = fetch(url, timeout=to, retries=2 if "fred" in url else 1)
    rel = f"raw/{sub}/{fn}"
    if st == 200 and len(b) > 100:
        (RAW / sub).mkdir(parents=True, exist_ok=True); (ROOT / rel).write_bytes(b); print("OK  ", fn, len(b))
        log_source(var, name, url, "GET", rel, st)
    else:
        print("FAIL", fn, st, b[:80]); log_source(var, name, url, "GET (FAILED)", "", st, f"download failed: {b[:120]!r}")
