"""CLI wrapper (kept for reproducibility of the 1.1.0 / 1.2.0 candidate backtests); logic lives in m1_backtest.py."""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from training.m1_backtest import (  # noqa: E402,F401  (re-exported for existing imports)
    FEATURES, interval_eval, load_series, metrics_table, production_quantiles, run_backtest, summarize, _fit_pipeline,
)

OUT_ROOT = HERE / "reports" / "candidates"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--ets", choices=["legacy", "statespace"], default="legacy")
    ap.add_argument("--features", choices=["frame", "v2"], default="frame")
    a = ap.parse_args()
    warnings.filterwarnings("ignore")
    out = OUT_ROOT / a.label
    if out.exists():
        raise SystemExit(f"Refusing to overwrite existing candidate report directory: {out}")
    out.mkdir(parents=True)
    df = run_backtest(a.ets, a.features)
    df.to_csv(out / "backtest_predictions.csv", index=False)
    (out / "summary.json").write_text(json.dumps(summarize(df, a.label, a.ets, a.features), indent=2), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
