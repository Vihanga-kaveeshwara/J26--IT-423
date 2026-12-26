"""Parse Forbes & Walker yearly summary PDFs (needs pypdf):
 - National Tea Sale Averages Summary -> TEA_AUCTION_PRICE_LKR_FW: monthly volume-weighted national Colombo-auction average (LKR/kg), row 'TOTAL'
 - Sri Lanka Tea Exports Summary      -> FW_EXPORT_TOTAL_KG: monthly 'TOTAL' of MONTHLY QUANTITY (kg)
Output processed/forbes_walker_monthly.csv. Header text is checked, nothing is guessed: months with fewer numbers than expected are left blank."""
import csv, glob, re
import pypdf
from common import *

def nums(line): return [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", line)]

price, qty = {}, {}
for f in sorted(glob.glob(str(RAW / "auction_price/forbes_walker_national_sale_averages/*.pdf"))):
    yr = int(re.search(r"SUMMARY_(\d{4})", f).group(1)); txt = pypdf.PdfReader(f).pages[0].extract_text()
    if f"MONTHLY ELEVATION AVERAGES {yr}" not in txt: print("unexpected layout", f); continue
    line = next((l for l in txt.splitlines() if l.strip().startswith("TOTAL")), None)
    v = nums(line) if line else []
    exp = 13 if yr < 2026 else 11      # 12 months + TODATE; 2026 covers Jan-Oct (+TODATE)
    if len(v) != exp: print("price", yr, "REJECTED: %d numbers on TOTAL row, expected %d (positional alignment not provable)" % (len(v), exp)); continue
    for m in range(1, exp): price[f"{yr}-{m:02d}"] = v[m - 1]
    print("price", yr, len(v), "numbers on TOTAL row: accepted")
for f in sorted(glob.glob(str(RAW / "export/forbes_walker_exports_summary/*.pdf"))):
    yr = int(re.search(r"SUMMARY_(\d{4})", f).group(1)); r = pypdf.PdfReader(f); txt = r.pages[0].extract_text()
    i = txt.find("MONTHLY QUANTITY"); seg = txt[i:] if i >= 0 else txt
    line = next((l for l in seg.splitlines() if l.strip().startswith("TOTAL")), None)
    v = nums(line) if line else []
    exp = 12 if yr < 2026 else 10
    if len(v) != exp: print("qty", yr, "REJECTED: %d numbers, expected %d" % (len(v), exp)); continue
    for m in range(1, exp + 1): qty[f"{yr}-{m:02d}"] = v[m - 1]
    print("qty", yr, len(v), "numbers on TOTAL row: accepted")
months = sorted(set(price) | set(qty))
with open(PROC / "forbes_walker_monthly.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["month", "TEA_AUCTION_PRICE_LKR_FW", "FW_EXPORT_TOTAL_KG", "definition"])
    for m in months: w.writerow([m, price.get(m, ""), qty.get(m, ""), "FW national tea sale average (LKR/kg, all Colombo auction sales, weighted by Forbes & Walker) ; FW export total = Tea Board 'Grand Total (Without RTD)' (exports + re-exports) in kg"])
print(len(price), "price months", min(price), max(price), "|", len(qty), "export months", min(qty), max(qty))
