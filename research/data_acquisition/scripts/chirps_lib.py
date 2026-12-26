"""Minimal stdlib reader for CHIRPS v3.0 monthly global GeoTIFFs (LZW-compressed, one row per strip, float32) using HTTP Range requests,
so only the strips covering Sri Lanka are downloaded (no rasterio/GDAL available)."""
import struct, array, urllib.request
BASE = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/tifs/chirps-v3.0.{y}.{m:02d}.tif"
UA = {"User-Agent": "Mozilla/5.0"}

def rng(url, a, b):
    req = urllib.request.Request(url, headers=dict(UA, Range=f"bytes={a}-{b}"))
    with urllib.request.urlopen(req, timeout=120) as r: return r.read(), dict(r.headers)

def lzw_decode(data):
    out = bytearray(); table = {}; nxt = 258; width = 9; buf = 0; nbits = 0; prev = None
    def reset():
        nonlocal table, nxt, width; table = {i: bytes([i]) for i in range(256)}; nxt = 258; width = 9
    reset(); i = 0; n = len(data)
    while True:
        while nbits < width and i < n: buf = (buf << 8) | data[i]; i += 1; nbits += 8
        if nbits < width: break
        code = (buf >> (nbits - width)) & ((1 << width) - 1); nbits -= width; buf &= (1 << nbits) - 1
        if code == 257: break
        if code == 256: reset(); prev = None; continue
        if prev is None: ent = table[code]
        else:
            ent = table[code] if code in table else prev + prev[:1]
            table[nxt] = prev + ent[:1]; nxt += 1
        out += ent; prev = ent
        if nxt + 1 >= (1 << width) and width < 12: width += 1   # TIFF "early change"
        if nxt >= 4094 and width == 12: pass
    return bytes(out)

def read_structure(url):
    head, _ = rng(url, 0, 7); assert head[:4] == b"II*\x00", head
    ifd = struct.unpack("<I", head[4:8])[0]
    tail, hdrs = rng(url, ifd, ifd + 40000 - 1) if False else (None, None)
    # IFD sits near the end of the file; request from ifd to EOF (suffix is small, ~20 KB)
    req = urllib.request.Request(url, headers=dict(UA, Range=f"bytes={ifd}-"))
    with urllib.request.urlopen(req, timeout=120) as r: blob = r.read()
    n = struct.unpack("<H", blob[:2])[0]; tags = {}
    for k in range(n):
        tag, typ, cnt = struct.unpack("<HHI", blob[2 + 12 * k: 10 + 12 * k]); val = blob[10 + 12 * k: 14 + 12 * k]
        size = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 12: 8}[typ] * cnt
        if size <= 4: raw = val[:size]
        else:
            off = struct.unpack("<I", val)[0] - ifd; raw = blob[off: off + size]
        if typ == 4: v = struct.unpack("<%dI" % cnt, raw)
        elif typ == 3: v = struct.unpack("<%dH" % cnt, raw)
        elif typ == 12: v = struct.unpack("<%dd" % cnt, raw)
        else: v = raw
        tags[tag] = v
    return tags

def read_rows(url, tags, r0, r1):
    """Decode rows r0..r1 inclusive -> list of array('f') rows."""
    W = tags[256][0]; offs, cnts = tags[273], tags[279]
    a, b = offs[r0], offs[r1] + cnts[r1] - 1
    blob, hdr = rng(url, a, b)
    rows = []
    for r in range(r0, r1 + 1):
        s = offs[r] - a; raw = lzw_decode(blob[s: s + cnts[r]])
        arr = array.array("f"); arr.frombytes(raw[: 4 * W]); rows.append(arr)
    return rows, hdr
