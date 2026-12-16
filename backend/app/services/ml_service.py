"""Backend ML orchestration service wrapping trained failure classifier, SHAP, and RUL."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import get_settings

# Ensure ml/ directory is importable regardless of working directory
ML_DIR = Path(__file__).resolve().parents[3] / "ml"
if str(ML_DIR) not in sys.path:
    sys.path.insert(0, str(ML_DIR))

from predict import AssetHealthPredictor  # noqa: E402

_predictor_instance: Optional[AssetHealthPredictor] = None


def get_predictor() -> AssetHealthPredictor:
    """Lazy-load and cache trained ML predictor artifacts."""
    global _predictor_instance
    if _predictor_instance is None:
        settings = get_settings()
        _predictor_instance = AssetHealthPredictor(
            classifier_path=settings.resolve_path(settings.MODEL_PATH),
            rul_path=settings.resolve_path(settings.RUL_MODEL_PATH),
            metadata_path=settings.resolve_path(settings.MODEL_METADATA_PATH),
        )
    return _predictor_instance


def reload_predictor() -> AssetHealthPredictor:
    """Force reload of model artifacts (useful after retraining)."""
    global _predictor_instance
    _predictor_instance = None
    return get_predictor()


def compute_health_score(
    failure_probability: float,
    data_quality_flags: Optional[List[str]] = None,
) -> float:
    """
    Calculate asset health score on a 0-100 scale.
    Primary input is ML failure probability: Health Score = 100 * (1 - failure_probability),
    with a small documented penalty when mild data-quality warnings (e.g. stale feed) exist.
    """
    base_score = 100.0 * (1.0 - max(0.0, min(1.0, failure_probability)))
    flags = data_quality_flags or []
    penalty = 5.0 if "STALE_TIMESTAMP" in flags else 0.0
    return round(max(0.0, min(100.0, base_score - penalty)), 1)


def classify_risk_band(health_score: Optional[float]) -> str:
    """Map health score (0-100) to GOOD / WATCH / CRITICAL / INSUFFICIENT_DATA."""
    if health_score is None:
        return "INSUFFICIENT_DATA"
    if health_score >= 80.0:
        return "GOOD"
    if health_score >= 50.0:
        return "WATCH"
    return "CRITICAL"
