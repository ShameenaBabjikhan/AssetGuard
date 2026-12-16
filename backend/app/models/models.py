"""Relational SQLAlchemy models for AssetGuard AI."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="TECHNICIAN")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    created_work_orders: Mapped[List["WorkOrder"]] = relationship(
        "WorkOrder", foreign_keys="WorkOrder.created_by_id", back_populates="created_by"
    )
    assigned_work_orders: Mapped[List["WorkOrder"]] = relationship(
        "WorkOrder", foreign_keys="WorkOrder.assigned_technician_id", back_populates="assigned_technician"
    )
    maintenance_records: Mapped[List["MaintenanceHistory"]] = relationship(
        "MaintenanceHistory", back_populates="technician"
    )

    __table_args__ = (
        CheckConstraint(
            "role IN ('ADMIN', 'MAINTENANCE_MANAGER', 'TECHNICIAN')",
            name="ck_users_role",
        ),
    )


class Building(Base):
    __tablename__ = "buildings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    code: Mapped[str] = mapped_column(String(40), nullable=False, unique=True, index=True)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    floors: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    assets: Mapped[List["Asset"]] = relationship("Asset", back_populates="building")


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    building_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("buildings.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    location: Mapped[str] = mapped_column(String(150), nullable=False)
    manufacturer: Mapped[str] = mapped_column(String(120), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    install_date: Mapped[date] = mapped_column(Date, nullable=False)
    operational_status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE")
    min_readings_for_ml: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    building: Mapped["Building"] = relationship("Building", back_populates="assets")
    sensor_configs: Mapped[List["AssetSensorConfig"]] = relationship(
        "AssetSensorConfig", back_populates="asset", cascade="all, delete-orphan"
    )
    readings: Mapped[List["SensorReading"]] = relationship(
        "SensorReading", back_populates="asset", cascade="all, delete-orphan"
    )
    predictions: Mapped[List["Prediction"]] = relationship(
        "Prediction", back_populates="asset", cascade="all, delete-orphan"
    )
    alerts: Mapped[List["Alert"]] = relationship(
        "Alert", back_populates="asset", cascade="all, delete-orphan"
    )
    work_orders: Mapped[List["WorkOrder"]] = relationship("WorkOrder", back_populates="asset")
    maintenance_history: Mapped[List["MaintenanceHistory"]] = relationship(
        "MaintenanceHistory", back_populates="asset"
    )

    __table_args__ = (
        CheckConstraint(
            "asset_type IN ('Chiller', 'Pump', 'Generator', 'AHU', 'Elevator')",
            name="ck_assets_type",
        ),
        CheckConstraint(
            "operational_status IN ('ACTIVE', 'MAINTENANCE', 'INACTIVE')",
            name="ck_assets_status",
        ),
    )


class AssetSensorConfig(Base):
    __tablename__ = "asset_sensor_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sensor_type: Mapped[str] = mapped_column(String(40), nullable=False)
    min_valid: Mapped[float] = mapped_column(Float, nullable=False)
    max_valid: Mapped[float] = mapped_column(Float, nullable=False)
    warning_threshold: Mapped[float] = mapped_column(Float, nullable=False)
    critical_threshold: Mapped[float] = mapped_column(Float, nullable=False)
    staleness_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    unit: Mapped[str] = mapped_column(String(24), nullable=False)

    asset: Mapped["Asset"] = relationship("Asset", back_populates="sensor_configs")

    __table_args__ = (UniqueConstraint("asset_id", "sensor_type", name="uq_asset_sensor_type"),)


class SensorReading(Base):
    __tablename__ = "sensor_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False
    )
    temperature: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    vibration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pressure: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    power: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    runtime_hours: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    is_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    validation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="VALID")
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    data_quality_flags: Mapped[List[str]] = mapped_column(JSONType, nullable=False, default=list)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="api")

    asset: Mapped["Asset"] = relationship("Asset", back_populates="readings")
    predictions: Mapped[List["Prediction"]] = relationship("Prediction", back_populates="reading")

    __table_args__ = (Index("ix_sensor_readings_asset_ts", "asset_id", "timestamp"),)


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reading_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("sensor_readings.id", ondelete="SET NULL"), nullable=True
    )
    failure_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    health_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    risk_category: Mapped[str] = mapped_column(String(32), nullable=False, default="INSUFFICIENT_DATA")
    rul_days: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rul_method: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    shap_explanation: Mapped[List[Dict[str, Any]]] = mapped_column(JSONType, nullable=False, default=list)
    recommendation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recommendation_source: Mapped[str] = mapped_column(String(32), nullable=False, default="fallback")
    model_version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0.0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    asset: Mapped["Asset"] = relationship("Asset", back_populates="predictions")
    reading: Mapped[Optional["SensorReading"]] = relationship("SensorReading", back_populates="predictions")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(160), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="OPEN")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    asset: Mapped["Asset"] = relationship("Asset", back_populates="alerts")
    work_orders: Mapped[List["WorkOrder"]] = relationship("WorkOrder", back_populates="alert")

    __table_args__ = (
        CheckConstraint("severity IN ('CRITICAL', 'WARNING', 'INFO')", name="ck_alerts_severity"),
        CheckConstraint("status IN ('OPEN', 'RESOLVED')", name="ck_alerts_status"),
        Index("ix_alerts_fingerprint_status", "fingerprint", "status"),
    )


class WorkOrder(Base):
    __tablename__ = "work_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    work_order_code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    asset_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    alert_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("alerts.id", ondelete="SET NULL"), nullable=True
    )
    created_by_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    assigned_technician_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(24), nullable=False, default="MEDIUM")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="OPEN", index=True)
    due_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    asset: Mapped["Asset"] = relationship("Asset", back_populates="work_orders")
    alert: Mapped[Optional["Alert"]] = relationship("Alert", back_populates="work_orders")
    created_by: Mapped["User"] = relationship(
        "User", foreign_keys=[created_by_id], back_populates="created_work_orders"
    )
    assigned_technician: Mapped[Optional["User"]] = relationship(
        "User", foreign_keys=[assigned_technician_id], back_populates="assigned_work_orders"
    )
    maintenance_record: Mapped[Optional["MaintenanceHistory"]] = relationship(
        "MaintenanceHistory", back_populates="work_order", uselist=False
    )

    __table_args__ = (
        CheckConstraint("priority IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')", name="ck_work_orders_priority"),
        CheckConstraint(
            "status IN ('OPEN', 'ASSIGNED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')",
            name="ck_work_orders_status",
        ),
    )


class MaintenanceHistory(Base):
    __tablename__ = "maintenance_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    asset_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("assets.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    work_order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("work_orders.id", ondelete="RESTRICT"), nullable=False, unique=True
    )
    technician_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    problem_identified: Mapped[str] = mapped_column(Text, nullable=False)
    work_performed: Mapped[str] = mapped_column(Text, nullable=False)
    parts_replaced: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    technician_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    completion_status: Mapped[str] = mapped_column(String(32), nullable=False, default="COMPLETED")
    maintenance_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    asset: Mapped["Asset"] = relationship("Asset", back_populates="maintenance_history")
    work_order: Mapped["WorkOrder"] = relationship("WorkOrder", back_populates="maintenance_record")
    technician: Mapped["User"] = relationship("User", back_populates="maintenance_records")


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    model_type: Mapped[str] = mapped_column(String(64), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    metrics: Mapped[Dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    positive_class_definition: Mapped[str] = mapped_column(Text, nullable=False)
    prediction_horizon: Mapped[str] = mapped_column(String(80), nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
