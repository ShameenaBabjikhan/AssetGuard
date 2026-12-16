# AssetGuard AI — Intelligent Asset Health Monitoring & Predictive Maintenance

AssetGuard AI is a full-stack predictive maintenance platform for commercial buildings and industrial facilities. It monitors physical equipment (`Chiller`, `Pump`, `Generator`, `AHU`, `Elevator`), validates incoming sensor telemetry against asset-specific engineering limits, predicts 7-day failure risk using a trained Scikit-learn ensemble model, explains predictions with SHAP, estimates Remaining Useful Life (RUL) via a separate prognostics regression model, generates plain-language maintenance advisories via local Ollama (with deterministic rule-based fallback), groups repeated alerts, and orchestrates end-to-end maintenance work orders with permanent history tracking.

---

## Live Deployment

- **Frontend (Vercel):** https://asset-guard-zeta.vercel.app
- **Backend API & Swagger Docs (Render):** https://assetguard-backend-hjde.onrender.com/docs
- **Backend Health Check:** https://assetguard-backend-hjde.onrender.com/health

*(Note: The Render free-tier backend spins down after 15 minutes of inactivity and may take ~40–50 seconds to respond on the first request.)*

---

## Architecture & Tech Stack

- **Frontend (`frontend/`)**: Next.js 14 (App Router), JavaScript, Tailwind CSS, Recharts, Lucide React, WebSockets.
- **Backend (`backend/`)**: Python 3.12+, FastAPI, SQLAlchemy 2, Alembic migrations, Pydantic v2, PyJWT + bcrypt RBAC, WebSockets.
- **Database (`database/`)**: PostgreSQL 16 (relational schema with 10 tables, foreign keys, indexes, check constraints, and idempotent seed script).
- **Machine Learning (`ml/`)**: Scikit-learn (`LogisticRegression`, `RandomForestClassifier`, `GradientBoostingClassifier`), `GradientBoostingRegressor` / `RandomForestRegressor` for RUL, `shap` (`TreeExplainer`), `joblib` artifacts, and Jupyter exploration notebook (`ml/notebooks/exploration_and_modeling.ipynb`).
- **Local LLM**: Ollama integration (`OLLAMA_BASE_URL`) with automatic deterministic engineering fallback so no paid API keys are ever required.
- **Sensor Simulator (`simulator/`)**: `generate_sensor_data.py` streaming realistic healthy & degrading telemetry to `POST /api/readings/ingest`.

---

## Project Folder Structure

```text
AssetGuard-AI/
├── frontend/
│   ├── app/
│   │   ├── login/
│   │   ├── dashboard/
│   │   ├── assets/ ([id] detail page)
│   │   ├── sensors/
│   │   ├── predictions/
│   │   ├── alerts/
│   │   ├── work-orders/
│   │   └── users/
│   ├── components/
│   ├── hooks/
│   ├── services/
│   └── Dockerfile
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── auth/
│   │   ├── database/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── websocket/
│   │   └── main.py
│   ├── migrations/
│   ├── tests/
│   ├── alembic.ini
│   ├── requirements.txt
│   └── Dockerfile
├── ml/
│   ├── datasets/
│   ├── models/
│   ├── notebooks/
│   ├── preprocessing.py
│   ├── train.py
│   ├── evaluate.py
│   ├── predict.py
│   └── rul_model.py
├── simulator/
│   ├── generate_sensor_data.py
│   └── sample_readings.csv
├── database/
│   ├── schema.sql
│   └── seed.py
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Quick Start (Docker Compose — Under 15 Minutes)

### Prerequisites
- Docker & Docker Compose
- (Optional) Local [Ollama](https://ollama.com/) if you want live LLM-phrased advisories (`ollama pull llama3.2`). Without Ollama, the deterministic fallback engine runs automatically.

### 1. Configure Environment Variables
```bash
cp .env.example .env
```

### 2. Start All Services (PostgreSQL, FastAPI Backend, Next.js Frontend)
```bash
docker compose up --build
```
The backend container automatically:
1. Waits for PostgreSQL to pass its health check.
2. Runs `alembic upgrade head` to initialize the schema.
3. Executes `database/seed.py` to create demo users, buildings, 7 sample assets (including a brand-new asset `PUMP-002` with no readings and a degrading chiller `CH-001`), sample alerts, work orders, and maintenance history.
4. Starts Uvicorn on `http://localhost:8000` (API docs: `http://localhost:8000/docs`).

