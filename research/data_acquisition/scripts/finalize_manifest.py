"""Add rows for sources fetched by scripts that do not log themselves, and write raw/SHA256SUMS.txt for every raw file."""
from common import *
import hashlib
log_source("RAINFALL_MM", "UCSB CHC CHIRPS v3.0 monthly global GeoTIFF (HTTP Range subset, rows 1000-1090)", "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/tifs/chirps-v3.0.YYYY.MM.tif", "GET Range (155 files 2014-01..2026-11)", "", 206,
           "scripts/process_rainfall.py reads only the Sri Lanka rows; Last-Modified per month stored in processed/rainfall_monthly.csv")
log_source("BUYER_DEMAND", "UN Comtrade public preview API, HS 0902, reporter=Turkiye, partner=Sri Lanka", "https://comtradeapi.un.org/public/v1/preview/C/M/HS", "GET (1 period/request)", "raw/buyer_demand/comtrade_cache.jsonl", 200,
           "52 monthly responses 2014-01..2018-05 only; run stopped (rate limit ~1 request/min). Probe responses in comtrade_probe*.log")
log_source("USD_LKR", "FRED EXSLUS (prior download 2026-12-24 reused; 2026-12-26 re-download timed out)", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=EXSLUS", "reused earlier local copy", "raw/exchange_rate/fred_EXSLUS_retrieved_2026-12-24.csv", "n/a (timeout)",
           "copied from ml-service/training/dataset_candidates/m1_v1_4_0_drivers_v1/raw/fred_g5_EXSLUS.csv")
with open(RAW / "SHA256SUMS.txt", "w") as f:
    for p in sorted(RAW.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.txt": f.write(f"{sha256(p)}  {p.relative_to(ROOT).as_posix()}\n")
print(sum(1 for _ in open(RAW / "SHA256SUMS.txt")), "raw files hashed")
