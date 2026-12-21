"""Baseline regression tests for the frozen M1 v1 forecasting behaviour.

These tests pin the CURRENT behaviour (written before any contract change):
- forecast values equal the golden fixture captured from the unmodified code,
- the ensemble is an equal-weight mean of the three components,
- direct 12-month origin slicing (no data after T-12 is used),
- history is never mutated by appended/overridden actuals,
- the v1 baseline artifact files are byte-identical to the recorded hashes,
- the legacy response fields remain present on the HTTP API.

Run from ml-service/:  .venv/Scripts/python.exe -B -m unittest discover -s tests -v
"""

from __future__ import annotations

import hashlib
import json
import sys
import unittest
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "training"))

from training.m1_train import (  # noqa: E402
    MODEL_FILE,
    METADATA_FILE,
    SELECTED_FEATURES,
    predict_direct_12m,
)

warnings.filterwarnings("ignore")

GOLDEN = json.loads((Path(__file__).parent / "fixtures" / "m1_v1_golden.json").read_text(encoding="utf-8"))["predictions"]

# SHA-256 of the frozen v1 baseline artifacts (recorded before any modification).
V1_JOBLIB_SHA256 = "2b040e3491581280ec0e0b3fe9f70bfb7eb93ee5e9630e83b20ee3a87d588c58"
V1_METADATA_SHA256 = "8ca232191e24a13fa6193fbfaa70114e2d0e3b7397801b8f97e29e46dd54971b"

