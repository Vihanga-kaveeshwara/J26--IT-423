"""Tests for prediction IDs, the LRU store, explanations (409/404), and versioned artifacts."""
from __future__ import annotations

import dataclasses
import hashlib
import shutil
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "training"))

from app.routers import m1_demand as router_mod  # noqa: E402
from app.services.m1_registry import (  # noqa: E402
    ModelRegistry, PredictionRecord, PredictionStore, compute_prediction_id, effective_appended_actuals,
)
from training import m1_train  # noqa: E402
from training.m1_train import MODEL_FILE, METADATA_FILE, MODELS_DIR  # noqa: E402

warnings.filterwarnings("ignore")
V1_SHA = "2b040e3491581280ec0e0b3fe9f70bfb7eb93ee5e9630e83b20ee3a87d588c58"


def _client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


class PredictionIdTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = ModelRegistry()
        cls.model = cls.reg.load("1.0.0")
        cls.hist = cls.model.bundle["history_series"]

    def pid(self, target="2025-06", recent=None, model=None):
        origin = pd.Timestamp(f"{target}-01") - pd.DateOffset(months=12)
        ap = effective_appended_actuals(self.hist, recent, origin)
        return compute_prediction_id(model or self.model, target, ap)

    def test_deterministic(self):
        self.assertEqual(self.pid(), self.pid())
        self.assertRegex(self.pid(), r"^pred_[0-9a-f]{32}$")

    def test_changes_with_target_month(self):
        self.assertNotEqual(self.pid("2025-06"), self.pid("2025-07"))

    def test_changes_with_relevant_appended_actual(self):
        r1 = pd.Series({pd.Timestamp("2025-01-01"): 19.0})
        r2 = pd.Series({pd.Timestamp("2025-01-01"): 19.5})
        self.assertNotEqual(self.pid("2026-01", r1), self.pid("2026-01", r2))
        self.assertNotEqual(self.pid("2026-01", r1), self.pid("2026-01"))

    def test_override_with_changed_value_changes_id_but_identical_value_does_not(self):
        orig = float(self.hist.loc[pd.Timestamp("2024-11-01")])
        same = pd.Series({pd.Timestamp("2024-11-01"): orig})
        diff = pd.Series({pd.Timestamp("2024-11-01"): orig + 1})
        self.assertEqual(self.pid("2025-12", same), self.pid("2025-12"))
        self.assertNotEqual(self.pid("2025-12", diff), self.pid("2025-12"))

    def test_actuals_after_origin_do_not_change_id(self):
        later = pd.Series({pd.Timestamp("2025-02-01"): 19.0})  # origin of 2025-06 is 2024-06
        self.assertEqual(self.pid("2025-06", later), self.pid("2025-06"))

    def test_changes_with_artifact_fingerprint_and_dataset(self):
        other = dataclasses.replace(self.model, artifact_sha256="0" * 64)
        self.assertNotEqual(self.pid(model=other), self.pid())
        other2 = dataclasses.replace(self.model, dataset_sha256="1" * 64)
        self.assertNotEqual(self.pid(model=other2), self.pid())
        other3 = dataclasses.replace(self.model, version="9.9.9")
        self.assertNotEqual(self.pid(model=other3), self.pid())


class LruStoreTests(unittest.TestCase):
    def _rec(self, i):
        return PredictionRecord(f"pred_{i:032x}", "1.0.0", "a" * 64, "2025-01", (), 1.0, {}, ())

    def test_eviction_order_and_capacity(self):
        s = PredictionStore(capacity=3)
        for i in range(3):
            s.put(self._rec(i))
        s.get(self._rec(0).prediction_id)          # touch 0 -> 1 is now least recent
        s.put(self._rec(3))
        self.assertEqual(len(s), 3)
        self.assertIsNone(s.get(self._rec(1).prediction_id))
        self.assertIsNotNone(s.get(self._rec(0).prediction_id))
        self.assertIsNotNone(s.get(self._rec(3).prediction_id))

    def test_default_capacity_is_1000(self):
        self.assertEqual(PredictionStore().capacity, 1000)

    def test_invalid_capacity(self):
        with self.assertRaises(ValueError):
            PredictionStore(capacity=0)


class ExplainApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = _client()

    def setUp(self):
        router_mod._STORE.clear()

    def _predict(self, target="2025-06", **extra):
        extra.setdefault("model_version", "1.0.0")      # these tests pin the frozen v1 artifact explicitly
        r = self.client.post("/api/ml/predict-demand", json={"target_months": [target], **extra})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def _explain(self, pid, **extra):
        return self.client.post("/api/ml/explain-demand", json={"prediction_id": pid, **extra})

    def test_prediction_response_has_id_and_fingerprint(self):
        b = self._predict()
        self.assertEqual(b["model_artifact_sha256"], V1_SHA)
        self.assertRegex(b["predictions"][0]["prediction_id"], r"^pred_[0-9a-f]{32}$")
        self.assertEqual(self._predict()["predictions"][0]["prediction_id"], b["predictions"][0]["prediction_id"])

    def test_unknown_id_404_and_bad_format_422(self):
        self.assertEqual(self._explain("pred_" + "0" * 32).status_code, 404)
        self.assertEqual(self._explain("nonsense").status_code, 422)

    def test_expired_id_404_then_regenerated_by_predict(self):
        pid = self._predict()["predictions"][0]["prediction_id"]
        router_mod._STORE.clear()
        self.assertEqual(self._explain(pid).status_code, 404)
        self.assertEqual(self._predict()["predictions"][0]["prediction_id"], pid)
        self.assertEqual(self._explain(pid).status_code, 200)

    def test_version_and_hash_mismatch_409(self):
        pid = self._predict()["predictions"][0]["prediction_id"]
        self.assertEqual(self._explain(pid, model_version="9.9.9").status_code, 409)
        self.assertEqual(self._explain(pid, model_artifact_sha256="f" * 64).status_code, 409)
        self.assertEqual(self._explain(pid, model_version="1.0.0", model_artifact_sha256=V1_SHA).status_code, 200)

    def test_artifact_changed_since_prediction_409(self):
        pid = self._predict()["predictions"][0]["prediction_id"]
        loaded = router_mod._REGISTRY.load("1.0.0")
        tampered = dataclasses.replace(loaded, artifact_sha256="e" * 64)
        with mock.patch.dict(router_mod._REGISTRY._cache, {"1.0.0": tampered}):
            self.assertEqual(self._explain(pid).status_code, 409)

    def test_explanation_math(self):
        body = self._predict()["predictions"][0]
        e = self._explain(body["prediction_id"]).json()
        self.assertEqual(e["model_version"], "1.0.0")
        self.assertEqual(e["model_artifact_sha256"], V1_SHA)
        self.assertEqual(e["point_forecast_mn_kg"], body["point_forecast_mn_kg"])

        # --- XGBoost TreeSHAP over the real 13 transformed inputs
        x = e["components"]["xgboost"]
        self.assertEqual(len(x["feature_names"]), 13)
        self.assertEqual(x["feature_names"], body["xgboost_inputs"]["transformed_feature_names"])
        self.assertEqual(x["feature_values"], body["xgboost_inputs"]["transformed_feature_values"])
        self.assertEqual(len(x["shap_values"]), 13)
        total = x["base_value_mn_kg"] + sum(x["shap_values"])
        self.assertAlmostEqual(total, x["prediction_mn_kg"], delta=1e-3)
        self.assertAlmostEqual(x["prediction_mn_kg"], body["component_forecasts"]["xgboost_mn_kg"], places=3)
        self.assertIn("ONLY", x["scope"])
        # missing-indicator inputs present at the end and equal 0 here -> zero SHAP for constant-0 flags is not required,
        self.assertEqual(x["feature_names"][8:][0], "missing_target_lag_1")

        # --- Seasonal mean arithmetic
        s = e["components"]["seasonal_mean_3yr"]
        self.assertEqual([t["month"] for t in s["terms"]], ["2024-06", "2023-06", "2022-06"])
        self.assertAlmostEqual(np.mean([t["value_mn_kg"] for t in s["terms"]]), s["prediction_mn_kg"], places=9)
        self.assertAlmostEqual(s["prediction_mn_kg"], body["component_forecasts"]["seasonal_mean_3yr_mn_kg"], places=3)

        # --- ETS decomposition reconstructs the forecast
        et = e["components"]["ets"]
        d = et["decomposition"]
        self.assertTrue(d["exact_reconstruction"])
        self.assertLessEqual(d["abs_reconstruction_error"], d["tolerance"])
        self.assertAlmostEqual(d["level_mn_kg"] + d["trend_contribution_mn_kg"] + d["seasonal_mn_kg"],
                               et["prediction_mn_kg"], delta=1e-6)
        self.assertAlmostEqual(et["prediction_mn_kg"], body["component_forecasts"]["ets_mn_kg"], places=3)

        # --- Weighted component contributions sum to the ensemble forecast (and are labelled as not-SHAP)
        w = e["weighted_component_contributions"]
        self.assertNotIn("ensemble_attribution", e)
        self.assertIn("NOT feature-level SHAP", w["scope"])
        self.assertAlmostEqual(sum(c["contribution_mn_kg"] for c in w["components"]), e["point_forecast_mn_kg"], delta=1e-4)
        self.assertAlmostEqual(w["sum_contributions_mn_kg"], e["point_forecast_mn_kg"], delta=1e-4)
        self.assertAlmostEqual(sum(e["ensemble_weights"].values()), 1.0)

    def test_explain_with_appended_actuals_matches_prediction(self):
        body = self._predict("2026-01", recent_monthly_totals=[{"date": "2025-01", "total_mn_kg": 19.0}])
        p = body["predictions"][0]
        e = self._explain(p["prediction_id"])
        self.assertEqual(e.status_code, 200, e.text)
        self.assertEqual(e.json()["point_forecast_mn_kg"], p["point_forecast_mn_kg"])

    def test_explain_does_not_modify_history_or_artifacts(self):
        before = router_mod._REGISTRY.load("1.0.0").bundle["history_series"].copy()
        pid = self._predict()["predictions"][0]["prediction_id"]
        self._explain(pid)
        pd.testing.assert_series_equal(router_mod._REGISTRY.load("1.0.0").bundle["history_series"], before)
        self.assertEqual(hashlib.sha256(MODEL_FILE.read_bytes()).hexdigest(), V1_SHA)

    def test_unknown_model_version_in_predict_422(self):
        r = self.client.post("/api/ml/predict-demand", json={"target_months": ["2025-01"], "model_version": "7.7.7"})
        self.assertEqual(r.status_code, 422)


class VersionedArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="m1_versions_"))
        shutil.copy(MODEL_FILE, cls.tmp / MODEL_FILE.name)
        shutil.copy(METADATA_FILE, cls.tmp / METADATA_FILE.name)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_naming_and_next_version(self):
        self.assertEqual(m1_train.artifact_stem("1.0.0"), "m1_demand_forecast_v1")
        self.assertEqual(m1_train.artifact_stem("1.1.0"), "m1_demand_forecast_v1_1_0")
        self.assertEqual(m1_train.next_version(self.tmp), "1.1.0")
        self.assertEqual(m1_train.next_version(Path(tempfile.mkdtemp())), "1.0.0")

    def test_refuses_to_overwrite_existing_version(self):
        with self.assertRaises(FileExistsError):
            m1_train.train_champion_model(models_dir=self.tmp, version="1.0.0")
        self.assertEqual(hashlib.sha256((self.tmp / MODEL_FILE.name).read_bytes()).hexdigest(), V1_SHA)

    def test_train_writes_new_version_without_touching_v1_and_explains_with_right_version(self):
        model_file, meta_file = m1_train.train_champion_model(models_dir=self.tmp)   # next version -> 1.1.0
        self.assertEqual(model_file.name, "m1_demand_forecast_v1_1_0.joblib")
        meta = __import__("json").loads(meta_file.read_text(encoding="utf-8"))
        self.assertEqual(meta["model_version"], "1.1.0")
        self.assertEqual(meta["artifact_sha256"], hashlib.sha256(model_file.read_bytes()).hexdigest())
        self.assertIn("interval_source_sha256", meta)
        # v1 baseline in the real directory and in the copy are untouched
        self.assertEqual(hashlib.sha256(MODEL_FILE.read_bytes()).hexdigest(), V1_SHA)
        self.assertEqual(hashlib.sha256((self.tmp / MODEL_FILE.name).read_bytes()).hexdigest(), V1_SHA)

        reg = ModelRegistry(self.tmp, default_version="1.1.0")
        self.assertEqual(reg.versions(), ["1.0.0", "1.1.0"])
        self.assertNotEqual(reg.load("1.1.0").artifact_sha256, reg.load("1.0.0").artifact_sha256)

        client = _client()
        with mock.patch.object(router_mod, "_REGISTRY", reg), mock.patch.object(router_mod, "_STORE", PredictionStore(10)):
            new = client.post("/api/ml/predict-demand", json={"target_months": ["2025-06"]}).json()
            old = client.post("/api/ml/predict-demand",
                              json={"target_months": ["2025-06"], "model_version": "1.0.0"}).json()
            self.assertEqual(new["model_version"], "1.1.0")
            self.assertEqual(old["model_version"], "1.0.0")
            # a version with no stored backtest must not borrow v1's coverage/bias numbers
            self.assertIn("No backtest has been stored", new["disclaimer"])
            self.assertNotIn("No backtest has been stored", old["disclaimer"])
            pn, po = new["predictions"][0]["prediction_id"], old["predictions"][0]["prediction_id"]
            self.assertNotEqual(pn, po)       # same inputs, different model => different ID
            # explanation uses the version that produced the prediction, not the default/latest
            self.assertEqual(client.post("/api/ml/explain-demand", json={"prediction_id": po}).json()["model_version"], "1.0.0")
            self.assertEqual(client.post("/api/ml/explain-demand", json={"prediction_id": pn}).json()["model_version"], "1.1.0")
            # retraining on identical data/config reproduces the baseline forecast
            self.assertEqual(new["predictions"][0]["point_forecast_mn_kg"], old["predictions"][0]["point_forecast_mn_kg"])


if __name__ == "__main__":
    unittest.main()
