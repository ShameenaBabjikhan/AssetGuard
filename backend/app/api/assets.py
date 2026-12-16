"""Asset register and configuration endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.security import get_current_user, require_roles
from app.database.session import get_db
from app.models.models import (
    Asset,
    AssetSensorConfig,
    Building,
    MaintenanceHistory,
    Prediction,
    SensorReading,
    User,
)
from app.schemas.schemas import (
    AssetCreate,
    AssetOut,
    AssetStatusUpdate,
    AssetUpdate,
    MaintenanceHistoryOut,
    SensorConfigIn,
    SensorConfigOut,
)
from app.services.sensor_defaults import DEFAULT_SENSOR_CONFIGS

router = APIRouter(prefix="/api/assets", tags=["Assets"])


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _serialize_asset(db: Session, asset: Asset) -> AssetOut:
    latest_pred = (
        db.query(Prediction)
        .filter(Prediction.asset_id == asset.id)
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .first()
    )
    latest_reading = (
        db.query(SensorReading)
        .filter(SensorReading.asset_id == asset.id)
        .order_by(SensorReading.timestamp.desc())
        .first()
    )
    valid_count = (
        db.query(SensorReading)
        .filter(SensorReading.asset_id == asset.id, SensorReading.is_valid.is_(True))
        .count()
    )
    configs = db.query(AssetSensorConfig).filter(AssetSensorConfig.asset_id == asset.id).all()
    staleness_limit = min((c.staleness_minutes for c in configs), default=60)

    last_ts = _ensure_utc(latest_reading.timestamp) if latest_reading else None
    is_stale = bool(
        last_ts and (datetime.now(timezone.utc) - last_ts) > timedelta(minutes=staleness_limit)
    )

    return AssetOut(
        id=asset.id,
        asset_code=asset.asset_code,
        name=asset.name,
        asset_type=asset.asset_type,
        building_id=asset.building_id,
        building_name=asset.building.name if asset.building else None,
        location=asset.location,
        manufacturer=asset.manufacturer,
        model=asset.model,
        serial_number=asset.serial_number,
        install_date=asset.install_date,
        operational_status=asset.operational_status,
        min_readings_for_ml=asset.min_readings_for_ml,
        created_at=asset.created_at,
        updated_at=asset.updated_at,
        latest_health_score=latest_pred.health_score if latest_pred else None,
        latest_failure_probability=latest_pred.failure_probability if latest_pred else None,
        latest_risk_category=latest_pred.risk_category if latest_pred else "INSUFFICIENT_DATA",
        latest_rul_days=latest_pred.rul_days if latest_pred else None,
        last_reading_at=last_ts,
        is_data_stale=is_stale,
        valid_readings_count=valid_count,
    )


@router.get("", response_model=List[AssetOut])
def list_assets(
    search: Optional[str] = Query(default=None),
    asset_type: Optional[str] = Query(default=None),
    building_id: Optional[int] = Query(default=None),
    health_category: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """List assets with optional search and filtering."""
    query = db.query(Asset)
    if asset_type:
        query = query.filter(Asset.asset_type == asset_type)
    if building_id:
        query = query.filter(Asset.building_id == building_id)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            (Asset.asset_code.ilike(term))
            | (Asset.name.ilike(term))
            | (Asset.location.ilike(term))
            | (Asset.manufacturer.ilike(term))
        )

    assets = query.order_by(Asset.id.asc()).offset(offset).limit(limit).all()
    results = [_serialize_asset(db, a) for a in assets]

    if health_category:
        cat = health_category.upper()
        results = [r for r in results if r.latest_risk_category == cat]

    return results


@router.post("", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN")),
):
    """Register a new physical asset and initialize sensor operating thresholds (Admin only)."""
    building = db.query(Building).filter(Building.id == payload.building_id).first()
    if not building:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Building not found.")

    if db.query(Asset).filter(Asset.asset_code == payload.asset_code.strip().upper()).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Asset code '{payload.asset_code}' already exists.",
        )
    if db.query(Asset).filter(Asset.serial_number == payload.serial_number.strip()).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Serial number '{payload.serial_number}' already exists.",
        )

    asset = Asset(
        asset_code=payload.asset_code.strip().upper(),
        name=payload.name.strip(),
        asset_type=payload.asset_type,
        building_id=payload.building_id,
        location=payload.location.strip(),
        manufacturer=payload.manufacturer.strip(),
        model=payload.model.strip(),
        serial_number=payload.serial_number.strip(),
        install_date=payload.install_date,
        operational_status=payload.operational_status,
        min_readings_for_ml=payload.min_readings_for_ml,
    )
    db.add(asset)
    db.flush()

    configs_to_create = (
        [c.model_dump() for c in payload.sensor_configs]
        if payload.sensor_configs
        else DEFAULT_SENSOR_CONFIGS.get(payload.asset_type, DEFAULT_SENSOR_CONFIGS["Chiller"])
    )
    for cfg in configs_to_create:
        db.add(AssetSensorConfig(asset_id=asset.id, **cfg))

    db.commit()
    db.refresh(asset)
    return _serialize_asset(db, asset)


@router.get("/{asset_id}", response_model=AssetOut)
def get_asset(
    asset_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Get detailed information for a specific asset."""
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")
    return _serialize_asset(db, asset)


