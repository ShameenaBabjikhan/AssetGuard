-- AssetGuard AI Relational Schema (PostgreSQL)
-- Matches SQLAlchemy models and Alembic initial migration.

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(32) NOT NULL CHECK (role IN ('ADMIN', 'MAINTENANCE_MANAGER', 'TECHNICIAN')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS buildings (
    id SERIAL PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    code VARCHAR(40) NOT NULL UNIQUE,
    address VARCHAR(255) NOT NULL,
    city VARCHAR(100) NOT NULL,
    floors INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS assets (
    id SERIAL PRIMARY KEY,
    asset_code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    asset_type VARCHAR(40) NOT NULL CHECK (asset_type IN ('Chiller', 'Pump', 'Generator', 'AHU', 'Elevator')),
    building_id INTEGER NOT NULL REFERENCES buildings(id) ON DELETE RESTRICT,
    location VARCHAR(150) NOT NULL,
    manufacturer VARCHAR(120) NOT NULL,
    model VARCHAR(120) NOT NULL,
    serial_number VARCHAR(120) NOT NULL UNIQUE,
    install_date DATE NOT NULL,
    operational_status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE' CHECK (operational_status IN ('ACTIVE', 'MAINTENANCE', 'INACTIVE')),
    min_readings_for_ml INTEGER NOT NULL DEFAULT 3,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS asset_sensor_configs (
    id SERIAL PRIMARY KEY,
    asset_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
    sensor_type VARCHAR(40) NOT NULL,
    min_valid DOUBLE PRECISION NOT NULL,
    max_valid DOUBLE PRECISION NOT NULL,
    warning_threshold DOUBLE PRECISION NOT NULL,
    critical_threshold DOUBLE PRECISION NOT NULL,
    staleness_minutes INTEGER NOT NULL DEFAULT 60,
    unit VARCHAR(24) NOT NULL,
    CONSTRAINT uq_asset_sensor_type UNIQUE (asset_id, sensor_type)
);

CREATE TABLE IF NOT EXISTS sensor_readings (
    id SERIAL PRIMARY KEY,
    asset_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
    temperature DOUBLE PRECISION,
    vibration DOUBLE PRECISION,
    pressure DOUBLE PRECISION,
    power DOUBLE PRECISION,
    runtime_hours DOUBLE PRECISION,
    timestamp TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_valid BOOLEAN NOT NULL DEFAULT TRUE,
    validation_status VARCHAR(32) NOT NULL DEFAULT 'VALID',
    rejection_reason TEXT,
    data_quality_flags JSONB NOT NULL DEFAULT '[]'::jsonb,
    source VARCHAR(32) NOT NULL DEFAULT 'api'
);

CREATE INDEX IF NOT EXISTS ix_sensor_readings_asset_ts ON sensor_readings (asset_id, timestamp DESC);

CREATE TABLE IF NOT EXISTS predictions (
    id SERIAL PRIMARY KEY,
    asset_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
    reading_id INTEGER REFERENCES sensor_readings(id) ON DELETE SET NULL,
    failure_probability DOUBLE PRECISION,
    health_score DOUBLE PRECISION,
    risk_category VARCHAR(32) NOT NULL DEFAULT 'INSUFFICIENT_DATA',
    rul_days DOUBLE PRECISION,
    rul_method VARCHAR(120),
    shap_explanation JSONB NOT NULL DEFAULT '[]'::jsonb,
    recommendation TEXT,
    recommendation_source VARCHAR(32) NOT NULL DEFAULT 'fallback',
    model_version VARCHAR(32) NOT NULL DEFAULT '1.0.0',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS alerts (
    id SERIAL PRIMARY KEY,
    asset_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
    alert_type VARCHAR(64) NOT NULL,
    severity VARCHAR(24) NOT NULL CHECK (severity IN ('CRITICAL', 'WARNING', 'INFO')),
    fingerprint VARCHAR(160) NOT NULL,
    title VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    occurrence_count INTEGER NOT NULL DEFAULT 1,
    status VARCHAR(24) NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'RESOLVED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ,
    resolved_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_alerts_fingerprint_status ON alerts (fingerprint, status);

CREATE TABLE IF NOT EXISTS work_orders (
    id SERIAL PRIMARY KEY,
    work_order_code VARCHAR(50) NOT NULL UNIQUE,
    asset_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE RESTRICT,
    alert_id INTEGER REFERENCES alerts(id) ON DELETE SET NULL,
    created_by_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    assigned_technician_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    title VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    priority VARCHAR(24) NOT NULL DEFAULT 'MEDIUM' CHECK (priority IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    status VARCHAR(24) NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'ASSIGNED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')),
    due_date TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS maintenance_history (
    id SERIAL PRIMARY KEY,
    asset_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE RESTRICT,
    work_order_id INTEGER NOT NULL UNIQUE REFERENCES work_orders(id) ON DELETE RESTRICT,
    technician_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    problem_identified TEXT NOT NULL,
    work_performed TEXT NOT NULL,
    parts_replaced TEXT,
    technician_notes TEXT,
    completion_status VARCHAR(32) NOT NULL DEFAULT 'COMPLETED',
    maintenance_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS model_versions (
    id SERIAL PRIMARY KEY,
    version VARCHAR(32) NOT NULL UNIQUE,
    model_type VARCHAR(64) NOT NULL,
    algorithm VARCHAR(80) NOT NULL,
    metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
    positive_class_definition TEXT NOT NULL,
    prediction_horizon VARCHAR(80) NOT NULL,
    artifact_path VARCHAR(255) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    trained_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
