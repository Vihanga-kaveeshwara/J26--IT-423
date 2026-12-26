"""Rebuild every processed dataset from raw/ and validate: python scripts/run_pipeline.py [--with-downloads]
pypdf is required only for process_forbes_walker.py (run that one with an interpreter that has pypdf, e.g. ml-service/.venv)."""
import subprocess, sys
from pathlib import Path
here = Path(__file__).parent
if "--with-downloads" in sys.argv: subprocess.run([sys.executable, str(here / "download_data.py")])
for s in ["process_exchange_rate.py", "process_exports.py", "process_climate.py", "process_rainfall.py", "process_auction_price.py", "process_forbes_walker.py",
          "verify_exports.py", "process_buyer_demand.py", "merge_datasets.py", "finalize_manifest.py", "validate_dataset.py"]:
    print("==", s, flush=True); r = subprocess.run([sys.executable, str(here / s)])
    if r.returncode: print("   exit", r.returncode)
