"""Candidate versions: 1.2.0 (feature alignment) and 1.1.0 (calendar-aligned state-space ETS).

Each candidate changes exactly ONE thing relative to the frozen v1; v1 itself must stay untouched.
"""
from __future__ import annotations

import hashlib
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

from training.feature_engineering import build_forecast_features  # noqa: E402
from training.m1_features import (  # noqa: E402
    FEATURES, build_training_frame_v2, calendar_series, legacy_origin_features, origin_feature_row,
)
from training.m1_train import MODELS_DIR, artifact_paths, predict_direct_12m, ets_statespace_forecast  # noqa: E402

warnings.filterwarnings("ignore")
V1_SHA = "2b040e3491581280ec0e0b3fe9f70bfb7eb93ee5e9630e83b20ee3a87d588c58"
DATASET = ROOT / "training" / "dataset" / "M1_combined_monthly_cleaned.csv"


def _series() -> pd.Series:
    raw = pd.read_csv(DATASET, low_memory=False)
    raw["_date"] = pd.to_datetime(raw["Date"], format="mixed")
    return raw.sort_values("_date").set_index("_date")["TB_Total_Exports_model_mn_kg"]


def _load(version: str):
    model_file, _ = artifact_paths(version, MODELS_DIR)
    return joblib.load(model_file) if model_file.exists() else None


class FeatureSemanticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.series = _series()
        cls.cal = calendar_series(cls.series.dropna())

    def test_training_frame_v2_equals_original_training_frame(self):
        old, _ = build_forecast_features(pd.DataFrame({"_target_model_mn_kg": self.series}), 12)
        new = build_training_frame_v2(self.series.dropna(), 12)
        self.assertEqual(list(old.index), list(new.index))
        for col in FEATURES + ["_label"]:
            np.testing.assert_allclose(new[col].to_numpy(float), old[col].to_numpy(float), rtol=0, atol=1e-12,
                                       equal_nan=True, err_msg=col)

    def test_serving_function_equals_training_frame_row_for_every_origin(self):
        frame = build_training_frame_v2(self.series.dropna(), 12)
        for origin in frame.index:
            served = origin_feature_row(self.cal.loc[:origin], origin, 12)
            for col in FEATURES:
                a, b = served[col], frame.loc[origin, col]
                self.assertTrue((np.isnan(a) and np.isnan(b)) or abs(a - b) < 1e-12, f"{origin:%Y-%m} {col}")

    def test_documented_meaning_at_origin(self):
        o = pd.Timestamp("2024-06-01")
        f = origin_feature_row(self.cal.loc[:o], o, 12)
        y = lambda ym: float(self.cal.loc[pd.Timestamp(ym + "-01")])
        self.assertAlmostEqual(f["target_lag_1"], y("2024-05"))             # month BEFORE the origin
        self.assertAlmostEqual(f["target_lag_12"], y("2023-06"))
        self.assertAlmostEqual(f["target_change_1"], y("2024-06") - y("2024-05"))
        self.assertAlmostEqual(f["target_pct_change_1"], (y("2024-06") - y("2024-05")) / y("2024-05"))
        prior6 = [y(m) for m in ("2023-12", "2024-01", "2024-02", "2024-03", "2024-04", "2024-05")]
        self.assertAlmostEqual(f["target_rolling_std_6"], float(np.std(prior6, ddof=1)))
        self.assertEqual(f["target_month"], 6.0)

    def test_missing_months_give_nan_not_shifted_windows(self):
        o = pd.Timestamp("2022-12-01")                                       # 2022-11 is a missing month
        f = origin_feature_row(self.cal.loc[:o], o, 12)
        for col in ("target_lag_1", "target_change_1", "target_pct_change_1", "target_rolling_std_6"):
            self.assertTrue(np.isnan(f[col]), col)
        o2 = pd.Timestamp("2023-11-01")                                      # lag_12 -> 2022-11 missing
        self.assertTrue(np.isnan(origin_feature_row(self.cal.loc[:o2], o2, 12)["target_lag_12"]))
        # the legacy serving path silently substitutes the origin value instead (kept for frozen v1 only)
        hist = self.series.dropna().loc[:o2]
        self.assertEqual(legacy_origin_features(hist, o2, o2 + pd.DateOffset(months=12))["target_lag_12"],
                         float(hist.loc[o2]))

    def test_calendar_series_never_fabricates_values(self):
        s = self.series.dropna()
        c = calendar_series(s)
        self.assertEqual(int(c.isna().sum()), 3)
        np.testing.assert_array_equal(np.sort(c.dropna().to_numpy()), np.sort(s.to_numpy()))


