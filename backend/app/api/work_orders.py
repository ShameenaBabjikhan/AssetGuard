"""Work order lifecycle and maintenance history endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.security import get_current_user, require_roles
from app.database.session import get_db
from app.models.models import Alert, Asset, MaintenanceHistory, User, WorkOrder
from app.schemas.schemas import (
    MaintenanceHistoryOut,
    WorkOrderAssign,
    WorkOrderComplete,
    WorkOrderCreate,
    WorkOrderOut,
    WorkOrderStatusUpdate,
)
from app.websocket.manager import ws_manager

router = APIRouter(tags=["Work Orders & Maintenance"])

ALLOWED_TRANSITIONS = {
    "OPEN": {"ASSIGNED", "CANCELLED"},
    "ASSIGNED": {"IN_PROGRESS", "CANCELLED"},
    "IN_PROGRESS": {"COMPLETED", "CANCELLED"},
    "COMPLETED": set(),
    "CANCELLED": set(),
}


def _serialize_history(record: MaintenanceHistory) -> MaintenanceHistoryOut:
    return MaintenanceHistoryOut(
        id=record.id,
        asset_id=record.asset_id,
        asset_code=record.asset.asset_code if record.asset else None,
        asset_name=record.asset.name if record.asset else None,
        work_order_id=record.work_order_id,
        work_order_code=record.work_order.work_order_code if record.work_order else None,
        technician_id=record.technician_id,
        technician_name=record.technician.name if record.technician else None,
        problem_identified=record.problem_identified,
        work_performed=record.work_performed,
        parts_replaced=record.parts_replaced,
        technician_notes=record.technician_notes,
        completion_status=record.completion_status,
        maintenance_date=record.maintenance_date,
    )


def _serialize_work_order(wo: WorkOrder) -> WorkOrderOut:
    return WorkOrderOut(
        id=wo.id,
        work_order_code=wo.work_order_code,
        asset_id=wo.asset_id,
        asset_code=wo.asset.asset_code if wo.asset else None,
        asset_name=wo.asset.name if wo.asset else None,
        alert_id=wo.alert_id,
        created_by_id=wo.created_by_id,
        assigned_technician_id=wo.assigned_technician_id,
        assigned_technician_name=wo.assigned_technician.name if wo.assigned_technician else None,
        title=wo.title,
        description=wo.description,
        priority=wo.priority,
        status=wo.status,
        due_date=wo.due_date,
        created_at=wo.created_at,
        updated_at=wo.updated_at,
        completed_at=wo.completed_at,
        maintenance_record=_serialize_history(wo.maintenance_record) if wo.maintenance_record else None,
    )


@router.get("/api/work-orders", response_model=List[WorkOrderOut])
def list_work_orders(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    asset_id: Optional[int] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List work orders; technicians only see their assigned work orders."""
    query = db.query(WorkOrder)
    if current_user.role == "TECHNICIAN":
        query = query.filter(WorkOrder.assigned_technician_id == current_user.id)
    if status_filter:
        query = query.filter(WorkOrder.status == status_filter.upper())
    if priority:
        query = query.filter(WorkOrder.priority == priority.upper())
    if asset_id:
        query = query.filter(WorkOrder.asset_id == asset_id)

    orders = query.order_by(WorkOrder.created_at.desc(), WorkOrder.id.desc()).limit(limit).all()
    return [_serialize_work_order(wo) for wo in orders]


@router.post("/api/work-orders", response_model=WorkOrderOut, status_code=status.HTTP_201_CREATED)
def create_work_order(
    payload: WorkOrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "MAINTENANCE_MANAGER")),
):
    """Create a maintenance work order, preventing duplicates for an already-open alert."""
    asset = db.query(Asset).filter(Asset.id == payload.asset_id).first()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")

    if payload.alert_id is not None:
        alert = db.query(Alert).filter(Alert.id == payload.alert_id).first()
        if not alert:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found.")
        if alert.asset_id != payload.asset_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Alert does not belong to the specified asset.",
            )
        existing_open = (
            db.query(WorkOrder)
            .filter(
                WorkOrder.alert_id == payload.alert_id,
                WorkOrder.status.in_(["OPEN", "ASSIGNED", "IN_PROGRESS"]),
            )
            .first()
        )
        if existing_open:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"An active work order ({existing_open.work_order_code}) already exists for this alert.",
            )

    initial_status = "OPEN"
    if payload.assigned_technician_id is not None:
        tech = (
            db.query(User)
            .filter(User.id == payload.assigned_technician_id, User.role == "TECHNICIAN", User.is_active.is_(True))
            .first()
        )
        if not tech:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assigned technician not found.")
        initial_status = "ASSIGNED"

    count = db.query(WorkOrder).count() + 1
    wo_code = f"WO-{count:04d}"
    while db.query(WorkOrder).filter(WorkOrder.work_order_code == wo_code).first():
        count += 1
        wo_code = f"WO-{count:04d}"

    wo = WorkOrder(
        work_order_code=wo_code,
        asset_id=payload.asset_id,
        alert_id=payload.alert_id,
        created_by_id=current_user.id,
        assigned_technician_id=payload.assigned_technician_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        priority=payload.priority,
        status=initial_status,
        due_date=payload.due_date,
    )
    db.add(wo)
    db.commit()
    db.refresh(wo)
    ws_manager.broadcast_sync("work_order_updated", {"work_order_id": wo.id, "status": wo.status})
    return _serialize_work_order(wo)


