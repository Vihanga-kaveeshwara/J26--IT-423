"""Robust parser for Sri Lanka Tea Board Export / Reexport tables (all layouts seen 2011-2026). Import-safe."""
import json, re
TD = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S | re.I); TR = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
PKG = re.compile(r"^(Bags|Bulk|Packets\b.*)$", re.I)
def num(s):
    s = s.replace(",", "").strip(); return float(s) if re.fullmatch(r"\d+(?:\.\d+)?", s) else None
def rows_of(h):
    h = h.replace("&gt;", ">").replace("&nbsp;", " ").replace("\\/", "/")
    for tr in TR.findall(h):
        c = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x)).strip() for x in TD.findall(tr)]
        yield [x for x in c if x and not re.fullmatch(r"\d{4}-\d{1,2}", x)]
def parse(h):
    """-> dict(total, total_label, grand, leaf, subs, n_rows)  (total/grand None when absent/blank)"""
    leaf, total, grand, subs, seen_total, tl = 0.0, None, None, [], False, None
    for c in rows_of(h):
        if len(c) >= 3 and num(c[-2]) is not None and num(c[-1]) is not None:
            lab = c[0] if len(c) == 3 else c[-3]
            if re.match(r"(Total Exports|Total Imported Tea)", c[0], re.I): total, tl, seen_total = num(c[-2]), c[0], True
            elif c[0].lower().startswith("grand total") or (len(c) >= 3 and c[0].lower().startswith("grand total")): grand = num(c[-2])
            elif lab.lower() == "sub total" or c[-3].lower() == "sub total": subs.append(num(c[-2]))
            elif PKG.match(c[-3]): leaf += num(c[-2])
        elif len(c) == 2 and num(c[0]) is not None and num(c[1]) is not None and seen_total:
            grand = num(c[0])      # unlabelled grand-total row after the Total row (older layouts)
    return dict(total=total, total_label=tl, grand=grand, leaf=leaf, subs=subs)
def load(path): return json.load(open(path))["htmloptions"]
