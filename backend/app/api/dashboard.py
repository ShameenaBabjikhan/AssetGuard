"""Role-specific dashboard aggregation endpoints."""

from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.alerts import _serialize_alert
from app.api.assets import _serialize_asset
from app.api.work_orders import _serialize_work_order
from app.auth.security import require_roles
from app.database.session import get_db
from app.models.models import Alert, Asset, Building, User, WorkOrder

router = APIRouter(prefix="/api/dashboard", tags=["Dashboards"])


def _compute_asset_summary(db: Session) -> Dict[str, Any]:
    assets = db.query(Asset).order_by(Asset.id.asc()).all()
    serialized = [_serialize_asset(db, a) for a in assets]

    good = sum(1 for a in serialized if a.latest_risk_category == "GOOD")
    watch = sum(1 for a in serialized if a.latest_risk_category == "WATCH")
    critical = sum(1 for a in serialized if a.latest_risk_category == "CRITICAL")
    insufficient = sum(1 for a in serialized if a.latest_risk_category == "INSUFFICIENT_DATA")
    stale = sum(1 for a in serialized if a.is_data_stale)

    predicted_failures = sorted(
        [a for a in serialized if (a.latest_failure_probability or 0) >= 0.4],
        key=lambda x: x.latest_failure_probability or 0,
        reverse=True,
    )

    return {
        "total_assets": len(serialized),
        "healthy_assets": good,
        "watch_assets": watch,
        "critical_assets": critical,
        "insufficient_data_assets": insufficient,
        "stale_assets": stale,
        "health_distribution": [
            {"band": "Good", "count": good},
            {"band": "Watch", "count": watch},
            {"band": "Critical", "count": critical},
            {"band": "Insufficient Data", "count": insufficient},
        ],
        "assets": serialized,
        "upcoming_predicted_failures": predicted_failures[:8],
    }


@router.get("/admin")
def admin_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN")),
) -> Dict[str, Any]:
    """System-wide operational overview for Admins."""
    summary = _compute_asset_summary(db)
    open_alerts = (
        db.query(Alert)
        .filter(Alert.status == "OPEN")
        .order_by(Alert.last_detected_at.desc())
        .limit(10)
        .all()
    )
    open_work_orders = (
        db.query(WorkOrder)
        .filter(WorkOrder.status.in_(["OPEN", "ASSIGNED", "IN_PROGRESS"]))
        .order_by(WorkOrder.created_at.desc())
        .limit(10)
        .all()
    )

    return {
        "kpis": {
            "total_assets": summary["total_assets"],
            "healthy_assets": summary["healthy_assets"],
            "watch_assets": summary["watch_assets"],
            "critical_assets": summary["critical_assets"],
            "insufficient_data_assets": summary["insufficient_data_assets"],
            "total_buildings": db.query(Building).count(),
            "total_users": db.query(User).count(),
            "open_alerts": db.query(Alert).filter(Alert.status == "OPEN").count(),
            "open_work_orders": db.query(WorkOrder)
            .filter(WorkOrder.status.in_(["OPEN", "ASSIGNED", "IN_PROGRESS"]))
            .count(),
        },
        "health_distribution": summary["health_distribution"],
        "upcoming_predicted_failures": summary["upcoming_predicted_failures"],
        "recent_alerts": [_serialize_alert(a) for a in open_alerts],
        "open_work_orders": [_serialize_work_order(wo) for wo in open_work_orders],
    }


@router.get("/manager")
def manager_dashboard(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "MAINTENANCE_MANAGER")),
) -> Dict[str, Any]:
    """Reliability & work-order operations overview for Maintenance Managers."""
    summary = _compute_asset_summary(db)
    recent_alerts = (
        db.query(Alert)
        .filter(Alert.status == "OPEN")
        .order_by(Alert.last_detected_at.desc())
        .limit(12)
        .all()
    )
    pending_orders = (
        db.query(WorkOrder)
        .filter(WorkOrder.status.in_(["OPEN", "ASSIGNED", "IN_PROGRESS"]))
        .order_by(WorkOrder.created_at.desc())
        .limit(12)
        .all()
    )
    technicians = (
        db.query(User).filter(User.role == "TECHNICIAN", User.is_active.is_(True)).all()
    )
    tech_workload: List[Dict[str, Any]] = []
    for tech in technicians:
        active_cnt = (
            db.query(WorkOrder)
            .filter(
                WorkOrder.assigned_technician_id == tech.id,
                WorkOrder.status.in_(["ASSIGNED", "IN_PROGRESS"]),
            )
            .count()
        )
        completed_cnt = (
            db.query(WorkOrder)
            .filter(
                WorkOrder.assigned_technician_id == tech.id,
                WorkOrder.status == "COMPLETED",
            )
            .count()
        )
        tech_workload.append(
            {
                "id": tech.id,
                "name": tech.name,
                "email": tech.email,
                "active_work_orders": active_cnt,
                "completed_work_orders": completed_cnt,
            }
        )

    return {
        "kpis": {
            "total_assets": summary["total_assets"],
            "healthy_assets": summary["healthy_assets"],
            "watch_assets": summary["watch_assets"],
            "critical_assets": summary["critical_assets"],
            "predicted_failures_count": len(summary["upcoming_predicted_failures"]),
            "open_alerts": db.query(Alert).filter(Alert.status == "OPEN").count(),
            "pending_work_orders": db.query(WorkOrder)
            .filter(WorkOrder.status.in_(["OPEN", "ASSIGNED", "IN_PROGRESS"]))
            .count(),
        },
        "health_distribution": summary["health_distribution"],
        "upcoming_predicted_failures": summary["upcoming_predicted_failures"],
        "recent_alerts": [_serialize_alert(a) for a in recent_alerts],
        "pending_work_orders": [_serialize_work_order(wo) for wo in pending_orders],
        "technician_workload": tech_workload,
    }


@router.get("/technician")
def technician_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("TECHNICIAN", "ADMIN", "MAINTENANCE_MANAGER")),
) -> Dict[str, Any]:
    """Assigned work orders and task queue for Technicians."""
    assigned = (
        db.query(WorkOrder)
        .filter(WorkOrder.assigned_technician_id == current_user.id)
        .order_by(WorkOrder.created_at.desc())
        .all()
    )

    active = [wo for wo in assigned if wo.status in ("ASSIGNED", "IN_PROGRESS")]
    high_priority = [wo for wo in active if wo.priority in ("HIGH", "CRITICAL")]
    in_progress = [wo for wo in assigned if wo.status == "IN_PROGRESS"]
    completed = [wo for wo in assigned if wo.status == "COMPLETED"]

    return {
        "kpis": {
            "assigned_tasks": len(active),
            "high_priority_tasks": len(high_priority),
            "in_progress_tasks": len(in_progress),
            "completed_tasks": len(completed),
        },
        "assigned_work_orders": [_serialize_work_order(wo) for wo in active],
        "recent_completed": [_serialize_work_order(wo) for wo in completed[:8]],
    }
