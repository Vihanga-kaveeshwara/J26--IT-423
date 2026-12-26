from comtrade_lib import get
REP = {"Turkiye": 792, "Iraq": 368, "Russia": 643, "Iran": 364, "UAE": 784, "Azerbaijan": 31, "China": 156}
for n, c in REP.items():
    for per in ["201601", "201901", "202206", "202406"]:
        s, d = get(c, per, "M", 144, delay=5)
        rec = d.get("data", [None])[0] if isinstance(d, dict) and d.get("data") else None
        print(n, per, s, d.get("count"), (rec["qty"], rec["netWgt"], rec["primaryValue"], rec["qtyUnitAbbr"]) if rec else d.get("error"), flush=True)
