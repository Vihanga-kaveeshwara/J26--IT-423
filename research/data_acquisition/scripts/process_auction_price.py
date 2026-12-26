"""Tea auction price datasets (kept separate, definitions differ):
 TEA_AUCTION_PRICE_USD         = World Bank Pink Sheet 'Tea (Colombo auctions), Sri Lankan origin, all tea' USD/kg, arithmetic mean of weekly quotes
                                 (secondary compilation of ITC / Tea Brokers' Association / Tea Exporters Association Sri Lanka data).
 TEA_PRICE_SUBDISTRICT_MEAN_LKR= UNWEIGHTED mean across Tea Board sub-districts of the published 'Monthly AVG (Rs/kg)'. NOT a national volume-weighted
                                 auction price (no sub-district volumes are published). The 'COLOMBO' row is excluded (single non-auction value, e.g. 33,000).
 TEA_PRICE_WB_AVG3_USD         = World Bank average of Colombo, Kolkata, Mombasa/Nairobi auctions - an INTERNATIONAL reference, not Sri Lankan."""
import csv, json, re, glob, statistics as st
from common import *
from xlsx_min import read_xlsx
TD = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S | re.I); TR = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
def num(s):
    s = s.replace(",", "").strip(); return float(s) if re.fullmatch(r"\d+(?:\.\d+)?", s) else None

long, sub = [], {}
for f in sorted(glob.glob(str(RAW / "auction_price/sub_district_price/*.json"))):
    ym = f.replace("\\", "/").split("/")[-1][:-5]; vals = []
    for tr in TR.findall(json.load(open(f))["htmloptions"].replace("&amp;", "&")):
        c = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x)).strip() for x in TD.findall(tr)]
        c = [x for x in c if x and not re.fullmatch(r"\d{4}-\d{1,2}", x)]
        if len(c) >= 3 and num(c[-2]) is not None and not c[0].lower().startswith(("sub district", "year")):
            long.append((ym, c[0], num(c[-2]), num(c[-1])))
            if c[0].upper() != "COLOMBO": vals.append(num(c[-2]))
    sub[ym] = vals
with open(PROC / "auction_price_subdistrict_long.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["month", "sub_district", "monthly_avg_lkr_per_kg", "cumulative_avg_lkr_per_kg"]); w.writerows(long)

wb = read_xlsx(RAW / "auction_price/worldbank_pink_sheet_monthly.xlsx")["Monthly Prices"]
hdr = next(r for r in wb if r and any(x == "Tea, Colombo" for x in r if isinstance(x, str)))
ic, ia = hdr.index("Tea, Colombo"), hdr.index("Tea, avg 3 auctions")
fx = {r["month"]: float(r["USD_LKR"]) for r in csv.DictReader(open(PROC / "usd_lkr_monthly.csv"))}
wbd = {}
for r in wb:
    if r and r[0] and re.fullmatch(r"\d{4}M\d{2}", str(r[0])):
        ym = f"{r[0][:4]}-{r[0][5:]}"
        g = lambda i: float(r[i]) if len(r) > i and r[i] not in (None, "…", "..", "") else None
        wbd[ym] = (g(ic), g(ia))
months = sorted(m for m in set(sub) | set(wbd) if m >= "2014-01")
rows = []
for m in months:
    v = sub.get(m, []); usd, avg3 = wbd.get(m, (None, None))
    rows.append(dict(month=m, TEA_AUCTION_PRICE_USD=usd if usd is not None else "", TEA_PRICE_SUBDISTRICT_MEAN_LKR=round(st.mean(v), 2) if v else "",
                     n_subdistricts=len(v), TEA_PRICE_WB_AVG3_USD=avg3 if avg3 is not None else "",
                     status_usd="REAL_BUT_PARTIALLY_VERIFIED (World Bank secondary compilation)" if usd is not None else "UNAVAILABLE",
                     status_lkr="REAL_BUT_PARTIALLY_VERIFIED (unweighted sub-district mean; not a national auction average)" if v else "UNAVAILABLE"))
with open(PROC / "auction_price_monthly.csv", "w", newline="") as f:
    w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
# cross-check: WB Colombo USD/kg * CBSL USD_LKR vs Tea Board unweighted sub-district LKR/kg
pairs = [(r["TEA_AUCTION_PRICE_USD"] * fx[r["month"]], r["TEA_PRICE_SUBDISTRICT_MEAN_LKR"], r["month"]) for r in rows if r["TEA_AUCTION_PRICE_USD"] != "" and r["TEA_PRICE_SUBDISTRICT_MEAN_LKR"] != "" and r["month"] in fx]
a, b = [p[0] for p in pairs], [p[1] for p in pairs]
ratio = [y / x for x, y, _ in pairs]
import math
mx, my = st.mean(a), st.mean(b); corr = sum((x - mx) * (y - my) for x, y in zip(a, b)) / math.sqrt(sum((x - mx) ** 2 for x in a) * sum((y - my) ** 2 for y in b))
print("months", len(rows), months[0], months[-1], "usd n", sum(r["TEA_AUCTION_PRICE_USD"] != "" for r in rows), "lkr n", sum(r["TEA_PRICE_SUBDISTRICT_MEAN_LKR"] != "" for r in rows))
print("sub-district n per month min/max:", min(r["n_subdistricts"] for r in rows), max(r["n_subdistricts"] for r in rows))
print("cross-check n=%d corr(levels)=%.3f ratio(TB_subdistrict_LKR / (WB_USD*FX)) mean %.3f median %.3f min %.3f max %.3f" % (len(pairs), corr, st.mean(ratio), st.median(ratio), min(ratio), max(ratio)))
with open(REPORTS / "auction_price_crosscheck.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["month", "wb_colombo_usd_x_cbsl_fx_lkr", "tea_board_subdistrict_mean_lkr", "ratio"]); [w.writerow([m, round(x, 2), y, round(y / x, 4)]) for x, y, m in pairs]
