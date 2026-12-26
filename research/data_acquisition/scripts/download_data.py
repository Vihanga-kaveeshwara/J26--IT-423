"""Orchestrator: download every available source (stdlib only). Each step is independent; a failure does not stop the others.
Usage: python scripts/download_data.py [--skip-comtrade] [--skip-chirps-processing]
Notes: FRED may time out (a prior copy is then reused if present); Comtrade public preview is heavily rate-limited (hours for full coverage) - register for a free
Comtrade API key for complete buyer-demand data (never commit keys)."""
import subprocess, sys
from pathlib import Path
here = Path(__file__).parent
steps = ["download_tea_board.py", "download_fx_climate.py", "download_forbes_walker.py"]
if "--skip-comtrade" not in sys.argv: steps.append("download_buyer_demand.py")
for s in steps:
    print("==", s, flush=True)
    r = subprocess.run([sys.executable, str(here / s)])
    if r.returncode: print("   step failed with code", r.returncode, "- continuing", flush=True)