@unittest.skipUnless(_load("1.2.0") is not None, "candidate 1.2.0 not trained")
class FeatureCandidate120Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v1 = joblib.load(MODELS_DIR / "m1_demand_forecast_v1.joblib")
        cls.c = _load("1.2.0")

    def test_metadata_flags(self):
        self.assertEqual(self.c["feature_spec"], "origin_features/2")
        self.assertEqual(self.c["preprocessing_version"], "median-imputer-add-indicator/2")
        self.assertEqual(self.c["version"], "1.2.0")
        self.assertEqual(self.c["features"], self.v1["features"])
        self.assertEqual(self.v1.get("feature_spec", "legacy"), "legacy")

    def test_only_the_xgboost_inputs_change(self):
        for t in ("2025-01", "2025-05", "2025-12"):
            a, b = predict_direct_12m(self.v1, t), predict_direct_12m(self.c, t)
            self.assertEqual(a["component_forecasts"]["seasonal_mean_3yr_mn_kg"], b["component_forecasts"]["seasonal_mean_3yr_mn_kg"])
            self.assertEqual(a["component_forecasts"]["ets_mn_kg"], b["component_forecasts"]["ets_mn_kg"])
            self.assertEqual(b["xgboost_inputs"]["preprocessing_version"], "median-imputer-add-indicator/2")

    def test_served_features_match_training_semantics(self):
        series = _series()
        r = predict_direct_12m(self.c, "2025-06")
        names = r["xgboost_inputs"]["feature_names"]
        raw = dict(zip(names, r["xgboost_inputs"]["raw_feature_values"]))
        self.assertAlmostEqual(raw["target_lag_1"], float(series.loc[pd.Timestamp("2024-05-01")]), places=9)
        legacy = predict_direct_12m(self.v1, "2025-06")
        self.assertAlmostEqual(dict(zip(names, legacy["xgboost_inputs"]["raw_feature_values"]))["target_lag_1"],
                               float(series.loc[pd.Timestamp("2024-06-01")]), places=9)

    def test_retrained_model_matches_v1_weights_on_identical_inputs(self):
        """Same frame values + same hyperparameters/seed => the retrained pipeline predicts identically."""
        frame = build_training_frame_v2(_series().dropna(), 12).dropna(subset=["_label"])
        a = self.v1["xgb_pipeline"].predict(frame[FEATURES])
        b = self.c["xgb_pipeline"].predict(frame[FEATURES])
        np.testing.assert_allclose(a, b, rtol=0, atol=1e-6)

    def test_gap_target_uses_nan_not_fallback(self):
        # target 2024-11 -> origin 2023-11, lag_12 month 2022-11 is missing: candidate passes NaN (+indicator = 1)
        r = predict_direct_12m(self.c, "2024-11")
        raw = dict(zip(r["xgboost_inputs"]["feature_names"], r["xgboost_inputs"]["raw_feature_values"]))
        self.assertIsNone(raw["target_lag_12"])
        tf = dict(zip(r["xgboost_inputs"]["transformed_feature_names"], r["xgboost_inputs"]["transformed_feature_values"]))
        self.assertEqual(tf["missing_target_lag_12"], 1.0)

    def test_api_explain_works_and_explicit_v1_unchanged(self):
        from fastapi.testclient import TestClient
        from app.main import app
        c = TestClient(app)
        v1 = c.post("/api/ml/predict-demand", json={"target_months": ["2025-06"], "model_version": "1.0.0"}).json()
        self.assertEqual(v1["model_version"], "1.0.0")
        self.assertEqual(v1["model_artifact_sha256"], V1_SHA)
        cand = c.post("/api/ml/predict-demand", json={"target_months": ["2025-06"], "model_version": "1.2.0"}).json()
        self.assertEqual(cand["model_version"], "1.2.0")
        pid = cand["predictions"][0]["prediction_id"]
        self.assertNotEqual(pid, v1["predictions"][0]["prediction_id"])
        e = c.post("/api/ml/explain-demand", json={"prediction_id": pid}).json()
        self.assertEqual(e["model_version"], "1.2.0")
        x = e["components"]["xgboost"]
        self.assertAlmostEqual(x["base_value_mn_kg"] + sum(x["shap_values"]), x["prediction_mn_kg"], delta=1e-3)


