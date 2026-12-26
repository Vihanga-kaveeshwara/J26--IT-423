"""Download Sri Lanka Tea Board monthly statistics (Export, Reexport, Sub District Price) via the site's own WordPress AJAX endpoint.
Usage: python download_tea_board.py [--start 2014-01] [--end 2026-10]
The page exposes a per-session nonce ('wpsecurity'); we read it from https://srilankateaboard.lk/tea-statistics/ first."""
import argparse, json, re, sys, time
from common import *

CATS = {"export": 1692, "reexport": 1789, "sub_district_price": 1982}
PAGE = "https://srilankateaboard.lk/tea-statistics/"
AJAX = "https://srilankateaboard.lk/wp-admin/admin-ajax.php"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--start", default="2014-01"); ap.add_argument("--end", default="2026-12")
    a = ap.parse_args()
    st, body = fetch(PAGE)
    m = re.search(r'name="wpsecurity" value="([^"]+)"', body.decode("utf-8", "ignore"))
    if st != 200 or not m: sys.exit(f"cannot read nonce (status {st})")
    nonce = m.group(1)
    (RAW / "export").mkdir(parents=True, exist_ok=True)
    (RAW / "export" / "tea_statistics_page.html").write_bytes(body)
    log_source("TEA_EXPORT_QTY_KG", "Sri Lanka Tea Board - Tea Statistics page", PAGE, "GET", "raw/export/tea_statistics_page.html", st)
    for name, cat in CATS.items():
        st, o = fetch(AJAX, {"action": "ajaxteaprice", "selected_category": cat, "req_type": "teaprice_category", "wpsecurity": nonce})
        months = re.findall(r'value="(\d{4}-\d{2})"', json.loads(o)["htmloptions"])
        months = [m for m in months if a.start <= m <= a.end]
        outdir = RAW / ("auction_price" if name == "sub_district_price" else "export") / name; outdir.mkdir(parents=True, exist_ok=True)
        n_ok = 0
        for ym in months:
            f = outdir / f"{ym}.json"
            if f.exists() and f.stat().st_size > 50: n_ok += 1; continue
            st, b = fetch(AJAX, {"action": "ajaxteaprice", "selected_category": cat, "selected_year": ym, "req_type": "teaprice_data", "wpsecurity": nonce})
            if st == 200 and b[:1] == b"{": f.write_bytes(b); n_ok += 1
            else: print("FAILED", name, ym, st)
            time.sleep(0.25)
        rel = f"raw/{outdir.parent.name}/{name}/*.json"
        log_source("TEA_EXPORT_QTY_KG" if name != "sub_district_price" else "TEA_AUCTION_PRICE_LKR", f"Sri Lanka Tea Board - {name}", AJAX, "POST (category=%d)" % cat,
                   rel, 200, f"{n_ok}/{len(months)} monthly JSON files, {a.start}..{a.end}; one JSON per month containing an HTML table")
        print(name, n_ok, "/", len(months))

main()
