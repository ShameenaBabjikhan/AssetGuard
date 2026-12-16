"""
Training pipeline for AssetGuard AI:
1. Evaluates Logistic Regression, Random Forest, and Gradient Boosting on the
   building-asset degradation dataset using GroupShuffleSplit by asset_key
   (prevents reading leakage across train/test splits).
2. Evaluates the same model family on UCI AI4I 2020 if present locally (and documents
   its dataset scope and limitations).
3. Trains the separate Remaining Useful Life (RUL) regression model.
4. Persists trained artifacts and metadata via joblib & JSON.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupShuffleSplit, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_sample_weight

from evaluate import evaluate_binary_classifier
from preprocessing import (
    FEATURE_COLUMNS,
    load_ai4i_dataset,
    load_or_generate_dataset,
)
from rul_model import train_and_evaluate_rul_models


def evaluate_ai4i_benchmark(ai4i_df: pd.DataFrame, random_state: int = 42) -> Dict[str, Any]:
    """Benchmark classifiers on UCI AI4I 2020 dataset if available locally."""
    feature_cols = [
        "Air temperature [K]",
        "Process temperature [K]",
        "Rotational speed [rpm]",
        "Torque [Nm]",
        "Tool wear [min]",
    ]
    missing_cols = [c for c in feature_cols + ["Machine failure"] if c not in ai4i_df.columns]
    if missing_cols:
        return {"available": False, "reason": f"Missing expected AI4I columns: {missing_cols}"}

    X = ai4i_df[feature_cols].dropna()
    y = ai4i_df.loc[X.index, "Machine failure"].astype(int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=random_state
    )

    models = {
        "LogisticRegression": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(class_weight="balanced", max_iter=1000, random_state=random_state)),
            ]
        ),
        "RandomForestClassifier": RandomForestClassifier(
            n_estimators=150, class_weight="balanced", random_state=random_state, n_jobs=-1
        ),
        "GradientBoostingClassifier": GradientBoostingClassifier(
            n_estimators=120, learning_rate=0.08, random_state=random_state
        ),
    }

    results: Dict[str, Any] = {}
    for name, clf in models.items():
        if name == "GradientBoostingClassifier":
            sw = compute_sample_weight(class_weight="balanced", y=y_train)
            clf.fit(X_train, y_train, sample_weight=sw)
        else:
            clf.fit(X_train, y_train)
        y_pred = clf.predict(X_test)
        y_prob = clf.predict_proba(X_test)[:, 1]
        results[name] = evaluate_binary_classifier(y_test.to_numpy(), y_pred, y_prob)

    return {
        "available": True,
        "rows": int(len(X)),
        "positive_rate": round(float(y.mean()), 4),
        "limitation_note": (
            "UCI AI4I 2020 simulates industrial milling machines (torque, tool wear, RPM) "
            "and lacks building HVAC/elevator vibration and pressure telemetry; therefore "
            "it is used as a public benchmark rather than directly deployed on chillers/AHUs."
        ),
        "comparison": results,
    }


def train_pipeline(output_dir: str | Path | None = None, random_state: int = 42) -> Dict[str, Any]:
    """Execute full ML training and persistence pipeline."""
    base_dir = Path(__file__).resolve().parent
    models_dir = Path(output_dir) if output_dir else base_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    df = load_or_generate_dataset(base_dir / "datasets" / "building_assets_sensor_data.csv")
    X = df[FEATURE_COLUMNS].copy()
    y = df["failure_within_7d"].astype(int).to_numpy()
    groups = df["asset_key"]

    # Asset-level GroupShuffleSplit prevents readings from the same physical machine
    # appearing in both train and test sets.
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=random_state)
    train_idx, test_idx = next(splitter.split(X, y, groups))

    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y[train_idx], y[test_idx]

    candidates = {
        "LogisticRegression": Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(class_weight="balanced", max_iter=1000, random_state=random_state)),
            ]
        ),
        "RandomForestClassifier": RandomForestClassifier(
            n_estimators=180,
            max_depth=12,
            min_samples_leaf=3,
            class_weight="balanced",
            random_state=random_state,
            n_jobs=-1,
        ),
        "GradientBoostingClassifier": GradientBoostingClassifier(
            n_estimators=150,
            learning_rate=0.06,
            max_depth=4,
            random_state=random_state,
        ),
    }

    comparison: Dict[str, Any] = {}
    best_name = ""
    best_model = None
    best_score = -1.0

    for name, clf in candidates.items():
        if name == "GradientBoostingClassifier":
            sw = compute_sample_weight(class_weight="balanced", y=y_train)
            clf.fit(X_train, y_train, sample_weight=sw)
        else:
            clf.fit(X_train, y_train)

        y_pred = clf.predict(X_test)
        y_prob = clf.predict_proba(X_test)[:, 1]
        metrics = evaluate_binary_classifier(y_test, y_pred, y_prob)
        comparison[name] = metrics

        # Prefer tree ensembles when F1/ROC-AUC are competitive so TreeExplainer SHAP is exact and fast.
        composite = 0.6 * metrics["f1_score"] + 0.4 * metrics["roc_auc"]
        if composite > best_score:
            best_score = composite
            best_name = name
            best_model = clf

    # Train separate RUL prognostics regressor
    rul_model, rul_report = train_and_evaluate_rul_models(df, random_state=random_state)

    # Optional AI4I 2020 public dataset evaluation
    ai4i_df = load_ai4i_dataset(base_dir / "datasets" / "ai4i2020.csv")
    ai4i_report = (
        evaluate_ai4i_benchmark(ai4i_df, random_state=random_state)
        if ai4i_df is not None
        else {
            "available": False,
            "note": (
                "Optional local file ml/datasets/ai4i2020.csv not found. "
                "Production models trained on building-asset trajectories; download UCI AI4I 2020 "
                "CSV to ml/datasets/ai4i2020.csv to include public benchmark metrics."
            ),
        }
    )

    classifier_path = models_dir / "failure_classifier.joblib"
    rul_path = models_dir / "rul_regressor.joblib"
    metadata_path = models_dir / "model_metadata.json"

    # Compute background sample for SHAP if needed
    background_sample = X_train.sample(n=min(100, len(X_train)), random_state=random_state)

    joblib.dump(
        {
            "model": best_model,
            "algorithm": best_name,
            "feature_columns": FEATURE_COLUMNS,
            "background_sample": background_sample,
            "version": "1.0.0",
        },
        classifier_path,
    )
    joblib.dump(
        {
            "model": rul_model,
            "algorithm": rul_report["selected_algorithm"],
            "feature_columns": FEATURE_COLUMNS,
            "version": "1.0.0",
        },
        rul_path,
    )

    metadata = {
        "model_version": "1.0.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_rows": int(len(df)),
        "unique_assets": int(df["asset_key"].nunique()),
        "positive_rate": round(float(y.mean()), 4),
        "positive_class_definition": "Equipment exhibits degradation pattern indicating failure within 7 days (14-day simulated lifecycle window)",
        "prediction_horizon": "7 days (168 operating hours)",
        "split_strategy": "GroupShuffleSplit (80/20) grouped by asset_key to prevent machine leakage",
        "feature_columns": FEATURE_COLUMNS,
        "classifier": {
            "selected_algorithm": best_name,
            "comparison": comparison,
            "selected_metrics": comparison[best_name],
        },
        "rul_model": rul_report,
        "ai4i_2020_benchmark": ai4i_report,
    }

    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return metadata


if __name__ == "__main__":
    summary = train_pipeline()
    print(json.dumps(summary, indent=2))
