"""UN Comtrade public-preview download of monthly HS 0902 (tea) imports for importers that report monthly data.
Resumable: every response (including empty ones) is appended to raw/buyer_demand/comtrade_cache.jsonl and skipped on re-run.
Public preview API: no key, 1 period per request, throttled (HTTP 429 -> back off). For full coverage register for a free Comtrade key."""
import json, sys, threading
from concurrent.futures import ThreadPoolExecutor
from common import *
from comtrade_lib import get
REP = {"Turkiye": 792, "China": 156, "Azerbaijan": 31}
CACHE = RAW / "buyer_demand/comtrade_cache.jsonl"
START, END = "2014-01", "2026-10"
months = []
y, m = int(START[:4]), int(START[5:])
while f"{y}-{m:02d}" <= END: months.append(f"{y}{m:02d}"); m += 1; y, m = (y + 1, 1) if m == 13 else (y, m)
done = set()
if CACHE.exists():
    for l in open(CACHE):
        d = json.loads(l); done.add((d["reporter"], d["period"], d["partner"]))
lock = threading.Lock()
jobs = [(n, c, p, part) for part in (144, 0) for n, c in REP.items() for p in months if (c, p, part) not in done]
print(len(jobs), "requests to make", flush=True)
def work(j):
    n, c, p, part = j
    s, d = get(c, p, "M", part, delay=5)
    if s == 429: print("gave up (429)", j, flush=True); return
    rec = {"reporter": c, "reporter_name": n, "period": p, "partner": part, "http": s, "retrieved_utc": now_utc(),
           "count": d.get("count") if isinstance(d, dict) else None, "data": d.get("data") if isinstance(d, dict) else None, "error": d.get("error") if isinstance(d, dict) else None}
    with lock:
        with open(CACHE, "a") as f: f.write(json.dumps(rec) + "\n")
with ThreadPoolExecutor(2) as ex: list(ex.map(work, jobs))
print("finished", flush=True)