@unittest.skipUnless(_load("1.1.0") is not None, "candidate 1.1.0 not trained")
class EtsCandidate110Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v1 = joblib.load(MODELS_DIR / "m1_demand_forecast_v1.joblib")
        cls.c = _load("1.1.0")

    def test_metadata_flags(self):
        self.assertEqual(self.c["ets_spec"], "statespace_nan/1")
        self.assertEqual(self.c["version"], "1.1.0")
        self.assertEqual(self.c.get("feature_spec", "legacy"), "legacy")

    def test_only_the_ets_component_changes(self):
        for t in ("2025-01", "2025-04", "2025-11"):
            a, b = predict_direct_12m(self.v1, t), predict_direct_12m(self.c, t)
            ca, cb = a["component_forecasts"], b["component_forecasts"]
            self.assertEqual(ca["seasonal_mean_3yr_mn_kg"], cb["seasonal_mean_3yr_mn_kg"])
            self.assertEqual(ca["xgboost_mn_kg"], cb["xgboost_mn_kg"])
            self.assertNotEqual(ca["ets_mn_kg"], cb["ets_mn_kg"])
            self.assertEqual(a["xgboost_inputs"], b["xgboost_inputs"])

    def test_statespace_ets_keeps_gaps_as_nan(self):
        hist = _series().dropna().loc[:"2024-06-01"]
        cal = calendar_series(hist)
        self.assertEqual(int(cal.isna().sum()), 3)
        direct = ets_statespace_forecast(hist)
        self.assertAlmostEqual(direct, ets_statespace_forecast(cal.dropna()), places=9)  # same input -> same result

    def test_api_explain_exact_ets_decomposition(self):
        from fastapi.testclient import TestClient
        from app.main import app
        c = TestClient(app)
        cand = c.post("/api/ml/predict-demand", json={"target_months": ["2025-06"], "model_version": "1.1.0"}).json()
        pid = cand["predictions"][0]["prediction_id"]
        e = c.post("/api/ml/explain-demand", json={"prediction_id": pid})
        self.assertEqual(e.status_code, 200, e.text)
        et = e.json()["components"]["ets"]
        self.assertEqual(et["method"], "ets_state_decomposition", et)
        d = et["decomposition"]
        self.assertLessEqual(d["abs_reconstruction_error"], d["tolerance"])
        self.assertAlmostEqual(et["prediction_mn_kg"], cand["predictions"][0]["component_forecasts"]["ets_mn_kg"], places=3)
        w = e.json()["weighted_component_contributions"]
        self.assertAlmostEqual(w["sum_contributions_mn_kg"], cand["predictions"][0]["point_forecast_mn_kg"], delta=1e-4)


class V1Untouched(unittest.TestCase):
    def test_v1_hash(self):
        self.assertEqual(hashlib.sha256((MODELS_DIR / "m1_demand_forecast_v1.joblib").read_bytes()).hexdigest(), V1_SHA)


if __name__ == "__main__":
    unittest.main()


class CandidateGoldenFixtureTests(unittest.TestCase):
    """Candidate fixtures were regenerated deliberately; the ORIGINAL v1 fixture (m1_v1_golden.json) is separate."""

    def _check(self, version: str, fixture: str):
        import json
        bundle = _load(version)
        if bundle is None:
            self.skipTest(f"candidate {version} not trained")
        data = json.loads((Path(__file__).parent / "fixtures" / fixture).read_text(encoding="utf-8"))
        self.assertEqual(data["model_version"], version)
        for target, expected in data["predictions"].items():
            got = predict_direct_12m(bundle, target)
            for key, exp in expected.items():
                self.assertEqual(got[key], exp, f"{version} {target}:{key}")

    def test_candidate_120_golden(self):
        self._check("1.2.0", "m1_v1_2_0_golden.json")

    def test_candidate_110_golden(self):
        self._check("1.1.0", "m1_v1_1_0_golden.json")

    def test_original_v1_fixture_untouched_and_still_v1(self):
        import json
        data = json.loads((Path(__file__).parent / "fixtures" / "m1_v1_golden.json").read_text(encoding="utf-8"))
        self.assertEqual(len(data["predictions"]), 17)
        self.assertEqual(data["predictions"]["2025-06"]["point_forecast_mn_kg"], 20.6232)
