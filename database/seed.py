"""
Idempotent database seed script for AssetGuard AI.
Populates demo users (Admin, Maintenance Manager, Technicians), buildings,
multi-type physical assets, sensor threshold configurations, historical
readings processed through the real ingestion & ML pipeline, alerts, work orders,
and a completed maintenance history record.
"""

from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.auth.security import hash_password  # noqa: E402
from app.database.session import Base, SessionLocal, engine  # noqa: E402
from app.models.models import (  # noqa: E402
    Alert,
    Asset,
    AssetSensorConfig,
    Building,
    MaintenanceHistory,
    ModelVersion,
    User,
    WorkOrder,
)
from app.schemas.schemas import SensorReadingIngest  # noqa: E402
from app.services.ingestion_service import ingest_single_reading  # noqa: E402
from app.services.ml_service import get_predictor  # noqa: E402
from app.services.sensor_defaults import DEFAULT_SENSOR_CONFIGS  # noqa: E402


def seed_database() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # 1. Demo Users (passwords read from env with documented dev defaults)
        demo_users = [
            (
                "System Administrator",
                os.getenv("DEMO_ADMIN_EMAIL", "admin@assetguard.local"),
                os.getenv("DEMO_ADMIN_PASSWORD", "Admin@AssetGuard2026!"),
                "ADMIN",
            ),
            (
                "Elena Vance (Maintenance Manager)",
                os.getenv("DEMO_MANAGER_EMAIL", "manager@assetguard.local"),
                os.getenv("DEMO_MANAGER_PASSWORD", "Manager@AssetGuard2026!"),
                "MAINTENANCE_MANAGER",
            ),
            (
                "Marcus Rivera (Senior Technician)",
                os.getenv("DEMO_TECHNICIAN_EMAIL", "technician@assetguard.local"),
                os.getenv("DEMO_TECHNICIAN_PASSWORD", "Tech@AssetGuard2026!"),
                "TECHNICIAN",
            ),
            (
                "Priya Nair (HVAC Technician)",
                "tech2@assetguard.local",
                os.getenv("DEMO_TECHNICIAN_PASSWORD", "Tech@AssetGuard2026!"),
                "TECHNICIAN",
            ),
        ]

        user_map = {}
        for name, email, pwd, role in demo_users:
            user = db.query(User).filter(User.email == email).first()
            if not user:
                user = User(
                    name=name,
                    email=email,
                    password_hash=hash_password(pwd),
                    role=role,
                    is_active=True,
                )
                db.add(user)
                db.flush()
            user_map[email] = user

        # 2. Buildings
        buildings_data = [
            ("Apex Commercial Tower", "BLD-A", "100 Innovation Blvd", "Austin", 18),
            ("Northgate Logistics Hub", "BLD-B", "450 Industrial Pkwy", "Dallas", 4),
        ]
        building_map = {}
        for name, code, address, city, floors in buildings_data:
            bld = db.query(Building).filter(Building.code == code).first()
            if not bld:
                bld = Building(name=name, code=code, address=address, city=city, floors=floors)
                db.add(bld)
                db.flush()
            building_map[code] = bld

        # 3. Assets (covering all 5 categories + one brand-new asset with no history!)
        assets_data = [
            ("CH-001", "Main Centrifugal Chiller #1", "Chiller", "BLD-A", "Basement Plant Room", "Carrier", "19XR-200", "SN-CH-9001", date(2023, 5, 10)),
            ("CH-002", "Secondary Chiller #2", "Chiller", "BLD-A", "Basement Plant Room", "Trane", "CVHF-500", "SN-CH-9002", date(2024, 1, 18)),
            ("PUMP-001", "Chilled Water Primary Pump", "Pump", "BLD-A", "Mechanical Level B1", "Grundfos", "CR-95", "SN-PM-4401", date(2022, 11, 3)),
            ("GEN-001", "Emergency Diesel Generator", "Generator", "BLD-A", "East Utility Annex", "Caterpillar", "C15-500", "SN-GN-7701", date(2021, 8, 22)),
            ("AHU-001", "Roof Air Handling Unit North", "AHU", "BLD-B", "Roof Penthouse", "York", "YAA-120", "SN-AH-3301", date(2023, 9, 14)),
            ("ELV-001", "Tower Passenger Elevator #1", "Elevator", "BLD-A", "Core Shaft A", "Otis", "Gen2-Premier", "SN-EL-1101", date(2024, 3, 2)),
            ("PUMP-002", "Newly Commissioned Booster Pump", "Pump", "BLD-B", "Pump Bay 2", "Grundfos", "CR-64", "SN-PM-4499", date(2026, 12, 1)),
        ]

        asset_map = {}
        for code, name, atype, bcode, loc, mfg, model, sn, inst in assets_data:
            asset = db.query(Asset).filter(Asset.asset_code == code).first()
            if not asset:
                asset = Asset(
                    asset_code=code,
                    name=name,
                    asset_type=atype,
                    building_id=building_map[bcode].id,
                    location=loc,
                    manufacturer=mfg,
                    model=model,
                    serial_number=sn,
                    install_date=inst,
                    operational_status="ACTIVE",
                    min_readings_for_ml=3,
                )
                db.add(asset)
                db.flush()
                for cfg in DEFAULT_SENSOR_CONFIGS[atype]:
                    db.add(AssetSensorConfig(asset_id=asset.id, **cfg))
                db.flush()
            asset_map[code] = asset

        # Record active ML model metadata if available
        predictor = get_predictor()
        if predictor.is_loaded and not db.query(ModelVersion).filter(ModelVersion.version == "1.0.0").first():
            meta = predictor.metadata
            clf_meta = meta.get("classifier", {})
            db.add(
                ModelVersion(
                    version="1.0.0",
                    model_type="FailureClassifier + RULRegressor",
                    algorithm=clf_meta.get("selected_algorithm", "RandomForestClassifier"),
                    metrics=clf_meta.get("selected_metrics", {}),
                    positive_class_definition=meta.get("positive_class_definition", "7-day degradation failure risk"),
                    prediction_horizon=meta.get("prediction_horizon", "7 days"),
                    artifact_path="ml/models/failure_classifier.joblib",
                    is_active=True,
                )
            )
        db.commit()

        # 4. Seed realistic historical readings through the real ingestion pipeline
        now = datetime.now(timezone.utc)
        if db.query(Asset).first() and db.query(Alert).count() == 0:
            # CH-001: Degrading trajectory -> Watch -> Critical
            ch1 = asset_map["CH-001"]
            ch1_series = [
                (52.0, 1.8, 7.2, 18.2, 4100.0, 50),
                (58.0, 2.5, 7.6, 19.6, 4124.0, 40),
                (66.5, 3.8, 8.4, 22.8, 4148.0, 30),
                (75.5, 5.1, 9.2, 26.5, 4172.0, 20),
                (79.2, 5.9, 9.6, 28.4, 4196.0, 10),
            ]
            for temp, vib, pres, pwr, hrs, mins_ago in ch1_series:
                ingest_single_reading(
                    db,
                    SensorReadingIngest(
                        asset_id=ch1.id,
                        temperature=temp,
                        vibration=vib,
                        pressure=pres,
                        power=pwr,
                        runtime_hours=hrs,
                        timestamp=now - timedelta(minutes=mins_ago),
                        source="seed",
                    ),
                )

            # CH-002, PUMP-001, GEN-001, AHU-001, ELV-001 healthy/watch readings
            healthy_series = {
                "CH-002": [(47.5, 1.5, 7.0, 17.5, 1200.0), (48.2, 1.6, 7.1, 17.9, 1212.0), (48.0, 1.5, 7.1, 17.8, 1224.0)],
                "PUMP-001": [(43.0, 1.7, 6.1, 9.6, 2800.0), (44.5, 1.9, 6.2, 9.8, 2812.0), (45.2, 2.0, 6.2, 10.1, 2824.0)],
                "GEN-001": [(65.0, 2.1, None, 34.5, 900.0), (67.0, 2.3, None, 35.2, 912.0), (68.5, 2.5, None, 36.1, 924.0)],
                "AHU-001": [(32.5, 1.2, 2.3, 7.4, 3100.0), (33.0, 1.3, 2.4, 7.6, 3112.0), (33.4, 1.3, 2.4, 7.5, 3124.0)],
                "ELV-001": [(37.5, 1.4, 5.0, 13.8, 1800.0), (38.0, 1.4, 5.1, 14.0, 1812.0), (38.5, 1.5, 5.0, 14.1, 1824.0)],
            }
            for code, rows in healthy_series.items():
                asset_obj = asset_map[code]
                for idx, (temp, vib, pres, pwr, hrs) in enumerate(rows):
                    ingest_single_reading(
                        db,
                        SensorReadingIngest(
                            asset_id=asset_obj.id,
                            temperature=temp,
                            vibration=vib,
                            pressure=pres,
                            power=pwr,
                            runtime_hours=hrs,
                            timestamp=now - timedelta(minutes=35 - idx * 10),
                            source="seed",
                        ),
                    )
            # PUMP-002 intentionally has 0 readings -> shows INSUFFICIENT_DATA for new asset!

        # 5. Seed example Work Orders (one assigned/in-progress for CH-001, one completed history for PUMP-001)
        if db.query(WorkOrder).count() == 0:
            manager = user_map[os.getenv("DEMO_MANAGER_EMAIL", "manager@assetguard.local")]
            tech1 = user_map[os.getenv("DEMO_TECHNICIAN_EMAIL", "technician@assetguard.local")]
            ch1 = asset_map["CH-001"]
            pump1 = asset_map["PUMP-001"]
            ch1_alert = db.query(Alert).filter(Alert.asset_id == ch1.id, Alert.status == "OPEN").first()

            wo1 = WorkOrder(
                work_order_code="WO-0001",
                asset_id=ch1.id,
                alert_id=ch1_alert.id if ch1_alert else None,
                created_by_id=manager.id,
                assigned_technician_id=tech1.id,
                title="Inspect Chiller #1 bearings and motor alignment",
                description="Elevated vibration and rising temperature detected by ML model. Inspect compressor bearings and condenser water flow.",
                priority="CRITICAL",
                status="ASSIGNED",
                due_date=now + timedelta(days=1),
            )
            wo2 = WorkOrder(
                work_order_code="WO-0002",
                asset_id=pump1.id,
                alert_id=None,
                created_by_id=manager.id,
                assigned_technician_id=tech1.id,
                title="Quarterly mechanical seal & impeller inspection",
                description="Scheduled preventive inspection of chilled water primary pump.",
                priority="MEDIUM",
                status="COMPLETED",
                due_date=now - timedelta(days=5),
                completed_at=now - timedelta(days=4),
            )
            db.add_all([wo1, wo2])
            db.flush()

            db.add(
                MaintenanceHistory(
                    asset_id=pump1.id,
                    work_order_id=wo2.id,
                    technician_id=tech1.id,
                    problem_identified="Minor packing gland weep and dust buildup on motor cooling shroud.",
                    work_performed="Cleaned motor shroud, lubricated bearings, and verified shaft alignment within 0.03 mm tolerance.",
                    parts_replaced="SKF Bearing Grease Cartridge",
                    technician_notes="Pump operating smoothly at nominal pressure and temperature.",
                    completion_status="COMPLETED",
                    maintenance_date=now - timedelta(days=4),
                )
            )
            db.commit()

        print("Seed completed successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
