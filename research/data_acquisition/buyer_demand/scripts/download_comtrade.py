"""Resumable UN Comtrade *public preview* downloader (no API key). One request per month covering all candidate reporters and
partners World(0) + Sri Lanka(144), HS 0902, imports, aggregated mot/customs. Caches raw JSON per month, logs every request,
exponential backoff on 429/5xx, never repeats a successfully cached month."""
import json, time, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT/"raw/un_comtrade/preview_months"; CACHE.mkdir(parents=True, exist_ok=True)
LOG = ROOT/"raw/un_comtrade/request_log.jsonl"
REPORTERS = "792,368,364,643,784,31,156"
BASE = "https://comtradeapi.un.org/public/v1/preview/C/M/HS"
def months():
    for y in range(2014, 2027):
        for m in range(1, 13):
            if (y, m) <= (2026, 10): yield f"{y}{m:02d}"
def log(rec):
    rec["utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(LOG, "a", encoding="utf8") as f: f.write(json.dumps(rec)+"\n")
def fetch(p, max_tries=7):
    u = f"{BASE}?reporterCode={REPORTERS}&period={p}&cmdCode=0902&flowCode=M&partnerCode=0,144&motCode=0&customsCode=C00&partner2Code=0&includeDesc=true"
    for i in range(max_tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0"}), timeout=120)
            d = json.loads(r.read()); log({"period":p,"status":200,"rows":d.get("count")}); return d
        except urllib.error.HTTPError as e:
            body = e.read()[:300].decode("utf8","ignore"); log({"period":p,"status":e.code,"body":body,"try":i})
            if e.code in (429,500,502,503,504): time.sleep(min(600, 30*2**i)); continue
            return None  # non-retryable (400 etc): do not hammer
        except Exception as e:
            log({"period":p,"status":"exc","err":repr(e),"try":i}); time.sleep(min(300, 15*2**i))
    return None
if __name__ == "__main__":
    failed = []
    for p in months():
        f = CACHE/f"{p}.json"
        if f.exists(): continue
        d = fetch(p)
        if d is None: failed.append(p); continue
        f.write_text(json.dumps(d), "utf8"); time.sleep(8)
    print("failed periods:", failed)
