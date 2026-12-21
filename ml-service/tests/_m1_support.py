"""Shared test helpers: keep tests independent of the developer's M1_MODEL_VERSION and never touch the real pointer."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from unittest import mock

MODELS_DIR = Path(__file__).resolve().parent.parent / "trained_models"
POINTER = MODELS_DIR / "default_version.json"


def env_without_model_version():
    """Patcher that removes M1_MODEL_VERSION (use start()/stop() or as a context manager)."""
    env = {k: v for k, v in os.environ.items() if k != "M1_MODEL_VERSION"}
    return mock.patch.dict(os.environ, env, clear=True)


def env_with_model_version(value: str):
    return mock.patch.dict(os.environ, {"M1_MODEL_VERSION": value})


def pointer_sha() -> str | None:
    return hashlib.sha256(POINTER.read_bytes()).hexdigest() if POINTER.exists() else None
