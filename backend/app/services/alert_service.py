"""Alert creation, duplicate grouping via fingerprints, and resolution helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models.models import Alert, Asset, AssetSensorConfig, SensorReading


def trigger_or_group_alert(
    db: Session,
    asset: Asset,
    alert_type: str,
    severity: str,
    title: str,
    description: str,
) -> Dict[str, Any]:
    """
    Create a new OPEN alert or group into an existing OPEN alert sharing
    fingerprint = '{asset_id}:{alert_type}:OPEN'.
    """
    fingerprint = f"{asset.id}:{alert_type}:OPEN"
    now = datetime.now(timezone.utc)

    existing = (
        db.query(Alert)
        .filter(Alert.fingerprint == fingerprint, Alert.status == "OPEN")
        .first()
    )
    if existing:
        existing.occurrence_count += 1
        existing.last_detected_at = now
        existing.description = description
        # Escalate severity if newly observed condition is more severe
        rank = {"INFO": 1, "WARNING": 2, "CRITICAL": 3}
        if rank.get(severity, 1) > rank.get(existing.severity, 1):
            existing.severity = severity
        db.flush()
        return {
            "id": existing.id,
            "alert_type": existing.alert_type,
            "severity": existing.severity,
            "title": existing.title,
            "occurrence_count": existing.occurrence_count,
            "grouped": True,
        }

    alert = Alert(
        asset_id=asset.id,
        alert_type=alert_type,
        severity=severity,
        fingerprint=fingerprint,
        title=title,
        description=description,
        occurrence_count=1,
        status="OPEN",
        created_at=now,
        last_detected_at=now,
    )
    db.add(alert)
    db.flush()
    return {
        "id": alert.id,
        "alert_type": alert.alert_type,
        "severity": alert.severity,
        "title": alert.title,
        "occurrence_count": alert.occurrence_count,
        "grouped": False,
    }


def evaluate_threshold_alerts(
    db: Session,
    asset: Asset,
    reading: SensorReading,
    configs: Dict[str, AssetSensorConfig],
) -> List[Dict[str, Any]]:
    """Evaluate engineering thresholds for each present sensor metric."""
    triggered: List[Dict[str, Any]] = []
    sensor_values = {
        "temperature": reading.temperature,
        "vibration": reading.vibration,
        "pressure": reading.pressure,
        "power": reading.power,
    }

    for sensor_name, value in sensor_values.items():
        if value is None:
            continue
        cfg = configs.get(sensor_name)
        if not cfg:
            continue

        if value >= cfg.critical_threshold:
            triggered.append(
                trigger_or_group_alert(
                    db=db,
                    asset=asset,
                    alert_type=f"HIGH_{sensor_name.upper()}",
                    severity="CRITICAL",
                    title=f"Critical {sensor_name} threshold exceeded on {asset.asset_code}",
                    description=(
                        f"{sensor_name.capitalize()} reached {value} {cfg.unit} "
                        f"(critical limit: {cfg.critical_threshold} {cfg.unit})."
                    ),
                )
            )
        elif value >= cfg.warning_threshold:
            triggered.append(
                trigger_or_group_alert(
                    db=db,
                    asset=asset,
                    alert_type=f"HIGH_{sensor_name.upper()}",
                    severity="WARNING",
                    title=f"Elevated {sensor_name} warning on {asset.asset_code}",
                    description=(
                        f"{sensor_name.capitalize()} reached {value} {cfg.unit} "
                        f"(warning limit: {cfg.warning_threshold} {cfg.unit})."
                    ),
                )
            )

    return triggered
