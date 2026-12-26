"""Tea Board Export table for 2011-08..2013-12 (history needed for lagged target features). Written to raw/export_pre2014/ (separate from the 2014+ files)."""
import json, re, sys, time
from common import *
AJAX = "https://srilankateaboard.lk/wp-admin/admin-ajax.php"
st, body = fetch("https://srilankateaboard.lk/tea-statistics/")
nonce = re.search(r'name="wpsecurity" value="([^"]+)"', body.decode("utf8", "ignore")).group(1)
out = RAW / "export_pre2014"; out.mkdir(exist_ok=True)
months = [f"{y}-{m:02d}" for y in (2011, 2012, 2013) for m in range(1, 13) if (y, m) >= (2011, 8)]
n = 0
for ym in months:
    f = out / f"{ym}.json"
    if not f.exists():
        s, b = fetch(AJAX, {"action": "ajaxteaprice", "selected_category": 1692, "req_type": "teaprice_data", "selected_year": ym, "wpsecurity": nonce})
        if s == 200 and b[:1] == b"{": f.write_bytes(b)
        else: print("FAILED", ym, s); continue
        time.sleep(0.25)
    n += 1
print(n, "/", len(months), "months")
log_source("TEA_EXPORT_QTY_KG", "Sri Lanka Tea Board - Export table 2011-08..2013-12 (history for lags)", AJAX, "POST (category=1692)", "raw/export_pre2014/*.json", 200, f"{n}/{len(months)} files")