The frontend starts on `http://localhost:3000`.

---

## Demo Credentials (Seeded)

| Role | Email | Password |
| :--- | :--- | :--- |
| **Admin** | `admin@assetguard.local` | `Admin@AssetGuard2026!` |
| **Maintenance Manager** | `manager@assetguard.local` | `Manager@AssetGuard2026!` |
| **Technician** | `technician@assetguard.local` | `Tech@AssetGuard2026!` |

*(Enter credentials manually on `/login`, or register a new account by selecting a role on the **Register** tab.)*

---

## Local Development Setup (Without Docker)

### Backend & ML
```bash
cd AssetGuard-AI
python -m venv backend/.venv
# Windows: backend\.venv\Scripts\activate
# Linux/macOS: source backend/.venv/bin/activate
pip install -r backend/requirements.txt

# Train ML classifier & RUL models
cd ml && python train.py && cd ..

# Run Alembic migrations & seed (requires PostgreSQL running per DATABASE_URL)
cd backend
alembic upgrade head
python ../database/seed.py
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

---

## Running the Sensor Simulator

Once the backend is running (`http://localhost:8000`), launch the simulator to stream live readings and watch an asset (`CH-001`) degrade in real time:

```bash
python simulator/generate_sensor_data.py --num-assets 5 --readings 15 --interval 2 --degrade --degrade-asset CH-001
```

Options:
- `--asset-code CH-001`: Target a specific asset.
- `--speed 2.0`: Speed up simulation interval.
- `--degrade`: Enable progressive degradation across simulated assets.

---

## Running Tests (One Command)

Tests use an isolated temporary SQLite database per test case with FastAPI `TestClient`, covering authentication, RBAC permissions, asset CRUD, all required sensor edge cases (`-20°C` quarantine, missing values, delayed/stale telemetry, duplicates, new assets with insufficient history, CSV upload), alert grouping/resolution, and the complete work-order-to-maintenance-history lifecycle.

```bash
cd backend && pytest -v
```

---

## ML Methodology, Scope & Limitations

- **Failure Classifier**: Compares `LogisticRegression`, `RandomForestClassifier`, and `GradientBoostingClassifier` using `GroupShuffleSplit` grouped by `asset_key` so readings from the same physical machine never leak between train and test splits.
- **Positive Class Definition**: `1` indicates the asset exhibits a degradation trajectory within a **7-day prediction horizon** (`14-day` simulated lifecycle window).
- **Public Dataset Note**: `ml/train.py` includes an optional benchmark routine for UCI AI4I 2020 (`ml/datasets/ai4i2020.csv`). Because AI4I 2020 models industrial milling machines (torque, tool wear, RPM) and lacks building HVAC vibration/pressure telemetry, it is kept strictly as a public benchmark rather than deployed directly onto building chillers or elevators.
- **RUL Model**: Uses a separate regression model (`GradientBoostingRegressor` / `RandomForestRegressor`) trained on degradation trajectories (`rul_days` capped at 180 days) rather than deriving RUL directly from classification probabilities.
- **Explainability**: Per-prediction feature attributions are computed with `shap.TreeExplainer` from the actual saved classifier artifact.

---

## Troubleshooting

- **Port already in use (`5432`, `8000`, `3000`)**: Stop conflicting local Postgres/Node/Python services or adjust port mappings in `docker-compose.yml`.
- **Ollama not installed**: No action needed — `recommendation_service.py` detects unreachable Ollama within 300ms and returns structured, asset-specific engineering fallback recommendations with LOTO safety notices.
- **Rebuilding ML artifacts**: Run `python ml/train.py` to regenerate `ml/models/failure_classifier.joblib`, `ml/models/rul_regressor.joblib`, and `ml/models/model_metadata.json`.
