"""Sensor reading ingestion (REST & CSV) and telemetry history endpoints."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.auth.security import get_current_user, require_roles
from app.database.session import get_db
from app.models.models import Asset, SensorReading, User
from app.schemas.schemas import (
    CSVUploadReport,
    IngestResponse,
    SensorReadingIngest,
    SensorReadingOut,
)
from app.services.ingestion_service import QuarantinedReadingError, ingest_single_reading

router = APIRouter(tags=["Sensor Readings"])


@router.post("/api/readings/ingest", response_model=IngestResponse, status_code=status.HTTP_201_CREATED)
def ingest_reading(
    payload: SensorReadingIngest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "MAINTENANCE_MANAGER")),
):
    """Ingest a single sensor reading, validate edge cases, run ML prediction, and evaluate alerts."""
    return ingest_single_reading(db=db, payload=payload, raise_on_quarantine=True)


def _parse_optional_float(raw: Optional[str]) -> Optional[float]:
    if raw is None:
        return None
    stripped = raw.strip()
    if stripped == "" or stripped.lower() in {"null", "none", "nan", "na"}:
        return None
    return float(stripped)


@router.post("/api/readings/upload", response_model=CSVUploadReport)
async def upload_readings_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "MAINTENANCE_MANAGER")),
):
    """Bulk-import sensor readings from CSV with row-level validation and rejection reporting."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv files are accepted.",
        )

    raw_bytes = await file.read()
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="CSV file exceeds 5 MB upload limit.",
        )

    try:
        decoded = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded.",
        ) from exc

    reader = csv.DictReader(io.StringIO(decoded))
    required_columns = {"asset_id", "timestamp"}
    if not reader.fieldnames or not required_columns.issubset(set(reader.fieldnames)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"CSV must contain at least columns: {sorted(required_columns)}.",
        )

    total = 0
    imported = 0
    rejected = 0
    rejection_reasons: List[Dict[str, Any]] = []
    seen_csv_keys = set()

    for row_idx, row in enumerate(reader, start=2):
        total += 1
        try:
            asset_id_raw = (row.get("asset_id") or "").strip()
            if not asset_id_raw:
                raise ValueError("Missing asset_id")
            asset_id = int(asset_id_raw)

            ts_raw = (row.get("timestamp") or "").strip()
            if not ts_raw:
                raise ValueError("Missing timestamp")
            ts_parsed = datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
            if ts_parsed.tzinfo is None:
                ts_parsed = ts_parsed.replace(tzinfo=timezone.utc)

            dup_key = (asset_id, ts_parsed.astimezone(timezone.utc).isoformat())
            if dup_key in seen_csv_keys:
                raise ValueError("Duplicate (asset_id, timestamp) within CSV file")
            seen_csv_keys.add(dup_key)

            payload = SensorReadingIngest(
                asset_id=asset_id,
                temperature=_parse_optional_float(row.get("temperature")),
                vibration=_parse_optional_float(row.get("vibration")),
                pressure=_parse_optional_float(row.get("pressure")),
                power=_parse_optional_float(row.get("power")),
                runtime_hours=_parse_optional_float(row.get("runtime_hours")),
                timestamp=ts_parsed,
                source="csv",
            )
            ingest_single_reading(db=db, payload=payload, raise_on_quarantine=False)
            imported += 1
        except QuarantinedReadingError as exc:
            rejected += 1
            rejection_reasons.append({"row": row_idx, "reason": exc.reason})
        except HTTPException as exc:
            db.rollback()
            rejected += 1
            rejection_reasons.append({"row": row_idx, "reason": exc.detail})
        except Exception as exc:
            db.rollback()
            rejected += 1
            rejection_reasons.append({"row": row_idx, "reason": str(exc)})

    return CSVUploadReport(
        total_records=total,
        imported_records=imported,
        rejected_records=rejected,
        rejection_reasons=rejection_reasons[:50],
    )


@router.get("/api/assets/{asset_id}/readings", response_model=List[SensorReadingOut])
def get_asset_readings(
    asset_id: int,
    include_invalid: bool = Query(default=True),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Retrieve sensor readings for an asset ordered newest first."""
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")

    query = db.query(SensorReading).filter(SensorReading.asset_id == asset_id)
    if not include_invalid:
        query = query.filter(SensorReading.is_valid.is_(True))

    return query.order_by(SensorReading.timestamp.desc()).limit(limit).all()


@router.get("/api/readings/latest", response_model=List[SensorReadingOut])
def get_latest_readings(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Return latest telemetry records across all assets (including data quality flags)."""
    return (
        db.query(SensorReading)
        .order_by(SensorReading.received_at.desc(), SensorReading.id.desc())
        .limit(limit)
        .all()
    )
