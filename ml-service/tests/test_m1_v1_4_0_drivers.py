"""v1.4.0 driver-aware candidate: temporal leakage, lags/availability, missing values, optional API inputs, backward
compatibility, xgboost_inputs, M3 what-if, SHAP scope and v1.3.0 production protection.

Unit tests need no artifact. Artifact/API tests are skipped (not passed silently) if the experimental v1.4.0 artifact is absent.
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
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "training")); sys.path.insert(0, str(ROOT / "tests"))
from _m1_support import env_without_model_version, pointer_sha  # noqa: E402
from training import m1_drivers as D  # noqa: E402
from training.m1_train import MODELS_DIR, DriverNotSupportedError, artifact_paths, predict_direct_12m  # noqa: E402

warnings.filterwarnings("ignore")
V130_SHA = "f4f911671d01757d5c96515f0b091ddc225ab53ba010d055b3e39109db8cbe45"
POINTER_V130 = pointer_sha()
ART = artifact_paths("1.4.0", MODELS_DIR)
HAVE_ART = ART[0].exists() and ART[1].exists()
TS = pd.Timestamp


def synthetic_drivers() -> pd.DataFrame:
    idx = pd.date_range("2000-01-01", "2026-12-01", freq="MS")
    return pd.DataFrame({"fx_usd_lkr": 100.0 + np.arange(len(idx)) * 1.0, "oni_anomaly": np.sin(np.arange(len(idx)) / 5.0)}, index=idx)


class LagAndAvailabilityTests(unittest.TestCase):
    def test_lags_declared(self):
        self.assertEqual(D.DRIVERS["fx_usd_lkr"].lag_months, 1)
        self.assertEqual(D.DRIVERS["oni_anomaly"].lag_months, 2)

    def test_availability_limits(self):
        o = TS("2024-12-01")
        self.assertEqual(D.availability_limit("fx_usd_lkr", o), TS("2024-11-01"))
        self.assertEqual(D.availability_limit("oni_anomaly", o), TS("2024-10-01"))

    def test_feature_definitions_use_only_available_months(self):
        drv = synthetic_drivers(); o = TS("2020-06-01")
        feats, info = D.driver_feature_row(drv, o)
        fx = drv.fx_usd_lkr; on = drv.oni_anomaly
        self.assertAlmostEqual(feats["fx_logchg_3m"], np.log(fx[TS("2020-05-01")] / fx[TS("2020-02-01")]))
        self.assertAlmostEqual(feats["fx_logchg_12m"], np.log(fx[TS("2020-05-01")] / fx[TS("2019-05-01")]))
        self.assertAlmostEqual(feats["oni_latest"], on[TS("2020-04-01")])
        self.assertAlmostEqual(feats["oni_chg_3m"], on[TS("2020-04-01")] - on[TS("2020-01-01")])
        for rec in info:
            limit = TS(rec["availability_limit_month"] + "-01")
            self.assertTrue(all(TS(sv["month"] + "-01") <= limit for sv in rec["source_values"]), rec)

    def test_no_future_leakage_features_ignore_values_after_limit(self):
        """Changing any driver value dated after the availability limit must not change the features."""
        drv = synthetic_drivers(); o = TS("2018-09-01")
        base, _ = D.driver_feature_row(drv, o)
        tampered = drv.copy()
        tampered.loc[tampered.index > TS("2018-08-01"), "fx_usd_lkr"] = 9999.0  # FX limit = 2018-08
        tampered.loc[tampered.index > TS("2018-07-01"), "oni_anomaly"] = 3.9    # ONI limit = 2018-07
        self.assertEqual(base, D.driver_feature_row(tampered, o)[0])

    def test_features_change_when_value_at_limit_changes(self):
        drv = synthetic_drivers(); o = TS("2018-09-01")
        t = drv.copy(); t.loc[TS("2018-08-01"), "fx_usd_lkr"] *= 1.5; t.loc[TS("2018-07-01"), "oni_anomaly"] += 1
        a, b = D.driver_feature_row(drv, o)[0], D.driver_feature_row(t, o)[0]
        self.assertNotEqual(a["fx_logchg_3m"], b["fx_logchg_3m"]); self.assertNotEqual(a["oni_latest"], b["oni_latest"])

    def test_training_columns_equal_serving_function_on_truncated_history(self):
        """Train/serve parity: the training column for origin o equals the serving computation on data truncated at o-lag."""
        drv = synthetic_drivers(); idx = pd.date_range("2005-01-01", "2010-12-01", freq="MS")
        cols = D.build_driver_columns(drv, idx)
        for o in idx[::7]:
            trunc = drv[(drv.index <= D.availability_limit("fx_usd_lkr", o))].copy()
            trunc.loc[trunc.index > D.availability_limit("oni_anomaly", o), "oni_anomaly"] = np.nan
            row = D.driver_feature_row(trunc, o)[0]
            for c in D.DRIVER_FEATURE_NAMES:
                self.assertAlmostEqual(cols.at[o, c], row[c], places=12, msg=(o, c))


class MissingValueTests(unittest.TestCase):
    def test_missing_driver_month_is_nan_and_flagged_not_invented(self):
        drv = synthetic_drivers(); drv.loc[TS("2020-05-01"), "fx_usd_lkr"] = np.nan
        feats, info = D.driver_feature_row(drv, TS("2020-06-01"))
        self.assertTrue(np.isnan(feats["fx_logchg_3m"])); self.assertTrue(np.isnan(feats["fx_logchg_12m"]))
        st = {r["feature"]: r["status"] for r in info}
        self.assertEqual(st["fx_logchg_3m"], D.STATUS_MISSING); self.assertEqual(st["oni_latest"], D.STATUS_HISTORICAL)

    def test_origin_beyond_stored_history_is_missing(self):
        feats, info = D.driver_feature_row(synthetic_drivers(), TS("2030-01-01"))
        self.assertTrue(all(np.isnan(v) for v in feats.values()))
        self.assertTrue(all(r["status"] == D.STATUS_MISSING for r in info))


class OverrideValidationTests(unittest.TestCase):
    def test_future_value_rejected(self):
        o = TS("2024-12-01")
        with self.assertRaisesRegex(D.DriverInputError, "not be available|Future driver"):
            D.validate_driver_overrides({("fx_usd_lkr", TS("2024-12-01")): 300.0}, o, "2025-12")
        with self.assertRaises(D.DriverInputError):  # ONI lag 2: 2024-11 is still future at origin 2024-12
            D.validate_driver_overrides({("oni_anomaly", TS("2024-11-01")): 0.5}, o, "2025-12")
        D.validate_driver_overrides({("fx_usd_lkr", TS("2024-11-01")): 300.0, ("oni_anomaly", TS("2024-10-01")): 0.5}, o, "2025-12")

    def test_unknown_driver_and_out_of_range_rejected(self):
        o = TS("2024-12-01")
        with self.assertRaises(D.DriverInputError):
            D.validate_driver_overrides({("rainfall", TS("2024-01-01")): 5.0}, o, "2025-12")
        with self.assertRaises(D.DriverInputError):
            D.validate_driver_overrides({("fx_usd_lkr", TS("2024-01-01")): -3.0}, o, "2025-12")
        with self.assertRaises(D.DriverInputError):
            D.validate_driver_overrides({("oni_anomaly", TS("2024-01-01")): 12.0}, o, "2025-12")
        with self.assertRaises(D.DriverInputError):
            D.validate_driver_overrides({("oni_anomaly", TS("2024-01-01")): float("nan")}, o, "2025-12")

    def test_override_marks_scenario_status(self):
        drv = synthetic_drivers(); o = TS("2020-06-01")
        f0, _ = D.driver_feature_row(drv, o)
        f1, info = D.driver_feature_row(drv, o, {("fx_usd_lkr", TS("2020-05-01")): 500.0})
        self.assertNotEqual(f0["fx_logchg_3m"], f1["fx_logchg_3m"]); self.assertEqual(f0["oni_latest"], f1["oni_latest"])
        st = {r["feature"]: r["status"] for r in info}
        self.assertEqual(st["fx_logchg_3m"], D.STATUS_SCENARIO); self.assertEqual(st["oni_latest"], D.STATUS_HISTORICAL)


class FeatureMetadataTests(unittest.TestCase):
    def test_every_driver_feature_documented(self):
        for f in D.DRIVER_FEATURE_NAMES:
            self.assertIn(f, D.FEATURE_DESCRIPTIONS)
            lag = D.feature_lag_table([f])[f]
            self.assertGreaterEqual(min(lag["lags_months_before_origin"]), lag["availability_lag_months"])

    def test_groups(self):
        g = D.feature_groups(["target_lag_1", "target_month", "fx_logchg_3m", "oni_latest"])
        self.assertEqual(g, {"target_lag_1": "target_history", "target_month": "calendar",
                             "fx_logchg_3m": "driver:fx_usd_lkr", "oni_latest": "driver:oni_anomaly"})


class ProductionProtectionTests(unittest.TestCase):
    def test_v130_artifact_and_pointer_unchanged(self):
        self.assertEqual(hashlib.sha256(artifact_paths("1.3.0", MODELS_DIR)[0].read_bytes()).hexdigest(), V130_SHA)
        self.assertEqual(json.loads((MODELS_DIR / "default_version.json").read_text())["default_version"], "1.3.0")

    def test_default_registry_version_is_130_not_candidate(self):
        from app.services.m1_registry import ModelRegistry
        with env_without_model_version():
            self.assertEqual(ModelRegistry().default_version, "1.3.0")

    def test_v130_prediction_has_no_driver_fields_and_rejects_drivers(self):
        b = joblib.load(artifact_paths("1.3.0", MODELS_DIR)[0])
        r = predict_direct_12m(b, "2025-06")
        self.assertNotIn("driver_inputs", r); self.assertNotIn("feature_groups", r["xgboost_inputs"])
        self.assertEqual(len(r["xgboost_inputs"]["feature_names"]), 8)
        with self.assertRaises(DriverNotSupportedError):
            predict_direct_12m(b, "2025-06", None, {("fx_usd_lkr", TS("2024-01-01")): 300.0})

    def test_prediction_id_unchanged_without_driver_values(self):
        from app.services.m1_registry import ModelRegistry, canonical_driver_overrides, compute_prediction_id
        m = ModelRegistry().load("1.3.0")
        a = compute_prediction_id(m, "2025-06", [])
        self.assertEqual(a, compute_prediction_id(m, "2025-06", [], None))
        self.assertEqual(a, compute_prediction_id(m, "2025-06", [], canonical_driver_overrides({})))
        self.assertNotEqual(a, compute_prediction_id(m, "2025-06", [], canonical_driver_overrides({("fx_usd_lkr", TS("2024-01-01")): 300.0})))


def _client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


@unittest.skipUnless(HAVE_ART, "experimental v1.4.0 artifact not present")
class CandidateModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = joblib.load(ART[0]); cls.meta = json.loads(ART[1].read_text(encoding="utf-8"))
        cls.res = predict_direct_12m(cls.b, "2025-06")

    def test_bundle_specs(self):
        self.assertEqual(self.b["feature_spec"], "origin_features/3"); self.assertEqual(self.b["version"], "1.4.0")
        self.assertEqual(self.b["features"], D_FEATURES())
        self.assertIn("EXPERIMENTAL", self.meta["status"])

    def test_xgboost_inputs_complete(self):
        x = self.res["xgboost_inputs"]
        self.assertEqual(x["feature_names"], D_FEATURES())
        self.assertEqual(len(x["raw_feature_values"]), 12)
        self.assertEqual(len(x["transformed_feature_names"]), len(x["transformed_feature_values"]))
        self.assertEqual(x["transformed_feature_names"][:12], D_FEATURES())
        for f in D.DRIVER_FEATURE_NAMES:
            self.assertIn(f, x["feature_names"]); self.assertIn(f, x["transformed_feature_names"])
        self.assertIn("XGBoost component only", x["explanation_scope"])
        self.assertEqual(x["feature_groups"]["fx_logchg_3m"], "driver:fx_usd_lkr")
        self.assertEqual(len(self.res["driver_inputs"]), 4)

    def test_raw_driver_values_match_returned_inputs(self):
        x = self.res["xgboost_inputs"]; names = x["feature_names"]
        for di in self.res["driver_inputs"]:
            self.assertEqual(di["status"], "historical")
            self.assertAlmostEqual(x["raw_feature_values"][names.index(di["feature"])], di["value"], places=12)

    def test_no_driver_values_after_availability_limit_for_every_target(self):
        for t in ["2025-01", "2025-06", "2025-12"]:
            r = predict_direct_12m(self.b, t)
            for di in r["driver_inputs"]:
                lim = di["availability_limit_month"]
                self.assertTrue(all(sv["month"] <= lim for sv in di["source_values"]), (t, di))

    def test_future_driver_value_rejected(self):
        with self.assertRaises(D.DriverInputError):
            predict_direct_12m(self.b, "2025-06", None, {("fx_usd_lkr", TS("2024-06-01")): 330.0})

    def test_missing_driver_is_defaulted_and_flagged(self):
        b = dict(self.b); drv = self.b["driver_history"].copy(); drv.loc[TS("2024-05-01"), "fx_usd_lkr"] = np.nan; b["driver_history"] = drv
        r = predict_direct_12m(b, "2025-06")  # origin 2024-06 reads FX 2024-05
        st = {d["feature"]: d["status"] for d in r["driver_inputs"]}
        self.assertEqual(st["fx_logchg_3m"], D.STATUS_MISSING); self.assertEqual(st["oni_latest"], "historical")
        x = r["xgboost_inputs"]; self.assertTrue(np.isfinite(x["transformed_feature_values"]).all())  # imputed by training median

    def test_whatif_changes_xgboost_component_only(self):
        base = predict_direct_12m(self.b, "2025-07")  # origin 2024-07: FX limit 2024-06
        sc = predict_direct_12m(self.b, "2025-07", None, {("fx_usd_lkr", TS("2024-06-01")): 450.0})
        self.assertNotEqual(base["component_forecasts"]["xgboost_mn_kg"], sc["component_forecasts"]["xgboost_mn_kg"])
        self.assertEqual(base["component_forecasts"]["ets_mn_kg"], sc["component_forecasts"]["ets_mn_kg"])
        self.assertEqual(base["component_forecasts"]["seasonal_mean_3yr_mn_kg"], sc["component_forecasts"]["seasonal_mean_3yr_mn_kg"])
        i = sc["xgboost_inputs"]["feature_names"].index("fx_logchg_3m")
        fx = self.b["driver_history"]["fx_usd_lkr"]
        self.assertAlmostEqual(sc["xgboost_inputs"]["raw_feature_values"][i], np.log(450.0 / fx[TS("2024-03-01")]), places=12)
        self.assertEqual({d["feature"]: d["status"] for d in sc["driver_inputs"]}["fx_logchg_3m"], "user_scenario")

    def test_original_history_not_mutated_by_scenario(self):
        before = self.b["driver_history"].copy()
        predict_direct_12m(self.b, "2025-07", None, {("fx_usd_lkr", TS("2024-06-01")): 450.0})
        pd.testing.assert_frame_equal(before, self.b["driver_history"])

    def test_component_sum_matches_ensemble(self):
        c = self.res["component_forecasts"]
        self.assertAlmostEqual(np.mean(list(c.values())), self.res["point_forecast_mn_kg"], places=3)


def D_FEATURES():
    from training.m1_features import FEATURES
    return FEATURES + D.DRIVER_FEATURE_NAMES


@unittest.skipUnless(HAVE_ART, "experimental v1.4.0 artifact not present")
class CandidateApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = _client()

    def post(self, body):
        return self.client.post("/api/ml/predict-demand", json=body)

    def test_backward_compatible_request_default_version(self):
        with env_without_model_version():
            r = self.post({"target_months": ["2025-06"]})
        self.assertEqual(r.status_code, 200, r.text); j = r.json()
        self.assertEqual(j["model_version"], "1.3.0")
        self.assertIsNone(j["predictions"][0]["driver_inputs"])

    def test_candidate_without_driver_values(self):
        r = self.post({"target_months": ["2025-06"], "model_version": "1.4.0"})
        self.assertEqual(r.status_code, 200, r.text); p = r.json()["predictions"][0]
        self.assertEqual(len(p["xgboost_inputs"]["feature_names"]), 12)
        self.assertEqual(len(p["driver_inputs"]), 4)

    def test_driver_values_on_non_driver_model_rejected(self):
        r = self.post({"target_months": ["2025-06"], "model_version": "1.3.0",
                       "driver_values": [{"driver": "fx_usd_lkr", "month": "2024-01", "value": 300}]})
        self.assertEqual(r.status_code, 422); self.assertIn("does not use external drivers", r.text)

    def test_whatif_returns_values_used_and_distinct_ids(self):
        body = {"target_months": ["2025-07"], "model_version": "1.4.0"}
        a = self.post(body).json()["predictions"][0]
        b = self.post({**body, "driver_values": [{"driver": "fx_usd_lkr", "month": "2024-06", "value": 450}]}).json()["predictions"][0]
        self.assertNotEqual(a["prediction_id"], b["prediction_id"])
        used = [sv for di in b["driver_inputs"] for sv in di["source_values"] if sv["status"] == "user_scenario"]
        self.assertTrue(any(sv["month"] == "2024-06" and sv["value"] == 450 for sv in used))
        self.assertEqual(a["driver_inputs"][0]["availability_limit_month"], "2024-06")

    def test_future_and_invalid_driver_inputs_422(self):
        for dv in ({"driver": "fx_usd_lkr", "month": "2024-12", "value": 300},      # future at origin 2024-07
                   {"driver": "rainfall", "month": "2024-01", "value": 5},
                   {"driver": "fx_usd_lkr", "month": "2024-01", "value": -1},
                   {"driver": "oni_anomaly", "month": "2024-01", "value": 20}):
            r = self.post({"target_months": ["2025-07"], "model_version": "1.4.0", "driver_values": [dv]})
            self.assertEqual(r.status_code, 422, (dv, r.text))

    def test_duplicate_driver_values_422(self):
        dv = {"driver": "fx_usd_lkr", "month": "2024-01", "value": 300}
        self.assertEqual(self.post({"target_months": ["2025-07"], "model_version": "1.4.0", "driver_values": [dv, dv]}).status_code, 422)

    def test_unused_scenario_value_warns(self):
        r = self.post({"target_months": ["2025-07"], "model_version": "1.4.0",
                       "driver_values": [{"driver": "fx_usd_lkr", "month": "2021-01", "value": 200}]}).json()
        self.assertTrue(any("had no effect" in w for w in r["warnings"]))

    def test_explain_group_shap_scope_and_additivity(self):
        body = {"target_months": ["2025-07"], "model_version": "1.4.0",
                "driver_values": [{"driver": "fx_usd_lkr", "month": "2024-06", "value": 450}]}
        pid = self.post(body).json()["predictions"][0]["prediction_id"]
        e = self.client.post("/api/ml/explain-demand", json={"prediction_id": pid})
        self.assertEqual(e.status_code, 200, e.text); x = e.json()["components"]["xgboost"]
        self.assertIn("ONLY the XGBoost component", x["scope"])
        g = x["group_shap"]; self.assertIn("XGBoost component only", g["scope"])
        self.assertAlmostEqual(sum(g["xgboost_group_shap_mn_kg"].values()), sum(x["shap_values"]), places=9)
        self.assertIn("driver:fx_usd_lkr", g["xgboost_group_shap_mn_kg"])
        w = g["xgboost_weight_in_ensemble"]
        for k, v in g["xgboost_group_shap_mn_kg"].items():
            self.assertAlmostEqual(g["ensemble_scaled_mn_kg"][k], w * v, places=12)
        # the scenario value is reproduced in the explanation's driver inputs (what-if compatible)
        self.assertTrue(any(sv["status"] == "user_scenario" for di in x["driver_inputs"] for sv in di["source_values"]))
        self.assertEqual(len(x["feature_values"]), len(x["feature_names"]))

    def test_explain_v130_unchanged_shape(self):
        with env_without_model_version():
            pid = self.post({"target_months": ["2025-06"]}).json()["predictions"][0]["prediction_id"]
        x = self.client.post("/api/ml/explain-demand", json={"prediction_id": pid}).json()["components"]["xgboost"]
        self.assertEqual(len(x["feature_names"]), 13); self.assertNotIn("group_shap", x)

    def test_pointer_still_v130_after_api_use(self):
        self.assertEqual(pointer_sha(), POINTER_V130)


if __name__ == "__main__":
    unittest.main()
