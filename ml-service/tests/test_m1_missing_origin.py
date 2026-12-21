"""Task B: a missing T-12 origin month returns HTTP 422 (not 500); valid forecasts are unchanged."""
from __future__ import annotations

import json
import sys
import unittest
import warnings
from pathlib import Path

import joblib

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "training"))

from training.m1_train import (MODEL_FILE, InsufficientHistoryError, MissingForecastOriginError,
                               predict_direct_12m)  # noqa: E402

warnings.filterwarnings("ignore")
GOLDEN = json.loads((Path(__file__).parent / "fixtures" / "m1_v1_golden.json").read_text(encoding="utf-8"))["predictions"]
# target -> missing origin (source months absent from the series: 2003-12, 2017-01, 2022-11)
GAP_TARGETS = {"2004-12": "2003-12", "2018-01": "2017-01", "2023-11": "2022-11"}


class MissingOriginFunctionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = joblib.load(MODEL_FILE)

    def test_raises_specific_error_for_each_gap(self):
        for target, origin in GAP_TARGETS.items():
            with self.subTest(target=target):
                with self.assertRaises(MissingForecastOriginError) as cm:
                    predict_direct_12m(self.bundle, target)
                self.assertIn(origin, str(cm.exception))
                self.assertIn(target, str(cm.exception))

    def test_error_is_still_a_valueerror(self):
        self.assertTrue(issubclass(MissingForecastOriginError, ValueError))

    def test_beyond_cutoff_keeps_original_error_type(self):
        with self.assertRaises(ValueError) as cm:
            predict_direct_12m(self.bundle, "2026-02")
        self.assertNotIsInstance(cm.exception, MissingForecastOriginError)

    def test_neighbouring_valid_targets_unchanged(self):
        # 2020-03 / 2020-09 / 2024-xx are in the golden fixture and must be identical
        for target in ("2020-03", "2020-09", "2024-01", "2024-06", "2024-12", "2025-06"):
            got = predict_direct_12m(self.bundle, target)
            for k, v in GOLDEN[target].items():
                self.assertEqual(got[k], v, f"{target}:{k}")


class InsufficientHistoryTests(unittest.TestCase):
    """Decision 3: fewer than 36 observed months through the origin -> clear error (HTTP 422), not 500."""

    @classmethod
    def setUpClass(cls):
        cls.bundle = joblib.load(MODEL_FILE)
        from fastapi.testclient import TestClient
        from app.main import app
        cls.client = TestClient(app)

    def test_function_raises_with_required_and_available(self):
        with self.assertRaises(InsufficientHistoryError) as cm:
            predict_direct_12m(self.bundle, "2002-12")      # origin 2001-12 -> 24 observed months
        self.assertEqual(cm.exception.required, 36)
        self.assertEqual(cm.exception.available, 24)
        self.assertTrue(issubclass(InsufficientHistoryError, ValueError))

    def test_api_422_names_minimum_and_available(self):
        r = self.client.post("/api/ml/predict-demand", json={"target_months": ["2002-12"]})
        self.assertEqual(r.status_code, 422, r.text)
        d = r.json()["detail"]
        self.assertIn("at least 36", d)
        self.assertIn("only 24", d)
        self.assertIn("2001-12", d)

    def test_boundary_exactly_36_months_is_allowed(self):
        # origin 2002-12 has exactly 36 observed months (2000-01..2002-12, no gaps) -> forecast produced
        res = predict_direct_12m(self.bundle, "2003-12")
        self.assertIn("point_forecast_mn_kg", res)

    def test_one_month_short_rejected(self):
        with self.assertRaises(InsufficientHistoryError) as cm:
            predict_direct_12m(self.bundle, "2003-11")      # origin 2002-11 -> 35 months
        self.assertEqual(cm.exception.available, 35)


class MissingOriginApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from app.main import app
        cls.client = TestClient(app)

    def post(self, body):
        return self.client.post("/api/ml/predict-demand", json=body)

    def test_422_with_clear_message_for_each_gap(self):
        for target, origin in GAP_TARGETS.items():
            with self.subTest(target=target):
                r = self.post({"target_months": [target]})
                self.assertEqual(r.status_code, 422, r.text)
                d = r.json()["detail"]
                self.assertIn(origin, d)
                self.assertIn("missing month", d)

    def test_whole_request_rejected_when_any_target_has_missing_origin(self):
        r = self.post({"target_months": ["2023-10", "2023-11", "2023-12"]})
        self.assertEqual(r.status_code, 422)
        self.assertIn("2022-11", r.json()["detail"])

    def test_adjacent_targets_still_succeed(self):
        for t in ("2023-10", "2023-12", "2017-12", "2018-02"):
            with self.subTest(target=t):
                self.assertEqual(self.post({"target_months": [t]}).status_code, 200)

    def test_explicitly_supplying_the_missing_origin_is_allowed(self):
        r = self.post({"target_months": ["2023-11"],
                       "recent_monthly_totals": [{"date": "2022-11", "total_mn_kg": 19.0}]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["predictions"][0]["uses_appended_data"])

    def test_valid_forecast_values_unchanged(self):
        r = self.post({"target_months": ["2025-01", "2025-06"], "model_version": "1.0.0"}).json()
        for p in r["predictions"]:
            self.assertEqual(p["point_forecast_mn_kg"], GOLDEN[p["target_month"]]["point_forecast_mn_kg"])


if __name__ == "__main__":
    unittest.main()
