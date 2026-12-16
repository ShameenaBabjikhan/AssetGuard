"""ML prediction, SHAP explanation, RUL estimation, and model metrics endpoints."""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.security import get_current_user, require_roles
from app.database.session import get_db
from app.models.models import Asset, MaintenanceHistory, Prediction, SensorReading, User
from app.schemas.schemas import PredictionOut
from app.services.ml_service import classify_risk_band, compute_health_score, get_predictor
from app.services.recommendation_service import generate_maintenance_recommendation

router = APIRouter(prefix="/api/predictions", tags=["Predictions & AI"])


@router.get("", response_model=List[PredictionOut])
def list_predictions(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """List latest prediction per asset or recent predictions."""
    assets = db.query(Asset).order_by(Asset.id.asc()).all()
    latest_preds: List[Prediction] = []
    for asset in assets:
        pred = (
            db.query(Prediction)
            .filter(Prediction.asset_id == asset.id)
            .order_by(Prediction.created_at.desc(), Prediction.id.desc())
            .first()
        )
        if pred:
            latest_preds.append(pred)
    return latest_preds[:limit]


@router.get("/model/metrics")
def get_model_metrics(
    _: User = Depends(get_current_user),
) -> Dict[str, Any]:
    """Return real evaluation metrics, model comparisons, and dataset scope metadata."""
    predictor = get_predictor()
    if not predictor.is_loaded:
        return {"loaded": False, "detail": "Model artifacts not loaded."}
    return {"loaded": True, "metadata": predictor.metadata}


@router.get("/{asset_id}", response_model=PredictionOut)
def get_asset_latest_prediction(
    asset_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")

    pred = (
        db.query(Prediction)
        .filter(Prediction.asset_id == asset_id)
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .first()
    )
    if not pred:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No prediction available yet for this asset (insufficient sensor history).",
        )
    return pred


@router.post("/{asset_id}/run", response_model=PredictionOut)
def run_asset_prediction(
    asset_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "MAINTENANCE_MANAGER")),
):
    """Manually trigger ML prediction, SHAP explanation, RUL, and recommendation on latest valid reading."""
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")

    valid_history = (
        db.query(SensorReading)
        .filter(SensorReading.asset_id == asset_id, SensorReading.is_valid.is_(True))
        .order_by(SensorReading.timestamp.asc())
        .all()
    )
    if len(valid_history) < asset.min_readings_for_ml:
        pred = Prediction(
            asset_id=asset.id,
            reading_id=valid_history[-1].id if valid_history else None,
            failure_probability=None,
            health_score=None,
            risk_category="INSUFFICIENT_DATA",
            rul_days=None,
            rul_method="Insufficient historical readings",
            shap_explanation=[],
            recommendation=(
                f"Cannot generate reliable ML prediction: only {len(valid_history)}/{asset.min_readings_for_ml} "
                "valid readings recorded."
            ),
            recommendation_source="fallback",
            model_version="1.0.0",
        )
        db.add(pred)
        db.commit()
        db.refresh(pred)
        return pred

    latest = valid_history[-1]
    predictor = get_predictor()
    if not predictor.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Trained ML artifacts are unavailable.",
        )

    prev_list = [
        {"temperature": r.temperature or 0.0, "vibration": r.vibration or 0.0, "power": r.power or 0.0}
        for r in valid_history[:-1]
        if r.temperature is not None and r.vibration is not None and r.power is not None
    ]
    ml_out = predictor.predict(
        asset_type=asset.asset_type,
        temperature=float(latest.temperature),
        vibration=float(latest.vibration),
        pressure=float(latest.pressure) if latest.pressure is not None else None,
        power=float(latest.power),
        runtime_hours=float(latest.runtime_hours or 0.0),
        prev_readings=prev_list,
    )

    prob = ml_out["failure_probability"]
    health_score = compute_health_score(prob, data_quality_flags=latest.data_quality_flags)
    risk_category = classify_risk_band(health_score)

    recent_maint = (
        db.query(MaintenanceHistory)
        .filter(MaintenanceHistory.asset_id == asset.id)
        .order_by(MaintenanceHistory.maintenance_date.desc())
        .limit(3)
        .all()
    )
    rec_text, rec_source = generate_maintenance_recommendation(
        {
            "asset_code": asset.asset_code,
            "asset_type": asset.asset_type,
            "model": f"{asset.manufacturer} {asset.model}",
            "current_readings": {
                "temperature": latest.temperature,
                "vibration": latest.vibration,
                "pressure": latest.pressure,
                "power": latest.power,
            },
            "failure_probability": prob,
            "health_score": health_score,
            "risk_category": risk_category,
            "rul_days": ml_out["rul_days"],
            "shap_factors": ml_out["shap_factors"][:4],
            "recent_maintenance": [
                {"date": m.maintenance_date.date().isoformat(), "work_performed": m.work_performed}
                for m in recent_maint
            ],
        }
    )

    pred = Prediction(
        asset_id=asset.id,
        reading_id=latest.id,
        failure_probability=prob,
        health_score=health_score,
        risk_category=risk_category,
        rul_days=ml_out["rul_days"],
        rul_method=ml_out["rul_method"],
        shap_explanation=ml_out["shap_factors"],
        recommendation=rec_text,
        recommendation_source=rec_source,
        model_version=ml_out["model_version"],
    )
    db.add(pred)
    db.commit()
    db.refresh(pred)
    return pred


@router.get("/{asset_id}/explanation")
def get_prediction_explanation(
    asset_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    pred = (
        db.query(Prediction)
        .filter(Prediction.asset_id == asset_id)
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .first()
    )
    if not pred:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No prediction found for asset.")
    return {
        "asset_id": asset_id,
        "prediction_id": pred.id,
        "failure_probability": pred.failure_probability,
        "health_score": pred.health_score,
        "risk_category": pred.risk_category,
        "shap_explanation": pred.shap_explanation,
        "recommendation": pred.recommendation,
        "recommendation_source": pred.recommendation_source,
    }


@router.get("/{asset_id}/rul")
def get_prediction_rul(
    asset_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")

    pred = (
        db.query(Prediction)
        .filter(Prediction.asset_id == asset_id)
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .first()
    )
    if not pred or pred.rul_days is None:
        return {
            "asset_id": asset_id,
            "estimated_remaining_days": None,
            "estimation_method": pred.rul_method if pred else "Insufficient sensor history",
            "status": "UNAVAILABLE",
        }
    return {
        "asset_id": asset_id,
        "estimated_remaining_days": pred.rul_days,
        "estimation_method": pred.rul_method,
        "status": "ESTIMATED",
        "limitation_note": "Regression estimate trained on simulated degradation trajectories; verify with physical inspection.",
    }
