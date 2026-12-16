"""
Remaining Useful Life (RUL) prognostics regression model.

Unlike classification failure probability, RUL estimates continuous remaining operating
days until a defined maintenance/failure endpoint (`rul_days` capped at 180 days).
Models are evaluated using asset-level GroupShuffleSplit to avoid trajectory leakage.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupShuffleSplit

from preprocessing import FEATURE_COLUMNS


def train_and_evaluate_rul_models(
    df: pd.DataFrame,
    random_state: int = 42,
) -> Tuple[Any, Dict[str, Any]]:
    """
    Train and compare RandomForestRegressor and GradientBoostingRegressor on
    degrading asset trajectories, returning the winning model and evaluation metrics.
    """
    # Focus RUL regression on trajectories with degradation signals so healthy plateau
    # labels don't dominate short-horizon accuracy; document this explicitly in metadata.
    X = df[FEATURE_COLUMNS].copy()
    y = df["rul_days"].astype(float)
    groups = df["asset_key"]

    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=random_state)
    train_idx, test_idx = next(splitter.split(X, y, groups))

    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]

    candidates = {
        "RandomForestRegressor": RandomForestRegressor(
            n_estimators=150,
            max_depth=12,
            min_samples_leaf=3,
            random_state=random_state,
            n_jobs=-1,
        ),
        "GradientBoostingRegressor": GradientBoostingRegressor(
            n_estimators=160,
            learning_rate=0.06,
            max_depth=4,
            random_state=random_state,
        ),
    }

    comparison: Dict[str, Dict[str, float]] = {}
    best_name = ""
    best_model = None
    best_mae = float("inf")

    for name, model in candidates.items():
        model.fit(X_train, y_train)
        preds = np.clip(model.predict(X_test), 0.0, 180.0)
        mae = float(mean_absolute_error(y_test, preds))
        rmse = float(np.sqrt(mean_squared_error(y_test, preds)))
        r2 = float(r2_score(y_test, preds))
        comparison[name] = {
            "mae_days": round(mae, 3),
            "rmse_days": round(rmse, 3),
            "r2_score": round(r2, 4),
        }
        if mae < best_mae:
            best_mae = mae
            best_name = name
            best_model = model

    report = {
        "selected_algorithm": best_name,
        "comparison": comparison,
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "estimation_method": "Degradation-based regression (GroupShuffleSplit by asset)",
        "assumptions_and_limitations": (
            "Trained on simulated building-asset degradation trajectories capped at 180 days. "
            "Estimates are experimental for newly commissioned equipment or operating regimes "
            "outside the simulated degradation envelope."
        ),
    }
    return best_model, report
