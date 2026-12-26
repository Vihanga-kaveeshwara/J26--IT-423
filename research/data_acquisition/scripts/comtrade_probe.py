import json, sys
from concurrent.futures import ThreadPoolExecutor
from common import *
REP = {"Turkiye": 792, "Iraq": 368, "Russia": 643, "Iran": 364, "UAE": 784, "Azerbaijan": 31, "China": 156, "SriLanka(reporter)": 144}
PERIODS = ["201501", "201801", "202001", "202206", "202401", "202506"]
def q(args):
    name, code, per, flow, partner = args
    u = f"https://comtradeapi.un.org/public/v1/preview/C/M/HS?reporterCode={code}&period={per}&cmdCode=0902&flowCode={flow}&partnerCode={partner}&includeDesc=true"
    s, b = fetch(u, timeout=60)
    try: d = json.loads(b); n = d.get("count"); rec = d["data"][0] if d.get("data") else None
    except Exception: return (name, per, flow, partner, s, "ERR", b[:60])
    return (name, per, flow, partner, s, n, (rec["qty"], rec["primaryValue"]) if rec else d.get("error"))
jobs = []
for n, c in REP.items():
    for p in PERIODS:
        if c == 144: jobs.append((n, c, p, "X", 0))
        else: jobs += [(n, c, p, "M", 144), (n, c, p, "M", 0)]
with ThreadPoolExecutor(4) as ex:
    for r in ex.map(q, jobs): print(r)
