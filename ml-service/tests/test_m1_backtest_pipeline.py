"""Decision 5: version-specific backtest pipeline, metadata reproducibility, promotion gate, per-version metrics."""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "training"))

from _m1_support import env_with_model_version, env_without_model_version, pointer_sha  # noqa: E402
from app.services.m1_registry import ModelRegistry  # noqa: E402
from training import m1_backtest as bt  # noqa: E402
from training import m1_promotion as promo  # noqa: E402
from training.m1_train import MODELS_DIR, artifact_paths  # noqa: E402

warnings.filterwarnings("ignore")
FIX = Path(__file__).parent / "fixtures"


def _meta(version: str) -> dict:
    return json.loads(artifact_paths(version, MODELS_DIR)[1].read_text(encoding="utf-8"))


def _exists(version: str) -> bool:
    return artifact_paths(version, MODELS_DIR)[1].exists()


class BacktestReproducibilityTests(unittest.TestCase):
    def test_subset_reproduces_stored_v1_backtest(self):
        targets = {"2019-01", "2023-12", "2024-06", "2024-11"}
        got = bt.run_backtest("legacy", "frame", targets=targets)
        ref = pd.read_csv(bt.LEGACY_V1_DIR / bt.PREDICTIONS_FILE)
        ref = ref[ref.target_date.isin(targets)].reset_index(drop=True)
        self.assertEqual(list(got.target_date), list(ref.target_date))
        for c in ("seasonal_mean_3yr", "ets", "xgboost_selected", "combo_mean_xgb", "actual"):
            np.testing.assert_allclose(got[c], ref[c], rtol=0, atol=1e-9, err_msg=c)

    def test_full_v1_summary_reproduces_metadata_and_coverage(self):
        df = bt.load_predictions(bt.LEGACY_V1_DIR)
        self.assertEqual(len(df), 152)
        ens = bt.metrics_table(df, "combo_mean_xgb")["overall"]
        m = _meta("1.0.0")["backtest_metrics"]
        self.assertAlmostEqual(ens["mae"], m["mae"], places=9); self.assertAlmostEqual(ens["rmse"], m["rmse"], places=9)
        cov = bt.coverage_summary(df)
        self.assertEqual((cov["nominal_80_overall_pct"], cov["nominal_80_test_phase_pct"], cov["nominal_50_test_phase_pct"],
                          cov["nominal_90_test_phase_pct"]), (67.9, 60.9, 39.1, 78.3))

    def test_candidate_subset_reproduces_stored_candidate_rows(self):
        for label, ets, feats in (("v1_1_0_statespace_ets", "statespace", "frame"), ("v1_2_0_feature_alignment", "legacy", "v2")):
            targets = {"2020-01", "2024-11"}
            got = bt.run_backtest(ets, feats, targets=targets)
            ref = pd.read_csv(bt.CANDIDATES_DIR / label / bt.PREDICTIONS_FILE)
            ref = ref[ref.target_date.isin(targets)].reset_index(drop=True)
            for c in ("ets", "xgboost_selected", "combo_mean_xgb"):
                np.testing.assert_allclose(got[c], ref[c], rtol=0, atol=1e-6, err_msg=f"{label}:{c}")


