"""Train a CANDIDATE model version from its own backtest report (never overwrites; never promotes).

Usage (from ml-service/):
  python training/m1_train_candidate.py --version 1.2.0 --features origin_features/2 --label v1_2_0_feature_alignment
  python training/m1_train_candidate.py --version 1.1.0 --ets statespace_nan/1       --label v1_1_0_statespace_ets
The candidate's interval quantiles and metadata metrics come from reports/candidates/<label>/ produced by
m1_candidate_backtest.py. The default served version is unchanged (env M1_MODEL_VERSION, else 1.0.0).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from training.m1_train import ETS_SPEC_LEGACY, FEATURE_SPEC_LEGACY, train_champion_model  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--label", help="existing reports/candidates/<label> backtest to use (omit with --run-backtest)")
    ap.add_argument("--run-backtest", action="store_true",
                    help="run the version-specific backtest pipeline (reports/backtest/<version>/) as part of training")
    ap.add_argument("--ets", default=ETS_SPEC_LEGACY)
    ap.add_argument("--features", default=FEATURE_SPEC_LEGACY)
    a = ap.parse_args()
    if a.run_backtest:
        model_file, meta_file = train_champion_model(
            version=a.version, ets_spec=a.ets, feature_spec=a.features, run_backtest=True)
    else:
        if not a.label:
            raise SystemExit("--label is required unless --run-backtest is given")
        rep = HERE / "reports" / "candidates" / a.label
        summary = json.loads((rep / "summary.json").read_text(encoding="utf-8"))
        model_file, meta_file = train_champion_model(
            version=a.version, ets_spec=a.ets, feature_spec=a.features,
            backtest_predictions_path=rep / "backtest_predictions.csv", backtest_summary=summary,
            backtest_dir=rep,
        )
    print("candidate written:", model_file.name, meta_file.name, "(NOT promoted)")


if __name__ == "__main__":
    main()
