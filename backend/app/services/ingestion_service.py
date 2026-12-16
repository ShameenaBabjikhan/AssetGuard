"""
Core sensor ingestion, validation, edge-case handling, ML scoring,
and alert generation service.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.models import (
    Asset,
    AssetSensorConfig,
    MaintenanceHistory,
    Prediction,
    SensorReading,
)
from app.schemas.schemas import SensorReadingIngest
from app.services.alert_service import evaluate_threshold_alerts, trigger_or_group_alert
from app.services.ml_service import classify_risk_band, compute_health_score, get_predictor
from app.services.recommendation_service import generate_maintenance_recommendation
from app.services.sensor_defaults import DEFAULT_SENSOR_CONFIGS, REQUIRED_SENSORS_BY_TYPE
from app.websocket.manager import ws_manager


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_asset_sensor_config_map(db: Session, asset: Asset) -> Dict[str, AssetSensorConfig]:
    """Return configured sensor limits for an asset, provisioning defaults if missing."""
    configs = db.query(AssetSensorConfig).filter(AssetSensorConfig.asset_id == asset.id).all()
    if not configs:
        defaults = DEFAULT_SENSOR_CONFIGS.get(asset.asset_type, DEFAULT_SENSOR_CONFIGS["Chiller"])
        for item in defaults:
            cfg = AssetSensorConfig(asset_id=asset.id, **item)
            db.add(cfg)
            configs.append(cfg)
        db.flush()
    return {cfg.sensor_type: cfg for cfg in configs}


class QuarantinedReadingError(Exception):
    """Raised when physically invalid sensor values are quarantined."""

    def __init__(self, reason: str, reading_id: int) -> None:
        super().__init__(reason)
        self.reason = reason
        self.reading_id = reading_id


def ingest_single_reading(
    db: Session,
    payload: SensorReadingIngest,
    raise_on_quarantine: bool = True,
) -> Dict[str, Any]:
    """
    Validate, persist, score, and alert on an incoming sensor reading.
    Handles missing sensors, stale timestamps, impossible physical values,
    duplicate timestamps, unknown/inactive assets, and new assets without history.
    """
    asset = db.query(Asset).filter(Asset.id == payload.asset_id).first()
    if not asset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Asset with id {payload.asset_id} does not exist.",
        )

    if asset.operational_status == "INACTIVE":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Asset '{asset.asset_code}' is INACTIVE and cannot accept sensor readings.",
        )

    ts_utc = _ensure_utc(payload.timestamp)
    now_utc = datetime.now(timezone.utc)

    # Reject duplicate reading for the exact same asset + timestamp
    existing_readings = (
        db.query(SensorReading)
        .filter(SensorReading.asset_id == asset.id)
        .all()
    )
    for existing in existing_readings:
        if _ensure_utc(existing.timestamp) == ts_utc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Duplicate sensor reading for asset '{asset.asset_code}' at {ts_utc.isoformat()}.",
            )

    configs = get_asset_sensor_config_map(db, asset)
    sensor_values = {
        "temperature": payload.temperature,
        "vibration": payload.vibration,
        "pressure": payload.pressure,
        "power": payload.power,
        "runtime_hours": payload.runtime_hours,
    }

    # 1. Check physical validity limits (quarantine obviously wrong values like -20C chiller)
    out_of_bounds_reasons: List[str] = []
    for sensor_name, value in sensor_values.items():
        if value is None:
            continue
        cfg = configs.get(sensor_name)
        if cfg and (value < cfg.min_valid or value > cfg.max_valid):
            out_of_bounds_reasons.append(
                f"{sensor_name}={value} {cfg.unit} outside valid physical range [{cfg.min_valid}, {cfg.max_valid}] for {asset.asset_type}"
            )

    if out_of_bounds_reasons:
        reason = "; ".join(out_of_bounds_reasons)
        quarantined = SensorReading(
            asset_id=asset.id,
            temperature=payload.temperature,
            vibration=payload.vibration,
            pressure=payload.pressure,
            power=payload.power,
            runtime_hours=payload.runtime_hours,
            timestamp=ts_utc,
            received_at=now_utc,
            is_valid=False,
            validation_status="QUARANTINED",
            rejection_reason=reason,
            data_quality_flags=["OUT_OF_PHYSICAL_RANGE"],
            source=payload.source,
        )
        db.add(quarantined)
        db.flush()
        trigger_or_group_alert(
            db=db,
            asset=asset,
            alert_type="INVALID_SENSOR_READING",
            severity="WARNING",
            title=f"Quarantined invalid sensor reading on {asset.asset_code}",
            description=reason,
        )
        db.commit()
        if raise_on_quarantine:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "message": "Sensor reading quarantined due to physically invalid values.",
                    "reason": reason,
                    "quarantined_reading_id": quarantined.id,
                },
            )
        raise QuarantinedReadingError(reason=reason, reading_id=quarantined.id)

    # 2. Check missing required sensors (never impute missing required metrics with 0)
    required_sensors = REQUIRED_SENSORS_BY_TYPE.get(
        asset.asset_type, ["temperature", "vibration", "power", "runtime_hours"]
    )
    missing_required = [s for s in required_sensors if sensor_values.get(s) is None]
    data_quality_flags: List[str] = []
    data_quality_notes: List[str] = []

    for s in missing_required:
        data_quality_flags.append(f"MISSING_{s.upper()}")
    if missing_required:
        data_quality_notes.append(
            f"Missing required sensor(s): {', '.join(missing_required)}. Values were NOT imputed with 0; ML prediction skipped to prevent unreliable results."
        )

    # 3. Check delayed / stale timestamp and future timestamp anomalies
    staleness_limit = min((cfg.staleness_minutes for cfg in configs.values()), default=60)
    is_stale = (now_utc - ts_utc) > timedelta(minutes=staleness_limit)
    is_future = (ts_utc - now_utc) > timedelta(minutes=5)

    if is_future:
        reason = f"Reading timestamp {ts_utc.isoformat()} is in the future."
        quarantined = SensorReading(
            asset_id=asset.id,
            temperature=payload.temperature,
            vibration=payload.vibration,
            pressure=payload.pressure,
            power=payload.power,
            runtime_hours=payload.runtime_hours,
            timestamp=ts_utc,
            received_at=now_utc,
            is_valid=False,
            validation_status="QUARANTINED",
            rejection_reason=reason,
            data_quality_flags=["FUTURE_TIMESTAMP"],
            source=payload.source,
        )
        db.add(quarantined)
        db.commit()
        if raise_on_quarantine:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=reason)
        raise QuarantinedReadingError(reason=reason, reading_id=quarantined.id)

    if is_stale:
        data_quality_flags.append("STALE_TIMESTAMP")
        delay_mins = int((now_utc - ts_utc).total_seconds() // 60)
        data_quality_notes.append(
            f"Delayed telemetry: reading timestamp is {delay_mins} minutes old (limit: {staleness_limit} min)."
        )

    # Determine validation status
    if missing_required:
        validation_status = "PARTIAL"
        is_valid_for_ml = False
    elif is_stale:
        validation_status = "STALE"
        is_valid_for_ml = True
    else:
        validation_status = "VALID"
        is_valid_for_ml = True

    reading = SensorReading(
        asset_id=asset.id,
        temperature=payload.temperature,
        vibration=payload.vibration,
        pressure=payload.pressure,
        power=payload.power,
        runtime_hours=payload.runtime_hours,
        timestamp=ts_utc,
        received_at=now_utc,
        is_valid=is_valid_for_ml,
        validation_status=validation_status,
        rejection_reason=None,
        data_quality_flags=data_quality_flags,
        source=payload.source,
    )
    db.add(reading)
    db.flush()

    alerts_triggered: List[Dict[str, Any]] = []
    # Engineering threshold checks always run on any present sensor values
    alerts_triggered.extend(evaluate_threshold_alerts(db, asset, reading, configs))

    if missing_required:
        alerts_triggered.append(
            trigger_or_group_alert(
                db=db,
                asset=asset,
                alert_type="MISSING_SENSOR_DATA",
                severity="WARNING",
                title=f"Incomplete sensor payload on {asset.asset_code}",
                description=f"Missing required sensor fields: {', '.join(missing_required)}.",
            )
        )

    if is_stale:
        alerts_triggered.append(
            trigger_or_group_alert(
                db=db,
                asset=asset,
                alert_type="STALE_DATA",
                severity="WARNING",
                title=f"Delayed sensor telemetry on {asset.asset_code}",
                description=f"Last reading timestamp ({ts_utc.isoformat()}) exceeded staleness limit of {staleness_limit} minutes.",
            )
        )

    # 4. Run ML prediction only if payload is complete AND asset has sufficient history
    prediction: Optional[Prediction] = None
    if missing_required:
        prediction = Prediction(
            asset_id=asset.id,
            reading_id=reading.id,
            failure_probability=None,
            health_score=None,
            risk_category="INSUFFICIENT_DATA",
            rul_days=None,
            rul_method="Skipped due to missing sensor values",
            shap_explanation=[],
            recommendation=(
                f"Prediction withheld for {asset.asset_code} because required telemetry "
                f"({', '.join(missing_required)}) is missing. Inspect sensor wiring or telemetry gateway."
            ),
            recommendation_source="fallback",
            model_version="1.0.0",
        )
        db.add(prediction)
    else:
        valid_history = (
            db.query(SensorReading)
            .filter(
                SensorReading.asset_id == asset.id,
                SensorReading.is_valid.is_(True),
            )
            .order_by(SensorReading.timestamp.asc())
            .all()
        )
        if len(valid_history) < asset.min_readings_for_ml:
            msg = (
                f"New asset baseline in progress ({len(valid_history)}/{asset.min_readings_for_ml} "
                f"validated readings collected). Monitoring with configured engineering thresholds."
            )
            data_quality_notes.append(msg)
            prediction = Prediction(
                asset_id=asset.id,
                reading_id=reading.id,
                failure_probability=None,
                health_score=None,
                risk_category="INSUFFICIENT_DATA",
                rul_days=None,
                rul_method="Insufficient historical readings",
                shap_explanation=[],
                recommendation=msg,
                recommendation_source="fallback",
                model_version="1.0.0",
            )
            db.add(prediction)
        else:
            prediction = _run_ml_prediction_for_reading(
                db=db,
                asset=asset,
                reading=reading,
                valid_history=valid_history,
                data_quality_flags=data_quality_flags,
                alerts_triggered=alerts_triggered,
            )

    db.commit()
    db.refresh(reading)
    if prediction is not None:
        db.refresh(prediction)

    ws_manager.broadcast_sync(
        "reading_ingested",
        {
            "asset_id": asset.id,
            "asset_code": asset.asset_code,
            "health_score": prediction.health_score if prediction else None,
            "risk_category": prediction.risk_category if prediction else "INSUFFICIENT_DATA",
            "failure_probability": prediction.failure_probability if prediction else None,
            "alerts_triggered": len(alerts_triggered),
            "timestamp": reading.timestamp.isoformat(),
        },
    )

    return {
        "reading": reading,
        "prediction": prediction,
        "alerts_triggered": alerts_triggered,
        "data_quality_notes": data_quality_notes,
    }


def _run_ml_prediction_for_reading(
    db: Session,
    asset: Asset,
    reading: SensorReading,
    valid_history: List[SensorReading],
    data_quality_flags: List[str],
    alerts_triggered: List[Dict[str, Any]],
) -> Prediction:
    """Invoke trained classifier, SHAP explainer, RUL regressor, and recommendation engine."""
    predictor = get_predictor()
    prev_list = [
        {
            "temperature": r.temperature or 0.0,
            "vibration": r.vibration or 0.0,
            "power": r.power or 0.0,
        }
        for r in valid_history[:-1]
        if r.temperature is not None and r.vibration is not None and r.power is not None
    ]

    if not predictor.is_loaded:
        pred = Prediction(
            asset_id=asset.id,
            reading_id=reading.id,
            failure_probability=None,
            health_score=None,
            risk_category="INSUFFICIENT_DATA",
            rul_days=None,
            rul_method="ML artifacts unavailable",
            shap_explanation=[],
            recommendation="Trained ML model artifacts are not available; run ml/train.py.",
            recommendation_source="fallback",
            model_version="unavailable",
        )
        db.add(pred)
        db.flush()
        return pred

    ml_out = predictor.predict(
        asset_type=asset.asset_type,
        temperature=float(reading.temperature),
        vibration=float(reading.vibration),
        pressure=float(reading.pressure) if reading.pressure is not None else None,
        power=float(reading.power),
        runtime_hours=float(reading.runtime_hours or 0.0),
        prev_readings=prev_list,
    )

    prob = ml_out["failure_probability"]
    health_score = compute_health_score(prob, data_quality_flags=data_quality_flags)
    risk_category = classify_risk_band(health_score)

    recent_maint = (
        db.query(MaintenanceHistory)
        .filter(MaintenanceHistory.asset_id == asset.id)
        .order_by(MaintenanceHistory.maintenance_date.desc())
        .limit(3)
        .all()
    )
    maint_summary = [
        {
            "date": m.maintenance_date.date().isoformat(),
            "problem": m.problem_identified,
            "work_performed": m.work_performed,
        }
        for m in recent_maint
    ]

    rec_context = {
        "asset_code": asset.asset_code,
        "asset_type": asset.asset_type,
        "model": f"{asset.manufacturer} {asset.model}",
        "current_readings": {
            "temperature": reading.temperature,
            "vibration": reading.vibration,
            "pressure": reading.pressure,
            "power": reading.power,
            "runtime_hours": reading.runtime_hours,
        },
        "failure_probability": prob,
        "health_score": health_score,
        "risk_category": risk_category,
        "rul_days": ml_out["rul_days"],
        "shap_factors": ml_out["shap_factors"][:4],
        "recent_maintenance": maint_summary,
    }
    recommendation_text, rec_source = generate_maintenance_recommendation(rec_context)

    pred = Prediction(
        asset_id=asset.id,
        reading_id=reading.id,
        failure_probability=prob,
        health_score=health_score,
        risk_category=risk_category,
        rul_days=ml_out["rul_days"],
        rul_method=ml_out["rul_method"],
        shap_explanation=ml_out["shap_factors"],
        recommendation=recommendation_text,
        recommendation_source=rec_source,
        model_version=ml_out["model_version"],
    )
    db.add(pred)
    db.flush()

    if risk_category == "CRITICAL" or prob >= 0.7:
        alerts_triggered.append(
            trigger_or_group_alert(
                db=db,
                asset=asset,
                alert_type="HIGH_FAILURE_RISK",
                severity="CRITICAL",
                title=f"Critical failure risk predicted for {asset.asset_code}",
                description=(
                    f"Health score dropped to {health_score}/100 with {round(prob * 100, 1)}% "
                    f"predicted 7-day failure probability (est. RUL: {ml_out['rul_days']} days)."
                ),
            )
        )
    elif risk_category == "WATCH":
        alerts_triggered.append(
            trigger_or_group_alert(
                db=db,
                asset=asset,
                alert_type="DEGRADATION_WATCH",
                severity="WARNING",
                title=f"Asset health degradation watch on {asset.asset_code}",
                description=(
                    f"Health score is {health_score}/100 ({round(prob * 100, 1)}% failure probability)."
                ),
            )
        )

    return pred