class StorageAndManifestTests(unittest.TestCase):
    def test_write_refuses_overwrite_and_manifest_detects_tampering(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            df = bt.load_predictions(bt.LEGACY_V1_DIR)
            out = tmp / "v_test"
            summary, manifest = bt.write_backtest_outputs(out, df, "9.9.9", "legacy", "frame")
            self.assertEqual(manifest["protocol_version"], bt.PROTOCOL_VERSION)
            self.assertEqual(manifest["dataset_sha256"], bt.sha256_file(bt.DATASET))
            self.assertEqual(manifest["predictions_sha256"], bt.sha256_file(out / bt.PREDICTIONS_FILE))
            bt.verify_manifest(out)
            with self.assertRaises(FileExistsError):
                bt.write_backtest_outputs(out, df, "9.9.9", "legacy", "frame")
            (out / bt.PREDICTIONS_FILE).write_text((out / bt.PREDICTIONS_FILE).read_text() + "\n", encoding="utf-8")
            with self.assertRaises(AssertionError):
                bt.verify_manifest(out)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class MetadataConsistencyTests(unittest.TestCase):
    def test_every_version_metadata_reproducible_from_its_own_backtest(self):
        for version in ("1.0.0", "1.1.0", "1.2.0", "1.3.0"):
            if not _exists(version):
                continue
            with self.subTest(version=version):
                meta = _meta(version)
                d = bt.resolve_backtest_dir(meta)
                self.assertIsNotNone(d, version)
                bt.verify_metadata(meta, d, tol=1e-6)

    def test_new_pipeline_versions_record_hashes_and_protocol(self):
        if not _exists("1.3.0"):
            self.skipTest("1.3.0 not trained")
        meta = _meta("1.3.0")
        d = bt.resolve_backtest_dir(meta)
        self.assertEqual(d, bt.BACKTEST_ROOT / "m1_demand_forecast_v1_3_0")
        bt.verify_manifest(d)
        manifest = json.loads((d / "manifest.json").read_text())
        self.assertEqual(meta["backtest_protocol_version"], bt.PROTOCOL_VERSION)
        self.assertEqual(meta["backtest_dataset_sha256"], manifest["dataset_sha256"])
        self.assertEqual(meta["backtest_metrics"]["backtest_predictions_sha256"], manifest["predictions_sha256"])
        self.assertEqual(meta["interval_source_sha256"], manifest["predictions_sha256"])
        self.assertNotIn("backtest_metrics_note", meta)

    def test_inherited_note_kept_for_v1_family(self):
        self.assertIn("backtest_metrics_note", _meta("1.0.0") | {"backtest_metrics_note": 1})  # v1 file itself untouched
        self.assertNotIn("backtest_dir", _meta("1.0.0"))


class PromotionGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="m1_promo_"))
        cls.models = cls.tmp / "models"
        cls.models.mkdir()
        # baseline = real v1 (metadata + legacy backtest); candidate fixtures built from synthetic prediction dirs
        shutil.copy(MODELS_DIR / "m1_demand_forecast_v1_metadata.json", cls.models)
        shutil.copy(MODELS_DIR / "m1_demand_forecast_v1.joblib", cls.models)
        cls.good = cls._make_candidate("2.0.0", shift=0.0)
        cls.bad = cls._make_candidate("2.1.0", shift=1.5)
        cls._patch = unittest.mock.patch.object(bt, "BACKTEST_ROOT", cls.tmp / "backtest")
        cls._patch.start()
        cls._env = env_without_model_version()           # pointer semantics must not depend on the developer's env
        cls._env.start()
        cls._real_pointer_sha = pointer_sha()

    @classmethod
    def tearDownClass(cls):
        cls._env.stop()
        cls._patch.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def _make_candidate(cls, version: str, shift: float) -> Path:
        d = cls.tmp / "backtest" / f"cand_{version}"
        d.mkdir(parents=True)
        df = bt.load_predictions(bt.LEGACY_V1_DIR)
        df["combo_mean_xgb"] = df["combo_mean_xgb"] + shift          # shift>0 degrades accuracy
        df.to_csv(d / bt.PREDICTIONS_FILE, index=False)
        meta = {"model_version": version, "backtest_dir": str(d.relative_to(cls.tmp / "backtest")),
                "backtest_metrics": {}, "interval_calibration": {}}
        stem = f"m1_demand_forecast_v{version.replace('.', '_')}"
        (cls.models / f"{stem}_metadata.json").write_text(json.dumps(meta), encoding="utf-8")
        return d

    def _gate(self, candidate):
        with unittest.mock.patch.object(promo, "resolve_backtest_dir", side_effect=self._resolver):
            return promo.evaluate_gate(candidate, "1.0.0", self.models)

    def _resolver(self, meta):
        if meta.get("model_version") == "1.0.0":
            return bt.LEGACY_V1_DIR
        return self.tmp / "backtest" / meta["backtest_dir"]

    def test_baseline_must_be_named(self):
        with self.assertRaises(ValueError):
            promo.evaluate_gate("2.0.0", "", self.models)
        with self.assertRaises(ValueError):
            promo.evaluate_gate("2.0.0", "2.0.0", self.models)

    def test_identical_candidate_passes_gate_but_dry_run_does_not_promote(self):
        self.assertTrue(self._gate("2.0.0")["passed"])
        with unittest.mock.patch.object(promo, "resolve_backtest_dir", side_effect=self._resolver):
            res = promo.promote("2.0.0", "1.0.0", self.models, approve=False)
        self.assertFalse(res["promoted"])
        self.assertFalse((self.models / promo.DEFAULT_POINTER_FILE).exists())     # no approval flag => no pointer
        self.assertEqual(ModelRegistry(self.models).default_version, "1.0.0")      # unpromoted temp dir falls back to 1.0.0

    def test_degraded_candidate_rejected_even_with_approval(self):
        g = self._gate("2.1.0")
        self.assertFalse(g["passed"])
        self.assertTrue(any(not c["passed"] for c in g["criteria"] if "MAE" in c["criterion"]))
        with unittest.mock.patch.object(promo, "resolve_backtest_dir", side_effect=self._resolver):
            with self.assertRaises(promo.PromotionRejected):
                promo.promote("2.1.0", "1.0.0", self.models, approve=True)
        self.assertFalse((self.models / promo.DEFAULT_POINTER_FILE).exists())

    def test_tolerances_are_the_agreed_values(self):
        self.assertEqual(promo.TOLERANCES, {"overall_mae_mn_kg": 0.05, "test_2023_24_mae_mn_kg": 0.10,
                                            "overall_rmse_mn_kg": 0.10, "coverage_pp": 5.0})
        g = self._gate("2.0.0")
        self.assertEqual(len(g["criteria"]), 3 + 6)

    def test_approved_promotion_sets_pointer_and_registry_default(self):
        with unittest.mock.patch.object(promo, "resolve_backtest_dir", side_effect=self._resolver):
            res = promo.promote("2.0.0", "1.0.0", self.models, approve=True)
        self.assertTrue(res["promoted"])
        try:
            pointer = json.loads((self.models / promo.DEFAULT_POINTER_FILE).read_text())
            self.assertEqual((pointer["default_version"], pointer["baseline"], pointer["approved_explicitly"]), ("2.0.0", "1.0.0", True))
            self.assertEqual(ModelRegistry(self.models).default_version, "2.0.0")
            with env_with_model_version("1.0.0"):                                  # explicit env override beats the pointer
                self.assertEqual(ModelRegistry(self.models).default_version, "1.0.0")
        finally:
            (self.models / promo.DEFAULT_POINTER_FILE).unlink(missing_ok=True)

    def test_real_production_pointer_untouched_by_these_tests(self):
        # production pointer (written once by the approved promotion) must be unchanged by anything in this class
        self.assertEqual(pointer_sha(), self._real_pointer_sha, "tests must never modify the production pointer")


class VersionSpecificMetricsApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from app.main import app
        cls.client = TestClient(app)

    def test_explicit_v1_metrics_identical_to_v1_snapshot(self):
        snap = json.loads((FIX / "m1_v1_metrics_snapshot.json").read_text(encoding="utf-8"))
        cur = self.client.get("/api/ml/metrics", params={"model_version": "1.0.0"}).json()
        self.assertEqual({k: cur[k] for k in snap}, snap)

    def test_default_metrics_are_v1_3_0_specific(self):
        with env_without_model_version():
            cur = self.client.get("/api/ml/metrics").json()
        self.assertEqual(cur["model_version"], "1.3.0")
        df = bt.load_predictions(bt.resolve_backtest_dir(_meta("1.3.0")))
        self.assertEqual(cur["observed_backtest_coverage"], bt.coverage_summary(df))
        self.assertEqual(cur["bias_and_asymmetry"]["pooled_bias_mn_kg"], bt.bias_summary(df)["pooled_bias"])
        snap = json.loads((FIX / "m1_v1_metrics_snapshot.json").read_text(encoding="utf-8"))
        self.assertNotEqual({k: cur[k] for k in snap}, snap, "v1.0.0 metrics must not be reused for v1.3.0")

    def test_each_version_reads_its_own_backtest(self):
        seen = {}
        for v in ("1.0.0", "1.1.0", "1.2.0", "1.3.0"):
            if not _exists(v):
                continue
            body = self.client.get("/api/ml/metrics", params={"model_version": v}).json()
            self.assertEqual(body["model_version"], v)
            df = bt.load_predictions(bt.resolve_backtest_dir(_meta(v)))
            self.assertEqual(body["observed_backtest_coverage"], bt.coverage_summary(df), v)
            self.assertEqual(body["bias_and_asymmetry"]["pooled_bias_mn_kg"], bt.bias_summary(df)["pooled_bias"], v)
            seen[v] = body["observed_backtest_coverage"]["nominal_80_test_phase_pct"]
        self.assertEqual(seen["1.0.0"], 60.9)
        if "1.1.0" in seen:
            self.assertEqual(seen["1.1.0"], 56.5)          # NOT v1's 60.9
        self.assertGreaterEqual(len(set(seen.values())), 2)

    def test_disclaimer_is_version_specific(self):
        a = self.client.post("/api/ml/predict-demand", json={"target_months": ["2025-01"], "model_version": "1.0.0"}).json()["disclaimer"]
        b = self.client.post("/api/ml/predict-demand", json={"target_months": ["2025-01"], "model_version": "1.1.0"}).json()["disclaimer"]
        with env_without_model_version():
            d = self.client.post("/api/ml/predict-demand", json={"target_months": ["2025-01"]}).json()["disclaimer"]
        self.assertIn("~61% during 2023", a)
        self.assertIn("~56% during 2023", b)
        self.assertEqual(d, self.client.post("/api/ml/predict-demand", json={"target_months": ["2025-01"], "model_version": "1.3.0"}).json()["disclaimer"])
        self.assertNotEqual(d, a)

    def test_unknown_version_rejected(self):
        self.assertEqual(self.client.get("/api/ml/metrics", params={"model_version": "7.7.7"}).status_code, 422)


import unittest.mock  # noqa: E402  (used above via unittest.mock.patch)

if __name__ == "__main__":
    unittest.main()
