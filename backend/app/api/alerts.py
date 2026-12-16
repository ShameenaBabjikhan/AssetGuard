"""Alert viewing and resolution endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.security import get_current_user, require_roles
from app.database.session import get_db
from app.models.models import Alert, User
from app.schemas.schemas import AlertOut

router = APIRouter(prefix="/api/alerts", tags=["Alerts"])


def _serialize_alert(alert: Alert) -> AlertOut:
    return AlertOut(
        id=alert.id,
        asset_id=alert.asset_id,
        asset_code=alert.asset.asset_code if alert.asset else None,
        asset_name=alert.asset.name if alert.asset else None,
        alert_type=alert.alert_type,
        severity=alert.severity,
        fingerprint=alert.fingerprint,
        title=alert.title,
        description=alert.description,
        occurrence_count=alert.occurrence_count,
        status=alert.status,
        created_at=alert.created_at,
        last_detected_at=alert.last_detected_at,
        resolved_at=alert.resolved_at,
        resolved_by_id=alert.resolved_by_id,
    )


@router.get("", response_model=List[AlertOut])
def list_alerts(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    severity: Optional[str] = Query(default=None),
    asset_id: Optional[int] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    query = db.query(Alert)
    if status_filter:
        query = query.filter(Alert.status == status_filter.upper())
    if severity:
        query = query.filter(Alert.severity == severity.upper())
    if asset_id:
        query = query.filter(Alert.asset_id == asset_id)

    alerts = query.order_by(Alert.last_detected_at.desc(), Alert.id.desc()).limit(limit).all()
    return [_serialize_alert(a) for a in alerts]


@router.get("/{alert_id}", response_model=AlertOut)
def get_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    return _serialize_alert(alert)


@router.patch("/{alert_id}/resolve", response_model=AlertOut)
def resolve_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "MAINTENANCE_MANAGER")),
):
    """Resolve an active alert so future occurrences create a fresh alert."""
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
    if alert.status == "RESOLVED":
        return _serialize_alert(alert)

    alert.status = "RESOLVED"
    alert.resolved_at = datetime.now(timezone.utc)
    alert.resolved_by_id = current_user.id
    db.commit()
    db.refresh(alert)
    return _serialize_alert(alert)
