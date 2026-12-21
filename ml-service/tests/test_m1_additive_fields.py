"""Tests for the additive (backward-compatible) M1 response fields."""
from __future__ import annotations

import sys
import unittest
import warnings
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "training"))

from training.m1_train import (  # noqa: E402
    ENSEMBLE_WEIGHTS, MODEL_FILE, SELECTED_FEATURES, predict_direct_12m, xgb_transformed_feature_names,
)

warnings.filterwarnings("ignore")


class AdditiveFieldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = joblib.load(MODEL_FILE)
        cls.res = predict_direct_12m(cls.bundle, "2025-06")

    def test_weights_sum_to_one_and_match_ensemble(self):
        w = self.res["ensemble_weights"]
        self.assertAlmostEqual(sum(w.values()), 1.0)
        c = self.res["component_forecasts"]
        weighted = (w["seasonal_mean_3yr"] * c["seasonal_mean_3yr_mn_kg"]
                    + w["ets"] * c["ets_mn_kg"] + w["xgboost"] * c["xgboost_mn_kg"])
        self.assertAlmostEqual(weighted, self.res["point_forecast_mn_kg"], places=3)
        self.assertEqual(set(ENSEMBLE_WEIGHTS), set(w))

    def test_feature_names_order_matches_model(self):
        x = self.res["xgboost_inputs"]
        self.assertEqual(x["feature_names"], SELECTED_FEATURES)
        self.assertEqual(len(x["raw_feature_values"]), 8)
        self.assertEqual(len(x["transformed_feature_names"]), 13)
        self.assertEqual(len(x["transformed_feature_values"]), 13)
        self.assertEqual(x["transformed_feature_names"][:8], SELECTED_FEATURES)
        self.assertEqual(
            x["transformed_feature_names"][8:],
            ["missing_target_lag_1", "missing_target_lag_12", "missing_target_rolling_std_6",
             "missing_target_change_1", "missing_target_pct_change_1"],
        )

    def test_transformed_values_reproduce_xgboost_prediction(self):
        """The exposed 13 inputs fed directly to the model give the exact XGBoost component."""
        model = self.bundle["xgb_pipeline"].named_steps["model"]
        row = np.array([self.res["xgboost_inputs"]["transformed_feature_values"]])
        self.assertAlmostEqual(round(float(model.predict(row)[0]), 4),
                               self.res["component_forecasts"]["xgboost_mn_kg"], places=4)

    def test_missing_indicators_are_zero_when_inputs_present(self):
        x = self.res["xgboost_inputs"]
        self.assertTrue(all(v is not None for v in x["raw_feature_values"]))
        self.assertEqual(x["transformed_feature_values"][8:], [0.0] * 5)
        self.assertEqual(x["transformed_feature_values"][:8], x["raw_feature_values"])

    def test_names_helper_validates_length(self):
        self.assertEqual(len(xgb_transformed_feature_names(self.bundle["xgb_pipeline"], SELECTED_FEATURES)), 13)
        with self.assertRaises(ValueError):
            xgb_transformed_feature_names(self.bundle["xgb_pipeline"], SELECTED_FEATURES[:6])


class ApiAdditiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from app.main import app
        cls.client = TestClient(app)

    def test_response_contains_new_optional_fields(self):
        b = self.client.post("/api/ml/predict-demand", json={"target_months": ["2025-03"]}).json()
        self.assertEqual(b["dataset_cutoff"], "2024-12")
        p = b["predictions"][0]
        self.assertIn("ensemble_weights", p)
        self.assertEqual(len(p["xgboost_inputs"]["transformed_feature_values"]), 13)

    def test_appended_actuals_do_not_change_dataset_cutoff(self):
        b = self.client.post("/api/ml/predict-demand", json={
            "target_months": ["2026-01"],
            "recent_monthly_totals": [{"date": "2025-01", "total_mn_kg": 19.0}],
        }).json()
        self.assertEqual(b["dataset_cutoff"], "2024-12")
        self.assertEqual(b["latest_actual_month"], "2025-01")


if __name__ == "__main__":
    unittest.main()
