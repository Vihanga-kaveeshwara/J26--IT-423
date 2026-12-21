"""Candidate 1.3.0 (state-space ETS + aligned features + NaN lag_12): golden values, isolation, explanation consistency."""
from __future__ import annotations

import json
import sys
import unittest
import warnings
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "training"))
from _m1_support import pointer_sha  # noqa: E402
from training import m1_backtest as bt  # noqa: E402
from training import m1_promotion as promo  # noqa: E402
from training.m1_train import MODELS_DIR, artifact_paths, predict_direct_12m  # noqa: E402

warnings.filterwarnings("ignore")
V1_SHA = "2b040e3491581280ec0e0b3fe9f70bfb7eb93ee5e9630e83b20ee3a87d588c58"
FIX = ROOT / "tests" / "fixtures" / "m1_v1_3_0_golden.json"


def _bundle(v):
    return joblib.load(artifact_paths(v, MODELS_DIR)[0])


class V130Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = _bundle("1.3.0")
        cls.meta = json.loads(artifact_paths("1.3.0", MODELS_DIR)[1].read_text(encoding="utf-8"))
        cls.golden = json.loads(FIX.read_text(encoding="utf-8"))["predictions"]

    def test_specs_recorded(self):
        self.assertEqual(self.b["ets_spec"], "statespace_nan/1")
        self.assertEqual(self.b["feature_spec"], "origin_features/2")
        self.assertEqual(self.meta["ets_spec"], "statespace_nan/1")
        self.assertTrue(self.meta["preprocessing_version"].endswith("/2"))
        self.assertIn("backtest_dir", self.meta)

    def test_golden_values(self):
        for t, g in self.golden.items():
            p = predict_direct_12m(self.b, t)
            self.assertAlmostEqual(p["point_forecast_mn_kg"], g["point_forecast_mn_kg"], places=9, msg=t)
            for k in ("seasonal_mean_3yr_mn_kg", "ets_mn_kg", "xgboost_mn_kg"):
                self.assertAlmostEqual(p["component_forecasts"][k], g["component_forecasts"][k], places=9, msg=(t, k))

    def test_missing_lag12_is_nan_not_fallback(self):
        for t in ("2005-12", "2019-01", "2024-11"):
            x = predict_direct_12m(self.b, t)["xgboost_inputs"]
            raw = dict(zip(x["feature_names"], x["raw_feature_values"]))
            self.assertTrue(raw["target_lag_12"] is None or np.isnan(raw["target_lag_12"]), t)
            tr = dict(zip(x["transformed_feature_names"], x["transformed_feature_values"]))
            self.assertEqual(tr["missing_target_lag_12"], 1.0)

    def test_v1_untouched_and_default(self):
        import hashlib
        self.assertEqual(hashlib.sha256(artifact_paths("1.0.0", MODELS_DIR)[0].read_bytes()).hexdigest(), V1_SHA)
        ptr = json.loads((MODELS_DIR / "default_version.json").read_text(encoding="utf-8"))   # production pointer (read-only)
        self.assertEqual((ptr["default_version"], ptr["baseline"], ptr["approved_explicitly"]), ("1.3.0", "1.0.0", True))

    def test_backtest_manifest_and_metadata_consistent(self):
        d = bt.resolve_backtest_dir(self.meta)
        bt.verify_manifest(d)
        bt.verify_metadata(self.meta, d, 1e-9)

    def test_gate_dry_run_passes_and_does_not_promote(self):
        before = pointer_sha()
        g = promo.evaluate_gate("1.3.0", "1.0.0")
        self.assertTrue(g["passed"])
        self.assertEqual(pointer_sha(), before)          # evaluating the gate never changes the production pointer

    def test_explanations_match_forecasts(self):
        from fastapi.testclient import TestClient
        from app.main import app
        c = TestClient(app)
        for t in ("2025-01", "2025-04", "2025-11", "2024-11"):
            pr = c.post("/api/ml/predict-demand", json={"target_months": [t], "model_version": "1.3.0"}).json()["predictions"][0]
            e = c.post("/api/ml/explain-demand", json={"prediction_id": pr["prediction_id"]}).json()
            cf, comp = pr["component_forecasts"], e["components"]
            self.assertEqual(e["model_version"], "1.3.0")
            self.assertAlmostEqual(comp["xgboost"]["prediction_mn_kg"], cf["xgboost_mn_kg"], delta=1e-3)
            self.assertAlmostEqual(comp["ets"]["prediction_mn_kg"], cf["ets_mn_kg"], delta=1e-3)
            self.assertAlmostEqual(comp["seasonal_mean_3yr"]["prediction_mn_kg"], cf["seasonal_mean_3yr_mn_kg"], delta=1e-3)
            x = comp["xgboost"]
            self.assertAlmostEqual(x["base_value_mn_kg"] + sum(x["shap_values"]), x["prediction_mn_kg"], delta=1e-3)
            self.assertLess(comp["ets"]["decomposition"]["abs_reconstruction_error"], 1e-6)
            self.assertAlmostEqual(e["weighted_component_contributions"]["sum_contributions_mn_kg"], pr["point_forecast_mn_kg"], delta=1e-3)


if __name__ == "__main__":
    unittest.main()
