"""Mirror-trade validation data (NOT used as features): Sri Lanka's reported ANNUAL exports of HS 0902 to the candidate importers,
UN Comtrade public preview, cached per year. Used only to check importer-reported direct-import levels."""
import json, time, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; C = ROOT/"raw/un_comtrade/mirror_annual"; C.mkdir(parents=True, exist_ok=True)
for y in range(2014, 2026):
    f = C/f"{y}.json"
    if f.exists(): continue
    u = f"https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=144&period={y}&cmdCode=0902&flowCode=X&partnerCode=792,31,643,156,784,368,364&motCode=0&customsCode=C00&partner2Code=0"
    for i in range(6):
        try:
            d = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0"}), timeout=90).read()); f.write_text(json.dumps(d), "utf8"); break
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(30*2**i); continue
            print(y, e.code); break
    time.sleep(8)
