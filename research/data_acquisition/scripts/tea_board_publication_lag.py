"""Empirical Tea Board publication lag: monthly export PDFs on https://srilankateaboard.lk/tea-exports-volume/ sit under wp-content/uploads/YYYY/MM/ (upload month).
lag = upload month - statistics month. Evidence only for months with a PDF listed; the Tea Board does not publish exact release dates or vintages."""
import re, csv, statistics as st, calendar
from common import *
url = "https://srilankateaboard.lk/tea-exports-volume/"
s, b = fetch(url, timeout=60); h = b.decode("utf8", "ignore"); (RAW / "export" / "tea_exports_volume_page_2026-12-26.html").write_bytes(b)
log_source("TEA_EXPORT_QTY_KG", "Sri Lanka Tea Board - Tea Exports Volume page (monthly PDFs, upload month evidence)", url, "GET", "raw/export/tea_exports_volume_page_2026-12-26.html", s)
MN = {m: i for i, m in enumerate(calendar.month_name) if m}
rows = []
for up_y, up_m, label in re.findall(r'href="https?://[^"]*/wp-content/uploads/(\d{4})/(\d{2})/[^"]*"[^>]*>\s*Tea Exports\s+for the Month of\s+([A-Za-z]+\s+\d{4})', h):
    mon, yr = label.split(); yr = int(yr)
    if mon not in MN: continue
    lag = (int(up_y) * 12 + int(up_m)) - (yr * 12 + MN[mon]); rows.append((f"{yr}-{MN[mon]:02d}", f"{up_y}-{up_m}", lag))
rows.sort()
with open(REPORTS / "tea_board_publication_lag_evidence.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["statistics_month", "pdf_upload_month", "lag_months"]); w.writerows(rows)
lags = [r[2] for r in rows]
print("n", len(rows), rows[0][0] if rows else None, rows[-1][0] if rows else None)
if lags: print("lag months: min", min(lags), "median", st.median(lags), "mean", round(st.mean(lags), 2), "max", max(lags), "p90", sorted(lags)[int(.9 * len(lags))]); print({k: lags.count(k) for k in sorted(set(lags))})
