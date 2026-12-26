"""Download Forbes & Walker (Colombo tea brokers) yearly PDFs: National Tea Sale Averages Summary and Sri Lanka Tea Exports Summary."""
import re, urllib.parse
from common import *
for page, sub, var, tag in [("statistics-national-tea-sales-averages-summary", "auction_price", "TEA_AUCTION_PRICE_LKR", "forbes_walker_national_sale_averages"),
                            ("statistics-exports-summary", "export", "TEA_EXPORT_QTY_KG", "forbes_walker_exports_summary"), ("statistics-exports-report", "export", "TEA_EXPORT_QTY_KG", "forbes_walker_exports_monthly_report")]:
    url = "https://www.forbestea.com/" + page
    st, b = fetch(url, timeout=60)
    h = b.decode("utf8", "ignore")
    pdfs = sorted(set(re.findall(r'["\'(](https://www\.forbestea\.com/pdf/[^"\')]*\.pdf)', h, re.I)))
    print(page, st, len(pdfs), "pdfs")
    for u in pdfs:
        name = urllib.parse.unquote(u.rsplit("/", 1)[1]).replace(" ", "_")
        rel = f"raw/{sub}/{tag}/{name}"; (ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
        s2, d = fetch(urllib.parse.quote(u, safe=":/"), timeout=90)
        if s2 == 200 and d[:4] == b"%PDF":
            (ROOT / rel).write_bytes(d); log_source(var, f"Forbes & Walker - {tag}", u, "GET", rel, s2)
        else:
            print("  FAIL", name, s2, d[:60])
