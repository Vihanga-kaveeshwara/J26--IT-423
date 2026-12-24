"""M1 model registry, prediction-ID derivation and bounded in-memory prediction store.

Design notes
- Models are loaded ONLY by version string from the fixed trained_models directory; no API accepts a path.
- Every loaded model carries the SHA-256 of its joblib file (``artifact_sha256``) and of the training data.
- ``prediction_id`` is a content hash over every input that can affect a prediction plus the model
  fingerprint, serialised canonically, so identical requests give identical IDs.
- The prediction store is an in-memory LRU. Records do NOT survive a service restart and are NOT
  shared between server processes (each worker has its own store). A missing record yields 404.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from training.m1_train import (
    _ARTIFACT_PREFIX,
    ENSEMBLE_WEIGHTS,
    HORIZON,
    MODELS_DIR,
    PREPROCESSING_VERSION,
    BASELINE_VERSION,
)

DEFAULT_STORE_CAPACITY = 1000
DEFAULT_POINTER_FILE = "default_version.json"


class ModelVersionNotFound(Exception):
    pass


class ModelIntegrityError(Exception):
    pass


@dataclass
class LoadedModel:
    version: str
    bundle: dict[str, Any]
    metadata: dict[str, Any]
    artifact_sha256: str
    dataset_sha256: str
    _tree_explainer: Any = field(default=None, repr=False)

    @property
    def dataset_cutoff(self) -> str:
        return str(self.bundle.get("data_cutoff", ""))[:7]

    @property
    def ensemble_weights(self) -> dict[str, float]:
        return dict(self.bundle.get("ensemble_weights") or ENSEMBLE_WEIGHTS)

    @property
    def preprocessing_version(self) -> str:
        return str(self.bundle.get("preprocessing_version") or PREPROCESSING_VERSION)

    def tree_explainer(self) -> Any:
        if self._tree_explainer is None:
            import shap

            self._tree_explainer = shap.TreeExplainer(self.bundle["xgb_pipeline"].named_steps["model"])
        return self._tree_explainer


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class ModelRegistry:
    def __init__(self, models_dir: Path | None = None, default_version: str | None = None):
        self.models_dir = Path(models_dir) if models_dir else MODELS_DIR
        self._default_version = default_version
        self._cache: dict[str, LoadedModel] = {}
        self._lock = threading.Lock()

    @property
    def default_pointer_file(self) -> Path:
        return self.models_dir / DEFAULT_POINTER_FILE

    @property
    def default_version(self) -> str:
        """Served default: explicit constructor value > env M1_MODEL_VERSION > promotion pointer file > baseline 1.0.0.

        Training never writes the pointer file; only an explicitly approved promotion (m1_promotion.promote) does.
        """
        if self._default_version:
            return self._default_version
        env = os.getenv("M1_MODEL_VERSION")
        if env:
            return env
        if self.default_pointer_file.exists():
            try:
                return str(json.loads(self.default_pointer_file.read_text(encoding="utf-8"))["default_version"])
            except (OSError, KeyError, ValueError):
                pass
        return BASELINE_VERSION

    def _index(self) -> dict[str, tuple[Path, Path]]:
        found: dict[str, tuple[Path, Path]] = {}
        for meta_path in sorted(self.models_dir.glob(_ARTIFACT_PREFIX + "*_metadata.json")):
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                version = meta["model_version"]
            except (OSError, KeyError, ValueError):
                continue
            model_path = meta_path.with_name(meta_path.name.replace("_metadata.json", ".joblib"))
            if model_path.exists():
                found[version] = (model_path, meta_path)
        return found

    def versions(self) -> list[str]:
        return sorted(self._index())

    def load(self, version: str | None = None) -> LoadedModel:
        version = version or self.default_version
        with self._lock:
            cached = self._cache.get(version)
            if cached is not None:
                return cached
            index = self._index()
            if version not in index:
                raise ModelVersionNotFound(
                    f"M1 model version '{version}' is not available. Available versions: {sorted(index) or 'none'}."
                )
            model_path, meta_path = index[version]
            metadata = json.loads(meta_path.read_text(encoding="utf-8"))
            bundle = joblib.load(model_path)
            if bundle.get("version") != version:
                raise ModelIntegrityError(
                    f"Artifact {model_path.name} reports version {bundle.get('version')!r}, expected {version!r}."
                )
            loaded = LoadedModel(
                version=version,
                bundle=bundle,
                metadata=metadata,
                artifact_sha256=_sha256_file(model_path),
                dataset_sha256=str(metadata.get("cleaned_data_sha256", "")),
            )
            self._cache[version] = loaded
            return loaded


# ----------------------------------------------------------------------------
# Prediction ID
# ----------------------------------------------------------------------------

def _canon_float(v: float) -> str:
    return repr(round(float(v), 10))


def effective_appended_actuals(
    base_history: pd.Series, recent: pd.Series | None, origin: pd.Timestamp
) -> list[tuple[str, str]]:
    """Canonical list of appended/overridden actuals that can influence a prediction.

    Only values dated <= the forecast origin can affect it (direct h=12), and only those that differ
    from the stored history (new months, or changed values) matter.
    """
    if recent is None or len(recent) == 0:
        return []
    out: list[tuple[str, str]] = []
    for dt, val in sorted(recent.items()):
        ts = pd.Timestamp(dt)
        if ts > origin:
            continue
        if ts in base_history.index and _canon_float(base_history.loc[ts]) == _canon_float(val):
            continue
        out.append((ts.strftime("%Y-%m"), _canon_float(val)))
    return out


def canonical_driver_overrides(overrides: dict[tuple[str, pd.Timestamp], float] | None) -> list[tuple[str, str, str]]:
    """Canonical, order-independent form of what-if driver values (empty list when none)."""
    if not overrides:
        return []
    return sorted((d, pd.Timestamp(m).strftime("%Y-%m"), _canon_float(v)) for (d, m), v in overrides.items())


def compute_prediction_id(model: LoadedModel, target_month: str, appended: list[tuple[str, str]],
                          driver_overrides: list[tuple[str, str, str]] | None = None) -> str:
    payload = {
        "id_schema": 1,
        "model_version": model.version,
        "model_artifact_sha256": model.artifact_sha256,
        "dataset_sha256": model.dataset_sha256,
        "dataset_cutoff": model.dataset_cutoff,
        "preprocessing_version": model.preprocessing_version,
        "ensemble_weights": {k: _canon_float(v) for k, v in sorted(model.ensemble_weights.items())},
        "horizon_months": HORIZON,
        "target_month": target_month,
        "appended_actuals": appended,
    }
    if driver_overrides:  # only when what-if driver values are used: IDs of requests without them are unchanged
        payload["driver_overrides"] = driver_overrides
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return "pred_" + hashlib.sha256(blob.encode("utf-8")).hexdigest()[:32]


# ----------------------------------------------------------------------------
# LRU store
# ----------------------------------------------------------------------------

@dataclass(frozen=True)
class PredictionRecord:
    prediction_id: str
    model_version: str
    model_artifact_sha256: str
    target_month: str
    appended_actuals: tuple[tuple[str, float], ...]
    point_forecast_mn_kg: float
    component_forecasts: dict[str, float]
    transformed_feature_values: tuple[float, ...]
    driver_overrides: tuple[tuple[str, str, str], ...] = ()


class PredictionStore:
    """Thread-safe bounded LRU. In-memory only: not persistent, not shared across processes."""

    def __init__(self, capacity: int | None = None):
        if capacity is None:
            capacity = int(os.getenv("M1_PREDICTION_STORE_SIZE", DEFAULT_STORE_CAPACITY))
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self.capacity = capacity
        self._data: OrderedDict[str, PredictionRecord] = OrderedDict()
        self._lock = threading.Lock()

    def put(self, record: PredictionRecord) -> None:
        with self._lock:
            self._data[record.prediction_id] = record
            self._data.move_to_end(record.prediction_id)
            while len(self._data) > self.capacity:
                self._data.popitem(last=False)

    def get(self, prediction_id: str) -> PredictionRecord | None:
        with self._lock:
            rec = self._data.get(prediction_id)
            if rec is not None:
                self._data.move_to_end(prediction_id)
            return rec

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()
