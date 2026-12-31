import logging
import asyncio

from backend.core.error_logging import log_unexpected_error
from backend.core.error_handling import add_error_handling

import uvicorn
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI

from backend.api.v1 import results_api
from backend.api.v1 import access_codes_api
from backend.api.v1 import auth_api
from backend.api.v1 import stakeholder_api
from backend.api.v1 import run_history_api
from backend.core.config import settings
from backend.api.v1 import digital_twin
from backend.api.v1 import car_commands_api, car_logs_api, track_segment_api
from backend.vehicle_control.service import start_mqtt_client, stop_mqtt_client, check_car_connection_timeouts
from backend.data.db.database import Base, engine
from backend.domain import track_segment, car_commands, car_logs # noqa: F401
from backend.domain import run_history  # noqa: F401
from backend.digital_sim.controller.v1 import digital_sim_api


logger = logging.getLogger(__name__)

app = FastAPI(title="DEEL - Digital Twin",
              version="0.1.0",
              docs_url="/docs",
              redoc_url="/redoc",
)

add_error_handling(app)


@app.on_event("startup")
def startup_event():
    Base.metadata.create_all(bind=engine)

    try:
        start_mqtt_client()
    except Exception as exc:
        log_unexpected_error(logger, "MQTT startup failed", exc)


async def _monitor_connections():
    while True:
        check_car_connection_timeouts()
        await asyncio.sleep(1)


@app.on_event("startup")
async def start_connection_monitor():
    app.state.connection_monitor = asyncio.create_task(_monitor_connections())


@app.on_event("shutdown")
async def stop_connection_monitor():
    task = getattr(app.state, "connection_monitor", None)
    if task is not None:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


@app.on_event("shutdown")
def shutdown_event():
    try:
        stop_mqtt_client()
    except Exception as exc:
        log_unexpected_error(logger, "MQTT shutdown failed", exc)


@app.get("/api/v1/health", tags=["Health"])
def health_check():
    return {"status": "ok"}

if settings.cors_allow_origins:
    app.add_middleware(
      CORSMiddleware,
      allow_origins=settings.cors_allow_origins,
      allow_credentials=True,
      allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
      allow_headers=["Content-Type"],
    )

api_v1_prefix = "/api/v1"
app.include_router(results_api.router, prefix=api_v1_prefix)
app.include_router(access_codes_api.router, prefix=api_v1_prefix)
app.include_router(auth_api.router, prefix=api_v1_prefix)
app.include_router(stakeholder_api.router, prefix=api_v1_prefix)
app.include_router(run_history_api.router, prefix=api_v1_prefix)
app.include_router(digital_twin.router, prefix=api_v1_prefix)
app.include_router(car_commands_api.router, prefix=api_v1_prefix)
app.include_router(car_logs_api.router, prefix=api_v1_prefix)
app.include_router(track_segment_api.router, prefix=api_v1_prefix)
app.include_router(digital_sim_api.router, prefix=api_v1_prefix)

if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=8000)
