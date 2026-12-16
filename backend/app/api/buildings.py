"""Building management endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.security import get_current_user, require_roles
from app.database.session import get_db
from app.models.models import Building, User
from app.schemas.schemas import BuildingCreate, BuildingOut

router = APIRouter(prefix="/api/buildings", tags=["Buildings"])


@router.get("", response_model=List[BuildingOut])
def list_buildings(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Return all registered buildings."""
    return db.query(Building).order_by(Building.name.asc()).all()


@router.post("", response_model=BuildingOut, status_code=status.HTTP_201_CREATED)
def create_building(
    payload: BuildingCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN")),
):
    """Register a new building (Admin only)."""
    existing = db.query(Building).filter(Building.code == payload.code.strip().upper()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Building with code '{payload.code}' already exists.",
        )

    building = Building(
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        address=payload.address.strip(),
        city=payload.city.strip(),
        floors=payload.floors,
    )
    db.add(building)
    db.commit()
    db.refresh(building)
    return building
