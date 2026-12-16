"""AssetGuard AI FastAPI Entrypoint."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api import alerts, assets, auth, buildings, dashboard, predictions, readings, users, work_orders
from app.config import get_settings
from app.database.session import SessionLocal
from app.services.ml_service import get_predictor
from app.websocket.manager import ws_manager

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Intelligent Asset Health Monitoring and Predictive Maintenance System",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "http_error",
            "detail": exc.detail,
            "status_code": exc.status_code,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_error",
            "detail": exc.errors(),
            "status_code": 422,
        },
    )


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(_: Request, exc: SQLAlchemyError):
    return JSONResponse(
        status_code=503,
        content={
            "error": "database_error",
            "detail": "Database operation failed or connection unavailable.",
            "status_code": 503,
        },
    )


@app.get("/health", tags=["System"])
def health_check():
    """Verify API, database connectivity, and ML model status."""
    db_ok = False
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False

    predictor = get_predictor()
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "unavailable",
        "ml_model_loaded": predictor.is_loaded,
        "ml_model_version": predictor.model_version,
    }


@app.websocket("/ws/updates")
async def websocket_updates(websocket: WebSocket):
    """Real-time WebSocket stream for sensor ingestion, alerts, and work order events."""
    await ws_manager.connect(websocket)
    try:
        while True:
            # Keep connection alive; ignore client ping payloads safely
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


app.include_router(auth.router)
app.include_router(users.router)
app.include_router(buildings.router)
app.include_router(assets.router)
app.include_router(readings.router)
app.include_router(predictions.router)
app.include_router(alerts.router)
app.include_router(work_orders.router)
app.include_router(dashboard.router)
