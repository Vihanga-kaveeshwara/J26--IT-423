"""Query UN Comtrade public getDA (data availability, no key) for the 7 candidate reporters, monthly HS, 2014-01..2026-12.
Writes raw JSON per year and processed/buyer_demand_availability.csv (reporter x month: released?, classification, first/last release)."""
import json, time, urllib.request, urllib.error, csv
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
REP = {792:"TURKIYE",368:"IRAQ",364:"IRAN",643:"RUSSIA",784:"UAE",31:"AZERBAIJAN",156:"CHINA"}
B = "https://comtradeapi.un.org/public/v1/getDA/C/M/HS"
rows = {}
for y in range(2014, 2027):
    per = ",".join(f"{y}{m:02d}" for m in range(1, 13))
    raw = ROOT/"raw/un_comtrade"/f"getDA_{y}.json"
    if raw.exists(): d = json.loads(raw.read_text("utf8"))
    else:
        u = f"{B}?reporterCode={','.join(map(str,REP))}&period={per}"
        for i in range(6):
            try:
                d = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0"}), timeout=90).read()); break
            except urllib.error.HTTPError as e:
                if e.code == 429: time.sleep(30*(i+1)); continue
                raise
        raw.write_text(json.dumps(d), "utf8"); time.sleep(3)
    for x in d["data"]:
        rows[(x["reporterCode"], str(x["period"]))] = x
out = ROOT/"processed/buyer_demand_availability.csv"
with open(out, "w", newline="", encoding="utf8") as f:
    w = csv.writer(f); w.writerow(["reporter","month","comtrade_dataset_available","classification","total_records","first_released","last_released"])
    for rc, name in REP.items():
        for y in range(2014, 2027):
            for m in range(1, 13):
                if (y, m) > (2026, 10): continue
                x = rows.get((rc, f"{y}{m:02d}"))
                w.writerow([name, f"{y}-{m:02d}", bool(x), x and x["classificationCode"], x and x["totalRecords"], x and x["firstReleased"], x and x["lastReleased"]])
print("wrote", out)