LEGACY_PREDICTION_FIELDS = {
    "target_month", "forecast_origin_month", "data_cutoff_used", "horizon_months",
    "point_forecast_mn_kg", "uses_appended_data", "interval_50", "interval_80", "component_forecasts",
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class BaselineArtifactTests(unittest.TestCase):
    def test_v1_artifacts_unchanged(self):
        self.assertEqual(_sha(MODEL_FILE), V1_JOBLIB_SHA256, "v1 joblib must never be overwritten")
        self.assertEqual(_sha(METADATA_FILE), V1_METADATA_SHA256, "v1 metadata must never be overwritten")

    def test_bundle_shape_and_feature_order(self):
        b = joblib.load(MODEL_FILE)
        self.assertEqual(b["version"], "1.0.0")
        self.assertEqual(b["features"], SELECTED_FEATURES)
        self.assertEqual(len(SELECTED_FEATURES), 8)
        # 8 declared features + 5 missing-indicator columns appended by the imputer
        self.assertEqual(b["xgb_pipeline"].named_steps["model"].n_features_in_, 13)
        self.assertEqual(b["data_cutoff"], "2024-12-01")


class GoldenForecastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = joblib.load(MODEL_FILE)

    def test_values_match_golden(self):
        for target, expected in GOLDEN.items():
            with self.subTest(target=target):
                got = predict_direct_12m(self.bundle, target)
                # Every legacy value is reproduced exactly (additive fields may exist).
                for key, exp in expected.items():
                    self.assertEqual(got[key], exp, f"{target}:{key}")

    def test_ensemble_is_equal_weight_mean(self):
        for target in ("2025-01", "2025-06", "2025-12"):
            res = predict_direct_12m(self.bundle, target)
            c = res["component_forecasts"]
            mean = np.mean([c["seasonal_mean_3yr_mn_kg"], c["ets_mn_kg"], c["xgboost_mn_kg"]])
            # components are rounded to 4 dp in the response
            self.assertAlmostEqual(res["point_forecast_mn_kg"], mean, places=3)

    def test_origin_is_target_minus_12(self):
        res = predict_direct_12m(self.bundle, "2025-06")
        self.assertEqual(res["forecast_origin_month"], "2024-06")
        self.assertEqual(res["horizon_months"], 12)

    def test_no_leakage_from_data_after_origin(self):
        """Appending later actuals must not change a forecast whose origin precedes them."""
        base = predict_direct_12m(self.bundle, "2025-03")  # origin 2024-03
        extra = pd.Series({pd.Timestamp("2025-01-01"): 19.0, pd.Timestamp("2025-02-01"): 19.5})
        after = predict_direct_12m(self.bundle, "2025-03", extra)
        for key in ("point_forecast_mn_kg", "component_forecasts", "interval_50", "interval_80"):
            self.assertEqual(base[key], after[key])

    def test_origin_beyond_history_raises(self):
        with self.assertRaises(ValueError):
            predict_direct_12m(self.bundle, "2026-02")  # origin 2025-02 > cutoff 2024-12

    def test_history_not_mutated(self):
        before = self.bundle["history_series"].copy()
        extra = pd.Series({pd.Timestamp("2025-01-01"): 19.0})
        predict_direct_12m(self.bundle, "2026-01", extra)
        pd.testing.assert_series_equal(self.bundle["history_series"], before)

    def test_intervals_ordered_and_nonnegative(self):
        for target in GOLDEN:
            r = predict_direct_12m(self.bundle, target)
            self.assertLessEqual(r["interval_80"]["lower_mn_kg"], r["interval_50"]["lower_mn_kg"])
            self.assertGreaterEqual(r["interval_80"]["upper_mn_kg"], r["interval_50"]["upper_mn_kg"])
            self.assertGreaterEqual(r["interval_80"]["lower_mn_kg"], 0.0)


class ApiBaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from app.main import app
        cls.client = TestClient(app)

    def test_predict_demand_legacy_contract(self):
        r = self.client.post("/api/ml/predict-demand",
                             json={"target_months": ["2025-01", "2025-02"], "model_version": "1.0.0"})   # explicit: v1 contract
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        for k in ("success", "model_version", "latest_actual_month", "disclaimer", "warnings",
                  "overrides_applied", "predictions"):
            self.assertIn(k, body)
        self.assertEqual(body["model_version"], "1.0.0")
        self.assertEqual(body["latest_actual_month"], "2024-12")
        for p in body["predictions"]:
            self.assertTrue(LEGACY_PREDICTION_FIELDS <= set(p), LEGACY_PREDICTION_FIELDS - set(p))
        for p in body["predictions"]:
            g = GOLDEN[p["target_month"]]
            self.assertEqual(p["point_forecast_mn_kg"], g["point_forecast_mn_kg"])
            self.assertEqual(p["component_forecasts"], g["component_forecasts"])

    def test_date_validation(self):
        r = self.client.post("/api/ml/predict-demand", json={"target_months": ["2026-02"]})
        self.assertEqual(r.status_code, 422)
        r = self.client.post("/api/ml/predict-demand", json={"target_months": ["2025-02", "2025-01"]})
        self.assertEqual(r.status_code, 422)

    def test_existing_month_override_requires_flag(self):
        r = self.client.post("/api/ml/predict-demand", json={
            "target_months": ["2025-01"],
            "recent_monthly_totals": [{"date": "2024-12", "total_mn_kg": 19.0}],
        })
        self.assertEqual(r.status_code, 422)

    def test_model_and_metrics_endpoints(self):
        m = self.client.get("/api/ml/model", params={"model_version": "1.0.0"}).json()
        self.assertEqual(m["model_version"], "1.0.0")
        self.assertEqual(m["features"], SELECTED_FEATURES)
        self.assertEqual(self.client.get("/api/ml/metrics", params={"model_version": "1.0.0"}).status_code, 200)

    def test_csv_datasets_not_modified_by_requests(self):
        ds = ROOT / "training" / "dataset" / "M1_combined_monthly_cleaned.csv"
        before = _sha(ds)
        self.client.post("/api/ml/predict-demand", json={
            "target_months": ["2026-01"],
            "recent_monthly_totals": [{"date": "2025-01", "total_mn_kg": 19.0}],
        })
        self.assertEqual(_sha(ds), before)


if __name__ == "__main__":
    unittest.main()
