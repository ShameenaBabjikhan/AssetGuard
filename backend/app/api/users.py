"""User management routes (Admin & Manager technician lookup)."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.security import hash_password, require_roles
from app.database.session import get_db
from app.models.models import User
from app.schemas.schemas import AdminCreateUserRequest, UserOut, UserRoleUpdateRequest

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get("", response_model=List[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN")),
):
    """List all user accounts (Admin only)."""
    return db.query(User).order_by(User.id.asc()).all()


@router.get("/technicians", response_model=List[UserOut])
def list_technicians(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "MAINTENANCE_MANAGER")),
):
    """List active technicians for work order assignment."""
    return (
        db.query(User)
        .filter(User.role == "TECHNICIAN", User.is_active.is_(True))
        .order_by(User.name.asc())
        .all()
    )


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminCreateUserRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN")),
):
    """Create a user with an explicit role (Admin only)."""
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.patch("/{user_id}/role", response_model=UserOut)
def update_user_role(
    user_id: int,
    payload: UserRoleUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN")),
):
    """Assign or update a user's role (Admin only)."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    user.role = payload.role
    db.commit()
    db.refresh(user)
    return user
