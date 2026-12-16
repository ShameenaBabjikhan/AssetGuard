"""Pydantic v2 request and response schemas for AssetGuard AI."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

ValidEmail = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        min_length=5,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]

RoleType = Literal["ADMIN", "MAINTENANCE_MANAGER", "TECHNICIAN"]
AssetCategoryType = Literal["Chiller", "Pump", "Generator", "AHU", "Elevator"]
AssetStatusType = Literal["ACTIVE", "MAINTENANCE", "INACTIVE"]
PriorityType = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
WorkOrderStatusType = Literal["OPEN", "ASSIGNED", "IN_PROGRESS", "COMPLETED", "CANCELLED"]


class ErrorResponse(BaseModel):
    error: str
    detail: Any
    status_code: int


# ---------- Auth & Users ----------
class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: ValidEmail
    password: str = Field(..., min_length=8, max_length=128)
    # Self-registration defaults to TECHNICIAN unless Admin creates privileged roles via /api/users
    role: RoleType = "TECHNICIAN"


class AdminCreateUserRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: ValidEmail
    password: str = Field(..., min_length=8, max_length=128)
    role: RoleType


class UserRoleUpdateRequest(BaseModel):
    role: RoleType


class LoginRequest(BaseModel):
    email: ValidEmail
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: ValidEmail
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserOut


# ---------- Buildings ----------
class BuildingCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    code: str = Field(..., min_length=2, max_length=40)
    address: str = Field(..., min_length=4, max_length=255)
    city: str = Field(..., min_length=2, max_length=100)
    floors: int = Field(default=1, ge=1, le=200)


class BuildingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    address: str
    city: str
    floors: int
    created_at: datetime


# ---------- Sensor Configs & Assets ----------
class SensorConfigIn(BaseModel):
    sensor_type: Literal["temperature", "vibration", "pressure", "power", "runtime_hours"]
    min_valid: float
    max_valid: float
    warning_threshold: float
    critical_threshold: float
    staleness_minutes: int = Field(default=60, ge=5, le=10080)
    unit: str = Field(..., min_length=1, max_length=24)


class SensorConfigOut(SensorConfigIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    asset_id: int


class AssetCreate(BaseModel):
    asset_code: str = Field(..., min_length=2, max_length=50)
    name: str = Field(..., min_length=2, max_length=150)
    asset_type: AssetCategoryType
    building_id: int
    location: str = Field(..., min_length=2, max_length=150)
    manufacturer: str = Field(..., min_length=2, max_length=120)
    model: str = Field(..., min_length=1, max_length=120)
    serial_number: str = Field(..., min_length=2, max_length=120)
    install_date: date
    operational_status: AssetStatusType = "ACTIVE"
    min_readings_for_ml: int = Field(default=3, ge=1, le=50)
    sensor_configs: Optional[List[SensorConfigIn]] = None


class AssetUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    asset_type: Optional[AssetCategoryType] = None
    building_id: Optional[int] = None
    location: Optional[str] = Field(default=None, min_length=2, max_length=150)
    manufacturer: Optional[str] = Field(default=None, min_length=2, max_length=120)
    model: Optional[str] = Field(default=None, min_length=1, max_length=120)
    install_date: Optional[date] = None
    min_readings_for_ml: Optional[int] = Field(default=None, ge=1, le=50)


class AssetStatusUpdate(BaseModel):
    operational_status: AssetStatusType


class PredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_id: int
    reading_id: Optional[int]
    failure_probability: Optional[float]
    health_score: Optional[float]
    risk_category: str
    rul_days: Optional[float]
    rul_method: Optional[str]
    shap_explanation: List[Dict[str, Any]]
    recommendation: Optional[str]
    recommendation_source: str
    model_version: str
    created_at: datetime


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_code: str
    name: str
    asset_type: str
    building_id: int
    building_name: Optional[str] = None
    location: str
    manufacturer: str
    model: str
    serial_number: str
    install_date: date
    operational_status: str
    min_readings_for_ml: int
    created_at: datetime
    updated_at: datetime
    latest_health_score: Optional[float] = None
    latest_failure_probability: Optional[float] = None
    latest_risk_category: str = "INSUFFICIENT_DATA"
    latest_rul_days: Optional[float] = None
    last_reading_at: Optional[datetime] = None
    is_data_stale: bool = False
    valid_readings_count: int = 0


# ---------- Sensor Readings ----------
class SensorReadingIngest(BaseModel):
    asset_id: int
    temperature: Optional[float] = None
    vibration: Optional[float] = None
    pressure: Optional[float] = None
    power: Optional[float] = None
    runtime_hours: Optional[float] = None
    timestamp: datetime
    source: str = Field(default="api", max_length=32)


class SensorReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_id: int
    temperature: Optional[float]
    vibration: Optional[float]
    pressure: Optional[float]
    power: Optional[float]
    runtime_hours: Optional[float]
    timestamp: datetime
    received_at: datetime
    is_valid: bool
    validation_status: str
    rejection_reason: Optional[str]
    data_quality_flags: List[str]
    source: str


class IngestResponse(BaseModel):
    reading: SensorReadingOut
    prediction: Optional[PredictionOut] = None
    alerts_triggered: List[Dict[str, Any]] = []
    data_quality_notes: List[str] = []


class CSVUploadReport(BaseModel):
    total_records: int
    imported_records: int
    rejected_records: int
    rejection_reasons: List[Dict[str, Any]]


# ---------- Alerts ----------
class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_id: int
    asset_code: Optional[str] = None
    asset_name: Optional[str] = None
    alert_type: str
    severity: str
    fingerprint: str
    title: str
    description: str
    occurrence_count: int
    status: str
    created_at: datetime
    last_detected_at: datetime
    resolved_at: Optional[datetime]
    resolved_by_id: Optional[int]


# ---------- Work Orders & Maintenance History ----------
class WorkOrderCreate(BaseModel):
    asset_id: int
    alert_id: Optional[int] = None
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=5, max_length=2000)
    priority: PriorityType = "MEDIUM"
    assigned_technician_id: Optional[int] = None
    due_date: Optional[datetime] = None


class WorkOrderAssign(BaseModel):
    technician_id: int


class WorkOrderStatusUpdate(BaseModel):
    status: WorkOrderStatusType


class WorkOrderComplete(BaseModel):
    problem_identified: str = Field(..., min_length=3, max_length=2000)
    work_performed: str = Field(..., min_length=3, max_length=2000)
    parts_replaced: Optional[str] = Field(default=None, max_length=1000)
    technician_notes: Optional[str] = Field(default=None, max_length=2000)


class MaintenanceHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_id: int
    asset_code: Optional[str] = None
    asset_name: Optional[str] = None
    work_order_id: int
    work_order_code: Optional[str] = None
    technician_id: int
    technician_name: Optional[str] = None
    problem_identified: str
    work_performed: str
    parts_replaced: Optional[str]
    technician_notes: Optional[str]
    completion_status: str
    maintenance_date: datetime


class WorkOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    work_order_code: str
    asset_id: int
    asset_code: Optional[str] = None
    asset_name: Optional[str] = None
    alert_id: Optional[int]
    created_by_id: int
    assigned_technician_id: Optional[int]
    assigned_technician_name: Optional[str] = None
    title: str
    description: str
    priority: str
    status: str
    due_date: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime]
    maintenance_record: Optional[MaintenanceHistoryOut] = None
