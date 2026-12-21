"""Production default (promoted v1.3.0): pointer, default API behaviour, rollback to v1.0.0, env isolation, candidate safety.

All checks are read-only with respect to the real production pointer and artifacts; anything that writes uses a temp dir.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "training"))

from _m1_support import POINTER, env_with_model_version, env_without_model_version, pointer_sha  # noqa: E402
from app.routers import m1_demand as router_mod  # noqa: E402
from app.services.m1_registry import ModelRegistry  # noqa: E402
from training import m1_train  # noqa: E402
from training.m1_train import MODELS_DIR, artifact_paths  # noqa: E402

warnings.filterwarnings("ignore")
FIX = ROOT / "tests" / "fixtures"
V1_SHA = "2b040e3491581280ec0e0b3fe9f70bfb7eb93ee5e9630e83b20ee3a87d588c58"
V1_META_SHA = "8ca232191e24a13fa6193fbfaa70114e2d0e3b7397801b8f97e29e46dd54971b"
G1 = json.loads((FIX / "m1_v1_golden.json").read_text(encoding="utf-8"))["predictions"]
G13 = json.loads((FIX / "m1_v1_3_0_golden.json").read_text(encoding="utf-8"))["predictions"]


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class ProductionPointerTests(unittest.TestCase):
    def test_pointer_identifies_v1_3_0_with_recorded_approval(self):
        ptr = json.loads(POINTER.read_text(encoding="utf-8"))
        self.assertEqual(ptr["default_version"], "1.3.0")
        self.assertEqual(ptr["baseline"], "1.0.0")
        self.assertTrue(ptr["approved_explicitly"])
        self.assertTrue(ptr["gate"]["passed"])
        self.assertEqual((ptr["gate"]["candidate"], ptr["gate"]["baseline"]), ("1.3.0", "1.0.0"))

    def test_registry_resolves_pointer_when_env_unset(self):
        with env_without_model_version():
            self.assertEqual(ModelRegistry().default_version, "1.3.0")

    def test_env_override_beats_pointer_and_supports_rollback(self):
        with env_with_model_version("1.0.0"):
            self.assertEqual(ModelRegistry().default_version, "1.0.0")
        with env_with_model_version("1.3.0"):
            self.assertEqual(ModelRegistry().default_version, "1.3.0")

    def test_v1_artifact_metadata_and_rollback_availability(self):
        self.assertEqual(_sha(artifact_paths("1.0.0", MODELS_DIR)[0]), V1_SHA)
        self.assertEqual(_sha(artifact_paths("1.0.0", MODELS_DIR)[1]), V1_META_SHA)
        reg = ModelRegistry()
        self.assertIn("1.0.0", reg.versions())
        self.assertEqual(reg.load("1.0.0").version, "1.0.0")
        self.assertEqual(reg.load("1.3.0").version, "1.3.0")


class DefaultApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from app.main import app
        cls.client = TestClient(app)
        cls._env = env_without_model_version()
        cls._env.start()
        cls._ptr = pointer_sha()

    @classmethod
    def tearDownClass(cls):
        cls._env.stop()
        assert pointer_sha() == cls._ptr, "production pointer must not change during tests"

    def setUp(self):
        router_mod._STORE.clear()

    def _predict(self, **extra):
        r = self.client.post("/api/ml/predict-demand", json={"target_months": ["2025-01", "2025-06"], **extra})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_default_prediction_is_v1_3_0_and_matches_its_golden(self):
        body = self._predict()
        self.assertEqual(body["model_version"], "1.3.0")
        self.assertEqual(body["model_artifact_sha256"], _sha(artifact_paths("1.3.0", MODELS_DIR)[0]))
        for p in body["predictions"]:
            g = G13[p["target_month"]]
            self.assertEqual(p["point_forecast_mn_kg"], g["point_forecast_mn_kg"])
            self.assertEqual(p["component_forecasts"], g["component_forecasts"])

    def test_explicit_v1_prediction_still_matches_original_golden(self):
        body = self._predict(model_version="1.0.0")
        self.assertEqual(body["model_version"], "1.0.0")
        self.assertEqual(body["model_artifact_sha256"], V1_SHA)
        for p in body["predictions"]:
            self.assertEqual(p["point_forecast_mn_kg"], G1[p["target_month"]]["point_forecast_mn_kg"])

    def test_explanation_reports_the_version_that_made_the_prediction(self):
        d, o = self._predict()["predictions"][0], self._predict(model_version="1.0.0")["predictions"][0]
        self.assertNotEqual(d["prediction_id"], o["prediction_id"])
        self.assertEqual(self.client.post("/api/ml/explain-demand", json={"prediction_id": d["prediction_id"]}).json()["model_version"], "1.3.0")
        self.assertEqual(self.client.post("/api/ml/explain-demand", json={"prediction_id": o["prediction_id"]}).json()["model_version"], "1.0.0")

    def test_model_and_metrics_endpoints_are_version_specific(self):
        self.assertEqual(self.client.get("/api/ml/model").json()["model_version"], "1.3.0")
        m13 = self.client.get("/api/ml/metrics").json()
        m1 = self.client.get("/api/ml/metrics", params={"model_version": "1.0.0"}).json()
        self.assertEqual((m13["model_version"], m1["model_version"]), ("1.3.0", "1.0.0"))
        self.assertEqual(m13["backtest_source"], "m1_demand_forecast_v1_3_0")
        self.assertNotEqual(m13["backtest_source"], m1["backtest_source"])
        self.assertNotEqual(m13["observed_backtest_coverage"], m1["observed_backtest_coverage"])


class EnvIsolationTests(unittest.TestCase):
    """Default-version behaviour is identical regardless of the developer's M1_MODEL_VERSION when we control it."""
    def test_default_follows_controlled_env(self):
        for env, expected in ((None, "1.3.0"), ("1.0.0", "1.0.0"), ("1.3.0", "1.3.0")):
            with (env_without_model_version() if env is None else env_with_model_version(env)):
                with mock.patch.object(router_mod, "_REGISTRY", ModelRegistry()):
                    from fastapi.testclient import TestClient
                    from app.main import app
                    r = TestClient(app).post("/api/ml/predict-demand", json={"target_months": ["2025-06"]}).json()
                    self.assertEqual(r["model_version"], expected, env)


class PromotionSafetyTests(unittest.TestCase):
    def test_training_a_candidate_never_changes_the_default(self):
        tmp = Path(tempfile.mkdtemp(prefix="m1_nochange_"))
        try:
            for f in (MODELS_DIR / "m1_demand_forecast_v1.joblib", MODELS_DIR / "m1_demand_forecast_v1_metadata.json", POINTER):
                shutil.copy(f, tmp)
            before = _sha(tmp / POINTER.name)
            real_before = pointer_sha()
            m1_train.train_champion_model(models_dir=tmp, version="9.9.9")
            self.assertEqual(_sha(tmp / POINTER.name), before)           # pointer in the model dir untouched
            self.assertEqual(pointer_sha(), real_before)                  # real pointer untouched
            with env_without_model_version():
                self.assertEqual(ModelRegistry(tmp).default_version, "1.3.0")   # new candidate does not become default
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
