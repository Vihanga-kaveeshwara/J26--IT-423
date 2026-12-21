"""Promotion gate for M1 model versions.

A candidate is compared against an EXPLICITLY NAMED baseline using the agreed non-inferiority tolerances. Metrics are
recomputed from each version's own stored backtest predictions (not copied from metadata). Promotion changes the
served default only through ``promote(..., approve=True)``; training never changes the default, and without the
approval flag this module only evaluates (dry run).

CLI (dry run unless --approve-promotion is given):
  python training/m1_promotion.py --candidate 1.3.0 --baseline 1.0.0 [--approve-promotion]
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from training.m1_backtest import (  # noqa: E402
    PREDICTIONS_FILE, interval_eval, load_predictions, metrics_table, resolve_backtest_dir,
)
from training.m1_train import MODELS_DIR, artifact_paths  # noqa: E402

DEFAULT_POINTER_FILE = "default_version.json"
TOLERANCES = {
    "overall_mae_mn_kg": 0.05,        # candidate overall ensemble MAE may be at most this much worse
    "test_2023_24_mae_mn_kg": 0.10,
    "overall_rmse_mn_kg": 0.10,
    "coverage_pp": 5.0,               # interval coverage may be at most this many percentage points lower (50/80/90, overall + test)
}


class PromotionRejected(Exception):
    pass


def _meta(version: str, models_dir: Path) -> dict[str, Any]:
    _, meta_path = artifact_paths(version, models_dir)
    if not meta_path.exists():
        raise FileNotFoundError(f"No metadata for model version {version} in {models_dir}")
    return json.loads(meta_path.read_text(encoding="utf-8"))


def _backtest(version: str, models_dir: Path):
    bt_dir = resolve_backtest_dir(_meta(version, models_dir))
    if bt_dir is None or not (bt_dir / PREDICTIONS_FILE).exists():
        raise FileNotFoundError(f"No stored backtest results for model version {version}")
    return load_predictions(bt_dir), bt_dir


def evaluate_gate(candidate: str, baseline: str, models_dir: Path = MODELS_DIR,
                  tolerances: dict[str, float] | None = None) -> dict[str, Any]:
    if not baseline:
        raise ValueError("A baseline version must be named explicitly.")
    if candidate == baseline:
        raise ValueError("Candidate and baseline must be different versions.")
    tol = {**TOLERANCES, **(tolerances or {})}
    cdf, cdir = _backtest(candidate, models_dir)
    bdf, bdir = _backtest(baseline, models_dir)
    cm, bm = metrics_table(cdf, "combo_mean_xgb"), metrics_table(bdf, "combo_mean_xgb")
    civ, biv = interval_eval(cdf), interval_eval(bdf)
    crit = []

    def add(name, cand, base, limit, higher_is_worse=True):
        passed = (cand <= limit) if higher_is_worse else (cand >= limit)
        crit.append({"criterion": name, "candidate": cand, "baseline": base, "limit": limit, "passed": bool(passed)})

    add("overall ensemble MAE", cm["overall"]["mae"], bm["overall"]["mae"], bm["overall"]["mae"] + tol["overall_mae_mn_kg"])
    add("2023-24 ensemble MAE", cm["test"]["mae"], bm["test"]["mae"], bm["test"]["mae"] + tol["test_2023_24_mae_mn_kg"])
    add("overall ensemble RMSE", cm["overall"]["rmse"], bm["overall"]["rmse"], bm["overall"]["rmse"] + tol["overall_rmse_mn_kg"])
    for split in ("overall_2018_2024", "test_2023_2024"):
        for nom in (50, 80, 90):
            b = biv[split][f"cov{nom}_pct"]
            add(f"{nom}% interval coverage, {split}", civ[split][f"cov{nom}_pct"], b, b - tol["coverage_pp"], higher_is_worse=False)
    return {
        "candidate": candidate, "baseline": baseline, "tolerances": tol,
        "candidate_backtest_dir": str(cdir), "baseline_backtest_dir": str(bdir),
        "criteria": crit, "passed": all(c["passed"] for c in crit),
        "note": "Non-inferiority tolerances only; this is not evidence of statistically significant improvement.",
    }


def promote(candidate: str, baseline: str, models_dir: Path = MODELS_DIR, approve: bool = False,
            tolerances: dict[str, float] | None = None) -> dict[str, Any]:
    """Evaluate the gate; set the served default ONLY if approve=True and the gate passes."""
    gate = evaluate_gate(candidate, baseline, models_dir, tolerances)
    if not approve:
        return {"promoted": False, "reason": "explicit approval flag not given (dry run)", "gate": gate}
    if not gate["passed"]:
        failed = [c["criterion"] for c in gate["criteria"] if not c["passed"]]
        raise PromotionRejected(f"Gate failed for {candidate} vs baseline {baseline}: {failed}")
    pointer = Path(models_dir) / DEFAULT_POINTER_FILE
    record = {
        "default_version": candidate, "baseline": baseline,
        "promoted_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "approved_explicitly": True, "gate": gate,
    }
    tmp = pointer.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2), encoding="utf-8")
    tmp.replace(pointer)
    return {"promoted": True, "gate": gate, "pointer_file": str(pointer)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--baseline", required=True, help="explicitly named baseline version (required)")
    ap.add_argument("--approve-promotion", action="store_true", help="actually change the served default (needs gate PASS)")
    a = ap.parse_args()
    res = promote(a.candidate, a.baseline, approve=a.approve_promotion)
    for c in res["gate"]["criteria"]:
        print(f"{'PASS' if c['passed'] else 'FAIL'}  {c['criterion']}: candidate {c['candidate']:.3f} vs limit {c['limit']:.3f} (baseline {c['baseline']:.3f})")
    print("PROMOTED" if res["promoted"] else f"NOT promoted: {res.get('reason', 'gate failed')}")


if __name__ == "__main__":
    main()
