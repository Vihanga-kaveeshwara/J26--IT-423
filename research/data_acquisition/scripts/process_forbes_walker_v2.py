"""Forbes & Walker summaries, stricter parser (does NOT overwrite processed/forbes_walker_monthly.csv) -> processed/forbes_walker_monthly_v2.csv
Fixes vs v1: (a) tokenises the TOTAL row on whitespace so explicit 'N/A' cells keep positions provable (2016 price row: May/Jun = N/A in the source);
(b) verifies the header year INSIDE each PDF (the file named ..._2015_... contains 2025 data and is rejected for 2015);
(c) tokens that are not valid numbers (e.g. '20,473.408') are recorded as MALFORMED and excluded, never coerced. Needs pypdf."""
import csv, glob, re
import pypdf
from common import *
NUMOK = re.compile(r"^\d{1,3}(,\d{3})+$|^\d+$")           # export quantities
PRICEOK = re.compile(r"^\d+\.\d{2}$")                      # LKR/kg with 2 decimals
def row_tokens(txt, marker="TOTAL", after=None):
    seg = txt[txt.find(after):] if after and after in txt else txt
    line = next((l for l in seg.splitlines() if l.strip().startswith(marker)), None)
    return line.split()[1:] if line else []
price, qty, notes = {}, {}, []
for f in sorted(glob.glob(str(RAW / "auction_price/forbes_walker_national_sale_averages/*.pdf"))):
    fy = int(re.search(r"SUMMARY_(\d{4})", f).group(1)); txt = pypdf.PdfReader(f).pages[0].extract_text()
    m = re.search(r"MONTHLY ELEVATION AVERAGES (\d{4})", txt); hy = int(m.group(1)) if m else None
    if hy != fy: notes.append(f"price file {fy}: header year {hy} != file year -> rejected"); continue
    tok = row_tokens(txt); exp = 13 if fy < 2026 else 11
    if len(tok) != exp: notes.append(f"price {fy}: {len(tok)} tokens, expected {exp} -> rejected"); continue
    for mth in range(1, exp):
        t = tok[mth - 1]; k = f"{fy}-{mth:02d}"
        if PRICEOK.match(t): price[k] = (float(t), "ORIGINAL")
        elif t.upper() == "N/A": price[k] = (None, "SOURCE_STATES_N/A")
        else: price[k] = (None, "MALFORMED:" + t)
for f in sorted(glob.glob(str(RAW / "export/forbes_walker_exports_summary/*.pdf"))):
    fy = int(re.search(r"SUMMARY_(\d{4})", f).group(1)); txt = pypdf.PdfReader(f).pages[0].extract_text()
    m = re.search(r"SRI LANKA TEA EXPORT\S*\s*-?\s*(\d{4})", txt); hy = int(m.group(1)) if m else None
    if hy != fy: notes.append(f"export file named {fy}: header year inside PDF is {hy} -> rejected for {fy} (duplicate/mislabelled upload)"); continue
    tok = row_tokens(txt, after="MONTHLY QUANTITY"); exp = 12 if fy < 2026 else 10
    if len(tok) != exp: notes.append(f"export {fy}: {len(tok)} tokens, expected {exp} -> rejected"); continue
    for mth in range(1, exp + 1):
        t = tok[mth - 1]; k = f"{fy}-{mth:02d}"
        qty[k] = (float(t.replace(",", "")), "ORIGINAL") if NUMOK.match(t) else (None, "MALFORMED:" + t)
months = sorted(set(price) | set(qty))
with open(PROC / "forbes_walker_monthly_v2.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["month", "TEA_AUCTION_PRICE_LKR_FW", "price_status", "FW_EXPORT_TOTAL_KG", "export_status"])
    for m in months:
        p, q = price.get(m, (None, "NOT_IN_SOURCE")), qty.get(m, (None, "NOT_IN_SOURCE"))
        w.writerow([m, p[0] if p[0] is not None else "", p[1], q[0] if q[0] is not None else "", q[1]])
print("\n".join(notes))
print("price months valid:", sum(v[0] is not None for v in price.values()), "| N/A or malformed:", {k: v[1] for k, v in price.items() if v[0] is None})
print("export months valid:", sum(v[0] is not None for v in qty.values()), "| malformed:", {k: v[1] for k, v in qty.items() if v[0] is None})
