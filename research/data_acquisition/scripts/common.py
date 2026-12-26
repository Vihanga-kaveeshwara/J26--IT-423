"""Shared helpers for the M1 real-data acquisition workflow (stdlib only)."""
import csv, datetime as dt, hashlib, json, time, urllib.request, urllib.parse, urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW, PROC, REPORTS = ROOT / "raw", ROOT / "processed", ROOT / "reports"
UA = "Mozilla/5.0 (research data acquisition; academic use)"
MANIFEST = ROOT / "source_manifest.csv"
MANIFEST_COLS = ["retrieved_utc", "variable", "source_name", "url", "method", "local_file", "sha256", "bytes", "http_status", "notes"]


def sha256(p: Path) -> str:
    h = hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest()


def now_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch(url, data=None, headers=None, timeout=60, retries=2):
    """Returns (status, bytes). Never raises on HTTP errors; returns (status, body)."""
    h = {"User-Agent": UA}; h.update(headers or {})
    body = urllib.parse.urlencode(data).encode() if isinstance(data, dict) else data
    last = None
    for i in range(retries + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=h), timeout=timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()
        except Exception as e:  # network / timeout
            last = e; time.sleep(2 * (i + 1))
    return 0, repr(last).encode()


def log_source(variable, source_name, url, method, local_file, status, notes=""):
    """Append one row to source_manifest.csv (replaces an earlier row for the same local_file)."""
    rows = []
    if MANIFEST.exists():
        rows = [r for r in csv.DictReader(open(MANIFEST, encoding="utf-8")) if r["local_file"] != str(local_file)]
    p = ROOT / local_file if local_file else None
    ok = bool(p and p.exists())
    rows.append(dict(retrieved_utc=now_utc(), variable=variable, source_name=source_name, url=url, method=method, local_file=str(local_file or ""),
                     sha256=sha256(p) if ok else "", bytes=p.stat().st_size if ok else "", http_status=status, notes=notes))
    with open(MANIFEST, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, MANIFEST_COLS); w.writeheader(); w.writerows(rows)
