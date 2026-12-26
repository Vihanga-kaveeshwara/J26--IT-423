"""Reachability / usability probes for alternative official sources of monthly tea imports (Iraq, Iran, UAE after 2019, Russia after 2021, China 2025+, Turkiye/Azerbaijan latest).
Writes raw/other_official_sources/alternative_source_probes.csv. A source is 'monthly-usable' only if it returned machine-readable monthly data without login."""
import csv, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; OUT = ROOT/"raw/other_official_sources"; OUT.mkdir(parents=True, exist_ok=True)
PROBES = [
 ("ITC Trade Map", "https://www.trademap.org/Index.aspx", "monthly import by partner, needs registered account"),
 ("TurkStat (TUIK) foreign-trade app", "https://biruni.tuik.gov.tr/disticaretapp/disticaret_ing.zul", "Turkiye monthly by country/GTIP, interactive app"),
 ("UAE FCSC", "https://fcsc.gov.ae/en-us/Pages/Statistics/Statistics-by-Subject.aspx", "UAE trade statistics"),
 ("China Customs stats", "http://stats.customs.gov.cn/", "China monthly trade database"),
 ("Azerbaijan State Statistics Committee", "https://stat.gov.az/source/trade/?lang=en", "Azerbaijan trade by commodity/country"),
 ("Iraq Central Bank", "https://www.cbi.iq/", "Iraq trade statistics"),
 ("Iraq COSIT", "https://cosit.gov.iq/en/", "Iraq Central Statistical Organization"),
 ("Iran Customs (IRICA)", "https://www.irica.gov.ir/", "Iran customs statistics"),
 ("Iran Trade Promotion Organization", "https://www.tpo.ir/", "Iran trade statistics"),
 ("Russia FCS", "https://customs.gov.ru/statistic", "Russia customs statistics"),
 ("WITS tradestats SDMX (annual only) UAE<-LKA", "https://wits.worldbank.org/API/V1/SDMX/V21/datasource/tradestats-trade/reporter/are/year/2022/partner/lka/product/090240/indicator/MPRT-TRD-VL", "annual HS6"),
 ("WITS tradestats SDMX (annual only) IRQ<-LKA", "https://wits.worldbank.org/API/V1/SDMX/V21/datasource/tradestats-trade/reporter/irq/year/2022/partner/lka/product/090240/indicator/MPRT-TRD-VL", "annual HS6"),
 ("UN Comtrade getDA Iraq/Iran any month (public)", "https://comtradeapi.un.org/public/v1/getDA/C/M/HS?reporterCode=368,364&period=202201,202301,202401", "monthly availability"),
 ("UN Comtrade getDA Iraq/Iran ANNUAL (public)", "https://comtradeapi.un.org/public/v1/getDA/C/A/HS?reporterCode=368,364&period=2019,2020,2021,2022,2023", "annual availability"),
]
rows = []
for name, u, note in PROBES:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=40); body = r.read(); code = r.status; head = body[:160].decode("utf8", "ignore").replace("\n", " ")
    except urllib.error.HTTPError as e: code, head = e.code, ""
    except Exception as e: code, head = "ERR", repr(e)[:100]
    rows.append([name, u, code, head, note])
with open(OUT/"alternative_source_probes.csv", "w", newline="", encoding="utf8") as f:
    w = csv.writer(f); w.writerow(["source", "url", "http_status", "first_bytes", "purpose"]); w.writerows(rows)
for r in rows: print(r[0], "->", r[2], r[3][:90])