@router.get("/api/work-orders/{work_order_id}", response_model=WorkOrderOut)
def get_work_order(
    work_order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work order not found.")
    if current_user.role == "TECHNICIAN" and wo.assigned_technician_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not assigned to this work order.")
    return _serialize_work_order(wo)


@router.patch("/api/work-orders/{work_order_id}/assign", response_model=WorkOrderOut)
def assign_work_order(
    work_order_id: int,
    payload: WorkOrderAssign,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "MAINTENANCE_MANAGER")),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work order not found.")
    if wo.status in ("COMPLETED", "CANCELLED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot assign work order in terminal status '{wo.status}'.",
        )

    tech = (
        db.query(User)
        .filter(User.id == payload.technician_id, User.role == "TECHNICIAN", User.is_active.is_(True))
        .first()
    )
    if not tech:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active technician not found.")

    wo.assigned_technician_id = tech.id
    if wo.status == "OPEN":
        wo.status = "ASSIGNED"
    db.commit()
    db.refresh(wo)
    ws_manager.broadcast_sync("work_order_updated", {"work_order_id": wo.id, "status": wo.status})
    return _serialize_work_order(wo)


@router.patch("/api/work-orders/{work_order_id}/status", response_model=WorkOrderOut)
def update_work_order_status(
    work_order_id: int,
    payload: WorkOrderStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work order not found.")

    if current_user.role == "TECHNICIAN":
        if wo.assigned_technician_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not assigned to this work order.")
        if payload.status == "CANCELLED":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Technicians cannot cancel work orders.")

    if payload.status == "COMPLETED":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Use POST /api/work-orders/{id}/complete with maintenance details to close a work order.",
        )

    allowed = ALLOWED_TRANSITIONS.get(wo.status, set())
    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Invalid work order transition from '{wo.status}' to '{payload.status}'.",
        )

    wo.status = payload.status
    db.commit()
    db.refresh(wo)
    ws_manager.broadcast_sync("work_order_updated", {"work_order_id": wo.id, "status": wo.status})
    return _serialize_work_order(wo)


@router.post("/api/work-orders/{work_order_id}/complete", response_model=WorkOrderOut)
def complete_work_order(
    work_order_id: int,
    payload: WorkOrderComplete,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Complete an in-progress or assigned work order and record permanent maintenance history."""
    wo = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
    if not wo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work order not found.")

    if current_user.role == "TECHNICIAN" and wo.assigned_technician_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not assigned to this work order.")

    if wo.status in ("COMPLETED", "CANCELLED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Work order is already in terminal status '{wo.status}'.",
        )
    if wo.status == "OPEN":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Work order must be assigned and started before completion.",
        )

    now = datetime.now(timezone.utc)
    wo.status = "COMPLETED"
    wo.completed_at = now

    technician_id = wo.assigned_technician_id or current_user.id
    history = MaintenanceHistory(
        asset_id=wo.asset_id,
        work_order_id=wo.id,
        technician_id=technician_id,
        problem_identified=payload.problem_identified.strip(),
        work_performed=payload.work_performed.strip(),
        parts_replaced=payload.parts_replaced.strip() if payload.parts_replaced else None,
        technician_notes=payload.technician_notes.strip() if payload.technician_notes else None,
        completion_status="COMPLETED",
        maintenance_date=now,
    )
    db.add(history)

    # Restore asset to ACTIVE if it was in MAINTENANCE
    if wo.asset and wo.asset.operational_status == "MAINTENANCE":
        wo.asset.operational_status = "ACTIVE"

    # Resolve linked alert if still open
    if wo.alert and wo.alert.status == "OPEN":
        wo.alert.status = "RESOLVED"
        wo.alert.resolved_at = now
        wo.alert.resolved_by_id = current_user.id

    db.commit()
    db.refresh(wo)
    ws_manager.broadcast_sync("work_order_updated", {"work_order_id": wo.id, "status": wo.status})
    return _serialize_work_order(wo)


@router.get("/api/maintenance-history", response_model=List[MaintenanceHistoryOut])
def list_maintenance_history(
    asset_id: Optional[int] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(MaintenanceHistory)
    if current_user.role == "TECHNICIAN":
        query = query.filter(MaintenanceHistory.technician_id == current_user.id)
    if asset_id:
        query = query.filter(MaintenanceHistory.asset_id == asset_id)

    records = query.order_by(MaintenanceHistory.maintenance_date.desc()).limit(limit).all()
    return [_serialize_history(r) for r in records]
