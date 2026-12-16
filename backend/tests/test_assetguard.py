"""Comprehensive unit & API integration tests for AssetGuard AI."""

from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone

from app.auth.security import verify_password
from app.models.models import Alert, MaintenanceHistory, SensorReading
from tests.conftest import login_headers


def _create_sample_asset(client, admin_headers, building_id: int, code: str = "CH-TEST-1"):
    payload = {
        "asset_code": code,
        "name": "Test Centrifugal Chiller",
        "asset_type": "Chiller",
        "building_id": building_id,
        "location": "Basement Plant",
        "manufacturer": "Carrier",
        "model": "19XR",
        "serial_number": f"SN-{code}",
        "install_date": "2024-05-10",
        "min_readings_for_ml": 3,
    }
    resp = client.post("/api/assets", json=payload, headers=admin_headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


# ---------- 1. Authentication & Security ----------
def test_authentication_and_password_hashing(client, seeded_users_and_building):
    admin = seeded_users_and_building["admin"]
    assert admin.password_hash != "AdminPass123!"
    assert verify_password("AdminPass123!", admin.password_hash)

    # Unauthenticated blocked
    assert client.get("/api/assets").status_code == 401

    # Invalid login rejected
    bad = client.post(
        "/api/auth/login",
        json={"email": "admin@test.local", "password": "wrong-password"},
    )
    assert bad.status_code == 401

    # Valid login & /me
    headers = login_headers(client, "admin@test.local", "AdminPass123!")
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["role"] == "ADMIN"


def test_role_based_access_control(client, seeded_users_and_building):
    bld_id = seeded_users_and_building["building"].id
    admin_hdr = login_headers(client, "admin@test.local", "AdminPass123!")
    mgr_hdr = login_headers(client, "manager@test.local", "ManagerPass123!")
    tech_hdr = login_headers(client, "tech1@test.local", "TechPass123!")

    # Technician cannot register building or asset or list users
    assert (
        client.post(
            "/api/buildings",
            json={"name": "X", "code": "X1", "address": "1 Main St", "city": "NYC", "floors": 2},
            headers=tech_hdr,
        ).status_code
        == 403
    )
    assert client.get("/api/users", headers=tech_hdr).status_code == 403

    # Manager cannot create asset, but can view assets & list technicians
    assert (
        client.post(
            "/api/assets",
            json={
                "asset_code": "P-MGR",
                "name": "Pump",
                "asset_type": "Pump",
                "building_id": bld_id,
                "location": "L1",
                "manufacturer": "Grundfos",
                "model": "CR-95",
                "serial_number": "SN-MGR",
                "install_date": "2024-01-01",
            },
            headers=mgr_hdr,
        ).status_code
        == 403
    )
    assert client.get("/api/users/technicians", headers=mgr_hdr).status_code == 200

    # Admin can create asset and update it
    asset = _create_sample_asset(client, admin_hdr, bld_id, code="CH-RBAC")
    upd = client.put(
        f"/api/assets/{asset['id']}",
        json={"location": "Basement Level B2"},
        headers=admin_hdr,
    )
    assert upd.status_code == 200
    assert upd.json()["location"] == "Basement Level B2"

    # Duplicate asset code rejected
    dup = client.post(
        "/api/assets",
        json={
            "asset_code": "CH-RBAC",
            "name": "Dup",
            "asset_type": "Chiller",
            "building_id": bld_id,
            "location": "B1",
            "manufacturer": "Carrier",
            "model": "19XR",
            "serial_number": "SN-DUP",
            "install_date": "2024-01-01",
        },
        headers=admin_hdr,
    )
    assert dup.status_code == 409


# ---------- 2. Sensor Edge Cases & ML Pipeline ----------
def test_new_asset_insufficient_data_then_ml_prediction(client, seeded_users_and_building):
    bld_id = seeded_users_and_building["building"].id
    admin_hdr = login_headers(client, "admin@test.local", "AdminPass123!")
    asset = _create_sample_asset(client, admin_hdr, bld_id, code="CH-ML-01")
    asset_id = asset["id"]

    # Initially INSUFFICIENT_DATA
    assert asset["latest_risk_category"] == "INSUFFICIENT_DATA"
    assert asset["latest_health_score"] is None

    now = datetime.now(timezone.utc)
    # First 2 readings -> still INSUFFICIENT_DATA (min_readings_for_ml = 3)
    for i in range(2):
        res = client.post(
            "/api/readings/ingest",
            json={
                "asset_id": asset_id,
                "temperature": 49.0 + i,
                "vibration": 1.6,
                "pressure": 7.2,
                "power": 18.0,
                "runtime_hours": 1000.0 + i * 10,
                "timestamp": (now - timedelta(minutes=20 - i * 5)).isoformat(),
            },
            headers=admin_hdr,
        )
        assert res.status_code == 201, res.text
        assert res.json()["prediction"]["risk_category"] == "INSUFFICIENT_DATA"
        assert res.json()["prediction"]["health_score"] is None

    # 3rd reading -> triggers real ML classifier, SHAP, RUL, and recommendation
    res3 = client.post(
        "/api/readings/ingest",
        json={
            "asset_id": asset_id,
            "temperature": 50.0,
            "vibration": 1.7,
            "pressure": 7.3,
            "power": 18.2,
            "runtime_hours": 1020.0,
            "timestamp": (now - timedelta(minutes=5)).isoformat(),
        },
        headers=admin_hdr,
    )
    assert res3.status_code == 201, res3.text
    pred = res3.json()["prediction"]
    assert 0.0 <= pred["failure_probability"] <= 1.0
    assert 0.0 <= pred["health_score"] <= 100.0
    assert pred["risk_category"] in {"GOOD", "WATCH", "CRITICAL"}
    assert pred["rul_days"] is not None
    assert len(pred["shap_explanation"]) > 0
    assert len(pred["recommendation"]) > 20


def test_edge_cases_invalid_missing_stale_duplicate_unknown(client, db_session, seeded_users_and_building):
    bld_id = seeded_users_and_building["building"].id
    admin_hdr = login_headers(client, "admin@test.local", "AdminPass123!")
    asset = _create_sample_asset(client, admin_hdr, bld_id, code="CH-EDGE-1")
    asset_id = asset["id"]
    now = datetime.now(timezone.utc)

    # Unknown asset ID -> 404
    assert (
        client.post(
            "/api/readings/ingest",
            json={
                "asset_id": 99999,
                "temperature": 50.0,
                "vibration": 1.5,
                "pressure": 7.0,
                "power": 18.0,
                "runtime_hours": 100.0,
                "timestamp": now.isoformat(),
            },
            headers=admin_hdr,
        ).status_code
        == 404
    )

    # Obviously invalid physical value (-20C on Chiller) -> quarantined 422
    bad_temp = client.post(
        "/api/readings/ingest",
        json={
            "asset_id": asset_id,
            "temperature": -20.0,
            "vibration": 1.5,
            "pressure": 7.0,
            "power": 18.0,
            "runtime_hours": 100.0,
            "timestamp": (now - timedelta(minutes=15)).isoformat(),
        },
        headers=admin_hdr,
    )
    assert bad_temp.status_code == 422
    quarantined = db_session.query(SensorReading).filter(SensorReading.asset_id == asset_id).first()
    assert quarantined is not None
    assert quarantined.validation_status == "QUARANTINED"
    assert quarantined.is_valid is False
    assert "temperature" in quarantined.rejection_reason.lower()

    # Missing required reading (vibration=None) -> PARTIAL, no misleading ML score
    partial = client.post(
        "/api/readings/ingest",
        json={
            "asset_id": asset_id,
            "temperature": 55.0,
            "vibration": None,
            "pressure": 7.4,
            "power": 18.5,
            "runtime_hours": 110.0,
            "timestamp": (now - timedelta(minutes=10)).isoformat(),
        },
        headers=admin_hdr,
    )
    assert partial.status_code == 201
    assert partial.json()["reading"]["validation_status"] == "PARTIAL"
    assert "MISSING_VIBRATION" in partial.json()["reading"]["data_quality_flags"]
    assert partial.json()["prediction"]["risk_category"] == "INSUFFICIENT_DATA"

    # Delayed / stale reading (3 hours old) -> STALE_TIMESTAMP + STALE_DATA alert
    stale_ts = (now - timedelta(hours=3)).isoformat()
    stale = client.post(
        "/api/readings/ingest",
        json={
            "asset_id": asset_id,
            "temperature": 52.0,
            "vibration": 1.8,
            "pressure": 7.2,
            "power": 18.1,
            "runtime_hours": 112.0,
            "timestamp": stale_ts,
        },
        headers=admin_hdr,
    )
    assert stale.status_code == 201
    assert "STALE_TIMESTAMP" in stale.json()["reading"]["data_quality_flags"]
    assert any(a["alert_type"] == "STALE_DATA" for a in stale.json()["alerts_triggered"])

    # Duplicate reading for same timestamp -> 409
    dup = client.post(
        "/api/readings/ingest",
        json={
            "asset_id": asset_id,
            "temperature": 52.0,
            "vibration": 1.8,
            "pressure": 7.2,
            "power": 18.1,
            "runtime_hours": 112.0,
            "timestamp": stale_ts,
        },
        headers=admin_hdr,
    )
    assert dup.status_code == 409

    # Inactive asset rejects ingestion -> 422
    client.patch(
        f"/api/assets/{asset_id}/status",
        json={"operational_status": "INACTIVE"},
        headers=admin_hdr,
    )
    inactive_resp = client.post(
        "/api/readings/ingest",
        json={
            "asset_id": asset_id,
            "temperature": 52.0,
            "vibration": 1.8,
            "pressure": 7.2,
            "power": 18.1,
            "runtime_hours": 115.0,
            "timestamp": (now - timedelta(minutes=2)).isoformat(),
        },
        headers=admin_hdr,
    )
    assert inactive_resp.status_code == 422


def test_csv_upload_report(client, seeded_users_and_building):
    bld_id = seeded_users_and_building["building"].id
    admin_hdr = login_headers(client, "admin@test.local", "AdminPass123!")
    asset = _create_sample_asset(client, admin_hdr, bld_id, code="CH-CSV-1")
    now = datetime.now(timezone.utc)

    csv_content = (
        "asset_id,temperature,vibration,pressure,power,runtime_hours,timestamp\n"
        f"{asset['id']},50.2,1.7,7.2,18.4,100.0,{(now - timedelta(minutes=15)).isoformat()}\n"
        f"{asset['id']},-25.0,1.7,7.2,18.4,101.0,{(now - timedelta(minutes=10)).isoformat()}\n"
        f"99999,50.2,1.7,7.2,18.4,102.0,{(now - timedelta(minutes=5)).isoformat()}\n"
    )
    resp = client.post(
        "/api/readings/upload",
        files={"file": ("telemetry.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
        headers=admin_hdr,
    )
    assert resp.status_code == 200, resp.text
    report = resp.json()
    assert report["total_records"] == 3
    assert report["imported_records"] == 1
    assert report["rejected_records"] == 2
    assert len(report["rejection_reasons"]) == 2


# ---------- 3. Alert Grouping, Resolution & Work Order Lifecycle ----------
def test_alert_grouping_and_work_order_lifecycle(client, db_session, seeded_users_and_building):
    bld_id = seeded_users_and_building["building"].id
    tech1_id = seeded_users_and_building["tech1"].id
    admin_hdr = login_headers(client, "admin@test.local", "AdminPass123!")
    mgr_hdr = login_headers(client, "manager@test.local", "ManagerPass123!")
    tech1_hdr = login_headers(client, "tech1@test.local", "TechPass123!")
    tech2_hdr = login_headers(client, "tech2@test.local", "TechPass123!")

    asset = _create_sample_asset(client, admin_hdr, bld_id, code="CH-WO-1")
    now = datetime.now(timezone.utc)

    # Ingest 4 readings ending in critical high temperature & high vibration twice
    readings = [
        (52.0, 1.8, 7.2, 18.0, 100.0, 25),
        (60.0, 2.5, 7.6, 20.0, 110.0, 20),
        (78.0, 5.8, 9.5, 28.0, 120.0, 10),
        (81.0, 6.2, 9.8, 29.5, 130.0, 5),
    ]
    for temp, vib, pres, pwr, hrs, mins_ago in readings:
        resp = client.post(
            "/api/readings/ingest",
            json={
                "asset_id": asset["id"],
                "temperature": temp,
                "vibration": vib,
                "pressure": pres,
                "power": pwr,
                "runtime_hours": hrs,
                "timestamp": (now - timedelta(minutes=mins_ago)).isoformat(),
            },
            headers=admin_hdr,
        )
        assert resp.status_code == 201, resp.text

    # Repeated HIGH_TEMPERATURE alerts must be grouped into a single OPEN alert with occurrence_count >= 2
    temp_alerts = (
        db_session.query(Alert)
        .filter(Alert.asset_id == asset["id"], Alert.alert_type == "HIGH_TEMPERATURE", Alert.status == "OPEN")
        .all()
    )
    assert len(temp_alerts) == 1
    assert temp_alerts[0].occurrence_count >= 2

    alert_id = temp_alerts[0].id

    # Manager creates a work order linked to alert_id
    wo_resp = client.post(
        "/api/work-orders",
        json={
            "asset_id": asset["id"],
            "alert_id": alert_id,
            "title": "Inspect chiller compressor & bearings",
            "description": "High temperature and vibration alert triggered.",
            "priority": "CRITICAL",
        },
        headers=mgr_hdr,
    )
    assert wo_resp.status_code == 201, wo_resp.text
    wo_id = wo_resp.json()["id"]

    # Duplicate active work order for same unresolved alert prevented -> 409
    dup_wo = client.post(
        "/api/work-orders",
        json={
            "asset_id": asset["id"],
            "alert_id": alert_id,
            "title": "Duplicate WO",
            "description": "Should fail",
            "priority": "HIGH",
        },
        headers=mgr_hdr,
    )
    assert dup_wo.status_code == 409

    # Assign to tech1
    assign = client.patch(
        f"/api/work-orders/{wo_id}/assign",
        json={"technician_id": tech1_id},
        headers=mgr_hdr,
    )
    assert assign.status_code == 200
    assert assign.json()["status"] == "ASSIGNED"

    # Another technician (tech2) cannot view or update tech1's work order
    assert (
        client.patch(
            f"/api/work-orders/{wo_id}/status",
            json={"status": "IN_PROGRESS"},
            headers=tech2_hdr,
        ).status_code
        == 403
    )

    # Invalid direct status transition to COMPLETED via PATCH /status rejected
    assert (
        client.patch(
            f"/api/work-orders/{wo_id}/status",
            json={"status": "COMPLETED"},
            headers=tech1_hdr,
        ).status_code
        == 422
    )

    # Tech1 starts work -> IN_PROGRESS
    start = client.patch(
        f"/api/work-orders/{wo_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=tech1_hdr,
    )
    assert start.status_code == 200
    assert start.json()["status"] == "IN_PROGRESS"

    # Tech1 completes work order -> creates MaintenanceHistory & resolves linked alert
    comp = client.post(
        f"/api/work-orders/{wo_id}/complete",
        json={
            "problem_identified": "Worn drive-end bearing and condenser fouling.",
            "work_performed": "Replaced bearing, cleaned condenser tubes, realigned shaft.",
            "parts_replaced": "SKF 6312 Bearing",
            "technician_notes": "Tested under full load for 30 min.",
        },
        headers=tech1_hdr,
    )
    assert comp.status_code == 200, comp.text
    assert comp.json()["status"] == "COMPLETED"
    assert comp.json()["maintenance_record"]["parts_replaced"] == "SKF 6312 Bearing"

    # Verify MaintenanceHistory persisted and linked alert resolved
    hist_count = db_session.query(MaintenanceHistory).filter(MaintenanceHistory.work_order_id == wo_id).count()
    assert hist_count == 1
    db_session.refresh(temp_alerts[0])
    assert temp_alerts[0].status == "RESOLVED"

    # Dashboards return live DB data
    assert client.get("/api/dashboard/admin", headers=admin_hdr).status_code == 200
    assert client.get("/api/dashboard/manager", headers=mgr_hdr).status_code == 200
    assert client.get("/api/dashboard/technician", headers=tech1_hdr).status_code == 200
