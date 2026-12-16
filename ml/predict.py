"""
Inference module for AssetGuard AI:
- Loads saved failure classifier and RUL regressor via joblib.
- Computes actual predict_proba failure probability.
- Computes real SHAP values using shap.TreeExplainer (or LinearExplainer).
- Estimates Remaining Useful Life from the separate regression model.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import shap

from preprocessing import FEATURE_COLUMNS, prepare_single_feature_vector

FEATURE_LABELS = {
    "temperature": "Operating Temperature",
    "vibration": "Vibration Level",
    "pressure": "System Pressure",
    "power": "Power Draw",
    "runtime_hours": "Cumulative Runtime Hours",
    "temp_delta": "Recent Temperature Rise",
    "vib_delta": "Recent Vibration Increase",
    "power_delta": "Recent Power Draw Shift",
    "temp_ratio": "Temperature vs Asset Baseline",
    "vib_ratio": "Vibration vs Asset Baseline",
    "power_ratio": "Power Draw vs Asset Baseline",
    "asset_type_code": "Asset Category Baseline",
}


class AssetHealthPredictor:
    """Singleton-friendly predictor wrapping classifier, SHAP explainer, and RUL model."""

    def __init__(
        self,
        classifier_path: str | Path,
        rul_path: str | Path,
        metadata_path: str | Path | None = None,
    ) -> None:
        self.classifier_path = Path(classifier_path)
        self.rul_path = Path(rul_path)
        self.metadata_path = Path(metadata_path) if metadata_path else self.classifier_path.parent / "model_metadata.json"

        self.classifier_bundle: Dict[str, Any] | None = None
        self.rul_bundle: Dict[str, Any] | None = None
        self.metadata: Dict[str, Any] = {}
        self.explainer: Any = None
        self._load_artifacts()

    def _load_artifacts(self) -> None:
        if self.classifier_path.exists():
            self.classifier_bundle = joblib.load(self.classifier_path)
            model = self.classifier_bundle["model"]
            algo = self.classifier_bundle.get("algorithm", "")
            bg = self.classifier_bundle.get("background_sample")
            try:
                if "Forest" in algo or "GradientBoosting" in algo:
                    self.explainer = shap.TreeExplainer(model)
                elif bg is not None:
                    self.explainer = shap.Explainer(model.predict_proba, bg)
            except Exception:
                self.explainer = None

        if self.rul_path.exists():
            self.rul_bundle = joblib.load(self.rul_path)

        if self.metadata_path.exists():
            self.metadata = json.loads(self.metadata_path.read_text(encoding="utf-8"))

    @property
    def is_loaded(self) -> bool:
        return self.classifier_bundle is not None and self.rul_bundle is not None

    @property
    def model_version(self) -> str:
        if self.classifier_bundle:
            return str(self.classifier_bundle.get("version", "1.0.0"))
        return "unavailable"

    def predict(
        self,
        asset_type: str,
        temperature: float,
        vibration: float,
        pressure: Optional[float],
        power: float,
        runtime_hours: float,
        prev_readings: Optional[List[Dict[str, float]]] = None,
    ) -> Dict[str, Any]:
        """Run trained classifier, SHAP explainer, and RUL regressor on validated input."""
        if not self.is_loaded:
            raise RuntimeError("Trained ML model artifacts are not loaded.")

        X = prepare_single_feature_vector(
            asset_type=asset_type,
            temperature=temperature,
            vibration=vibration,
            pressure=pressure,
            power=power,
            runtime_hours=runtime_hours,
            prev_readings=prev_readings,
        )

        clf = self.classifier_bundle["model"]
        prob = float(clf.predict_proba(X)[0, 1])
        prob = float(np.clip(prob, 0.0, 1.0))

        # Separate RUL regression prediction
        rul_model = self.rul_bundle["model"]
        rul_days = float(np.clip(rul_model.predict(X)[0], 0.5, 180.0))

        # Real SHAP values from trained model
        shap_factors = self._compute_shap_factors(X)

        return {
            "failure_probability": round(prob, 4),
            "rul_days": round(rul_days, 1),
            "rul_method": self.metadata.get("rul_model", {}).get(
                "estimation_method", "Degradation-based regression"
            ),
            "model_version": self.model_version,
            "shap_factors": shap_factors,
        }

    def _compute_shap_factors(self, X: Any) -> List[Dict[str, Any]]:
        """Extract per-feature SHAP contributions for the failure class (class 1)."""
        if self.explainer is None:
            return []

        if hasattr(self.explainer, "shap_values"):
            raw_shap = self.explainer.shap_values(X)
        else:
            explanation = self.explainer(X)
            raw_shap = explanation.values

        # Handle different SHAP output shapes across sklearn tree/linear/exact explainers
        if isinstance(raw_shap, list):
            # Binary classifier list: index 1 is positive (failure) class
            vals = np.asarray(raw_shap[1] if len(raw_shap) > 1 else raw_shap[0])[0]
        else:
            arr = np.asarray(raw_shap)
            if arr.ndim == 3:
                # Shape (n_samples, n_features, n_classes)
                vals = arr[0, :, 1] if arr.shape[2] > 1 else arr[0, :, 0]
            elif arr.ndim == 2:
                vals = arr[0]
            else:
                vals = arr.ravel()

        factors: List[Dict[str, Any]] = []
        row_values = X.iloc[0].to_dict()
        for idx, col in enumerate(FEATURE_COLUMNS):
            if col == "asset_type_code":
                continue
            sv = float(vals[idx])
            impact = "increased_risk" if sv > 0.005 else ("reduced_risk" if sv < -0.005 else "neutral")
            label = FEATURE_LABELS.get(col, col)
            val = round(float(row_values[col]), 2)
            if impact == "increased_risk":
                desc = f"{label} ({val}) increased failure risk (+{sv:.3f} SHAP)."
            elif impact == "reduced_risk":
                desc = f"{label} ({val}) reduced failure risk ({sv:.3f} SHAP)."
            else:
                desc = f"{label} ({val}) had minimal effect ({sv:+.3f} SHAP)."

            factors.append(
                {
                    "feature": col,
                    "label": label,
                    "value": val,
                    "shap_value": round(sv, 4),
                    "impact": impact,
                    "description": desc,
                }
            )

        factors.sort(key=lambda item: abs(item["shap_value"]), reverse=True)
        return factors