@router.put("/{asset_id}", response_model=AssetOut)
def update_asset(
    asset_id: int,
    payload: AssetUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN")),
):
    """Update asset metadata (Admin only)."""
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")

    update_data = payload.model_dump(exclude_unset=True)
    if "building_id" in update_data:
        if not db.query(Building).filter(Building.id == update_data["building_id"]).first():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Building not found.")

    for field, value in update_data.items():
        setattr(asset, field, value)

    db.commit()
    db.refresh(asset)
    return _serialize_asset(db, asset)


@router.patch("/{asset_id}/status", response_model=AssetOut)
def update_asset_status(
    asset_id: int,
    payload: AssetStatusUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN")),
):
    """Activate, deactivate, or set asset to maintenance mode (Admin only)."""
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")
    asset.operational_status = payload.operational_status
    db.commit()
    db.refresh(asset)
    return _serialize_asset(db, asset)


@router.get("/{asset_id}/configs", response_model=List[SensorConfigOut])
def get_asset_configs(
    asset_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")
    return db.query(AssetSensorConfig).filter(AssetSensorConfig.asset_id == asset_id).all()


@router.put("/{asset_id}/configs", response_model=List[SensorConfigOut])
def update_asset_configs(
    asset_id: int,
    configs: List[SensorConfigIn],
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN")),
):
    """Update asset-specific sensor thresholds (Admin only)."""
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")

    for cfg in configs:
        if cfg.min_valid >= cfg.max_valid:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid range for {cfg.sensor_type}: min_valid must be < max_valid.",
            )
        existing = (
            db.query(AssetSensorConfig)
            .filter(
                AssetSensorConfig.asset_id == asset_id,
                AssetSensorConfig.sensor_type == cfg.sensor_type,
            )
            .first()
        )
        if existing:
            for k, v in cfg.model_dump().items():
                setattr(existing, k, v)
        else:
            db.add(AssetSensorConfig(asset_id=asset_id, **cfg.model_dump()))

    db.commit()
    return db.query(AssetSensorConfig).filter(AssetSensorConfig.asset_id == asset_id).all()


@router.get("/{asset_id}/maintenance-history", response_model=List[MaintenanceHistoryOut])
def get_asset_maintenance_history(
    asset_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")

    records = (
        db.query(MaintenanceHistory)
        .filter(MaintenanceHistory.asset_id == asset_id)
        .order_by(MaintenanceHistory.maintenance_date.desc())
        .all()
    )
    return [
        MaintenanceHistoryOut(
            id=r.id,
            asset_id=r.asset_id,
            asset_code=asset.asset_code,
            asset_name=asset.name,
            work_order_id=r.work_order_id,
            work_order_code=r.work_order.work_order_code if r.work_order else None,
            technician_id=r.technician_id,
            technician_name=r.technician.name if r.technician else None,
            problem_identified=r.problem_identified,
            work_performed=r.work_performed,
            parts_replaced=r.parts_replaced,
            technician_notes=r.technician_notes,
            completion_status=r.completion_status,
            maintenance_date=r.maintenance_date,
        )
        for r in records
    ]
