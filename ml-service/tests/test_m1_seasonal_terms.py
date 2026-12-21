"""Decision 4B: seasonal_mean_terms_used / warning / explanation fields describe the calculation accurately."""
from __future__ import annotations

import sys
import unittest
import warnings
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "training"))
warnings.filterwarnings("ignore")


class SeasonalTermsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from app.main import app
        cls.client = TestClient(app)

    def predict(self, target, **kw):
        r = self.client.post("/api/ml/predict-demand", json={"target_months": [target], **kw})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_three_terms_no_warning(self):
        b = self.predict("2025-06")
        p = b["predictions"][0]
        self.assertEqual([t["month"] for t in p["seasonal_mean_terms_used"]], ["2024-06", "2023-06", "2022-06"])
        self.assertEqual(p["seasonal_mean_terms_missing"], [])
        self.assertFalse([w for w in b["warnings"] if "Seasonal mean" in w])

    def test_terms_describe_the_calculation_for_every_2025_target(self):
        for m in range(1, 13):
            p = self.predict(f"2025-{m:02d}")["predictions"][0]
            mean = np.mean([t["value_mn_kg"] for t in p["seasonal_mean_terms_used"]])
            self.assertAlmostEqual(mean, p["component_forecasts"]["seasonal_mean_3yr_mn_kg"], places=3, msg=p["target_month"])

    def test_two_terms_warns_and_lists_missing_month(self):
        b = self.predict("2025-11")                       # T-36 = 2022-11 is a missing month
        p = b["predictions"][0]
        self.assertEqual(len(p["seasonal_mean_terms_used"]), 2)
        self.assertEqual(p["seasonal_mean_terms_missing"], ["2022-11"])
        warns = [w for w in b["warnings"] if "Seasonal mean" in w]
        self.assertEqual(len(warns), 1)
        self.assertIn("2 of 3", warns[0]); self.assertIn("2022-11", warns[0]); self.assertIn("no values are interpolated", warns[0])
        # unchanged calculation: still the plain mean of the two available values
        self.assertAlmostEqual(np.mean([t["value_mn_kg"] for t in p["seasonal_mean_terms_used"]]),
                               p["component_forecasts"]["seasonal_mean_3yr_mn_kg"], places=3)
        self.assertEqual(p["component_forecasts"]["seasonal_mean_3yr_mn_kg"], 19.4402)  # frozen v1 value, pre-existing behaviour

    def test_explanation_reports_months_values_and_warning(self):
        pid = self.predict("2025-11")["predictions"][0]["prediction_id"]
        e = self.client.post("/api/ml/explain-demand", json={"prediction_id": pid}).json()
        s = e["components"]["seasonal_mean_3yr"]
        self.assertEqual(s["terms_used_count"], 2); self.assertEqual(s["terms_expected"], 3)
        self.assertEqual(s["missing_months"], ["2022-11"])
        self.assertEqual([t["month"] for t in s["terms"]], ["2024-11", "2023-11"])
        self.assertIsNotNone(s["warning"])
        p = self.predict("2025-11")["predictions"][0]
        self.assertEqual([(t["month"], t["value_mn_kg"]) for t in s["terms"]],
                         [(t["month"], t["value_mn_kg"]) for t in p["seasonal_mean_terms_used"]])
        # full-term explanation has no warning
        pid3 = self.predict("2025-06")["predictions"][0]["prediction_id"]
        s3 = self.client.post("/api/ml/explain-demand", json={"prediction_id": pid3}).json()["components"]["seasonal_mean_3yr"]
        self.assertEqual(s3["terms_used_count"], 3); self.assertIsNone(s3["warning"]); self.assertEqual(s3["missing_months"], [])


if __name__ == "__main__":
    unittest.main()
