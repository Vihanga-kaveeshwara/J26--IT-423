"""Throttled UN Comtrade *public preview* API client (no key; 1 period per request, <=500 rows, rate-limited -> HTTP 429)."""
import json, time, urllib.request, urllib.error
BASE = "https://comtradeapi.un.org/public/v1/preview/C/M/HS"

def get(reporter, period, flow="M", partner=144, cmd="0902", delay=6.0, max_wait_tries=8):
    u = f"{BASE}?reporterCode={reporter}&period={period}&cmdCode={cmd}&flowCode={flow}&partnerCode={partner}&includeDesc=true"
    for i in range(max_wait_tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=90)
            d = json.loads(r.read()); time.sleep(delay); return 200, d
        except urllib.error.HTTPError as e:
            body = e.read()[:200]
            if e.code == 429: time.sleep(45 + 15 * i); continue
            time.sleep(delay); return e.code, {"error": body.decode("utf8", "ignore")}
        except Exception as e:
            time.sleep(10); last = repr(e)
    return 429, {"error": "rate limited after retries"}
