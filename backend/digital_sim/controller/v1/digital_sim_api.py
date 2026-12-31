import asyncio
import json
import logging

from backend.core.error_logging import log_unexpected_error

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from backend.digital_sim.service.simulation_service import SimulationService, SimulationExportError
from backend.digital_sim.constants import UPDATES_PER_SECOND
from backend.digital_sim.service.run_recorder import RunRecorder
from backend.services.run_history_access import websocket_owner
from backend.digital_sim.utils.sim_speed_util import get_steps_multiplier
from backend.digital_sim.controller.v1.simulation_validator import (
    SimulationStartPayload,
    SetSpeedPayload,
)


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/digital-sim")


@router.get("/status")
async def get_status():
    return {"status": "Digital Sim API is running"}


@router.websocket("/ws/simulation")
async def websocket_simulation_endpoint(websocket: WebSocket):
    await websocket.accept()

    simulation_service = SimulationService()
    simulation_service.is_paused = False
    simulation_task = None
    recorder = None
    disconnect_status = "disconnected"
    simulation_config = {"steps_multiplier": 1}

    try:
        while True:
            try:
                data = await websocket.receive_json()
            except json.JSONDecodeError:
                await websocket.send_json({"command": "error", "result": {"type": "validation_error"}})
                continue
            if not isinstance(data, dict):
                await websocket.send_json({"command": "error", "result": {"type": "validation_error"}})
                continue
            command = data.get("command")

            match command:
                case "start":
                    try:
                        raw_parameters = data.get("parameters", {})
                        if not isinstance(raw_parameters, dict):
                            await websocket.send_json({"command": "error", "result": {"type": "validation_error"}})
                            continue
                        parameters = SimulationStartPayload(**raw_parameters)
                        params_dict = parameters.model_dump()

                        # Bind history to the signed session, not to the start payload.
                        owner = await asyncio.to_thread(websocket_owner, websocket)

                        # Stop any previous loop before creating a new model.
                        _halt_simulation(simulation_service)
                        if simulation_task and not simulation_task.done():
                            simulation_task.cancel()
                            try:
                                await simulation_task
                            except asyncio.CancelledError:
                                pass

                        if recorder is not None:
                            storage = await recorder.finish(simulation_service, "replaced")
                            if storage and storage["status"] == "error":
                                await _send_error(websocket, "history_storage_error", "Previous run could not be saved")

                        recorder = None
                        result = simulation_service.start_simulation(params_dict)
                        recorder = RunRecorder(owner, parameters.scenario.name, parameters.demoMode)
                        simulation_service.is_paused = False

                        simulation_speed = parameters.simulationSpeed
                        simulation_config["steps_multiplier"] = (
                            get_steps_multiplier(simulation_speed)
                        )

                        await websocket.send_json({
                            "command": "simulation_started",
                            "result": result,
                        })

                        simulation_task = asyncio.create_task(
                            _run_simulation_loop(
                                websocket,
                                simulation_service,
                                simulation_config,
                                recorder,
                            )
                        )

                    except ValidationError as error:
                        advanced_error = any(item["loc"][:2] == ("scoreConfig", "advanced") for item in error.errors())
                        score_error = any(item["loc"] and item["loc"][0] == "scoreConfig" for item in error.errors())
                        await websocket.send_json({
                            "command": "error",
                            "result": {
                                "type": "validation_error",
                                "request": "start",
                                "message": ("Invalid advanced score settings: check required numeric values, positive divisors and reference time, penalties from 0 to 100, and internal weights summing to 1."
                                            if advanced_error else "Invalid score settings: use weights from 0 to 20 with at least one positive weight."
                                            if score_error else "Invalid simulation parameters."),
                            },
                        })

                case "stop":
                    _halt_simulation(simulation_service)

                    if simulation_task and not simulation_task.done():
                        simulation_task.cancel()
                        try:
                            await simulation_task
                        except asyncio.CancelledError:
                            pass

                    storage = await recorder.finish(simulation_service, "stopped") if recorder else None
                    result = simulation_service.stop_simulation()
                    if storage is not None:
                        result["runStorage"] = storage
                    await websocket.send_json({
                        "command": "simulation_stopped",
                        "result": result,
                    })

                case "pause":
                    if simulation_service.is_running:
                        simulation_service.is_paused = True

                        await websocket.send_json({
                            "command": "simulation_paused",
                            "result": {
                                "status": "simulation_paused",
                            },
                        })
                    else:
                        await websocket.send_json({
                            "command": "error",
                            "result": {
                                "type": "invalid_state",
                                "message": "No active simulation to pause",
                            },
                        })

                case "resume":
                    if (
                        simulation_service.is_running
                        and simulation_service.is_paused
                    ):
                        simulation_service.is_paused = False

                        await websocket.send_json({
                            "command": "simulation_resumed",
                            "result": {
                                "status": "simulation_running",
                            },
                        })
                    else:
                        await websocket.send_json({
                            "command": "error",
                            "result": {
                                "type": "invalid_state",
                                "message": "No paused simulation to resume",
                            },
                        })

                case "set_speed":
                    try:
                        raw_parameters = data.get("parameters", {})
                        if not isinstance(raw_parameters, dict):
                            await websocket.send_json({"command": "error", "result": {"type": "validation_error"}})
                            continue
                        speed_payload = SetSpeedPayload(**raw_parameters)
                        simulation_speed = speed_payload.simulationSpeed
                        simulation_config["steps_multiplier"] = (
                            get_steps_multiplier(simulation_speed)
                        )

                        await websocket.send_json({
                            "command": "speed_updated",
                            "simulationSpeed": simulation_speed,
                            "stepsMultiplier": (
                                simulation_config["steps_multiplier"]
                            ),
                        })

                    except ValidationError:
                        await websocket.send_json({
                            "command": "error",
                            "result": {
                                "type": "validation_error",
                            },
                        })

                case "get_stats":
                    stats = simulation_service.get_current_statistics()

                    if stats is None:
                        await websocket.send_json({
                            "command": "get_stats",
                            "status": "error",
                            "message": "No simulation running or started",
                        })
                    else:
                        await websocket.send_json({
                            "command": "get_stats",
                            "status": "success",
                            "data": stats,
                        })

                case "get_indicators":
                    # Raw measurements are requested separately from legacy
                    # statistics to avoid serializing a full board on every tick.
                    try:
                        indicators = simulation_service.get_current_indicators()
                        payload = indicators.to_dict() if indicators is not None else None
                    except Exception as error:
                        log_unexpected_error(logger, "Simulation indicators could not be collected", error)
                        await websocket.send_json({
                            "command": "get_indicators", "status": "error",
                            "message": "Simulation indicators could not be collected",
                        })
                        continue

                    if payload is None:
                        await websocket.send_json({
                            "command": "get_indicators", "status": "error",
                            "message": "No simulation run available",
                        })
                    else:
                        await websocket.send_json({
                            "command": "get_indicators", "status": "success",
                            "data": payload,
                        })

                case "export_data":
                    try:
                        csv_data = simulation_service.export_data_as_csv()
                    except SimulationExportError:
                        await websocket.send_json({
                            "command": "export_data", "status": "error",
                            "message": "Simulation data could not be exported",
                        })
                        continue

                    if csv_data is None:
                        await websocket.send_json({
                            "command": "export_data",
                            "status": "error",
                            "message": "No simulation data available",
                        })
                    else:
                        await websocket.send_json({
                            "command": "export_data",
                            "status": "success",
                            "data": csv_data,
                        })

    except WebSocketDisconnect:
        pass
    except Exception as error:
        disconnect_status = "failed"
        log_unexpected_error(logger, "Simulation command handling failed", error)
        _halt_simulation(simulation_service)
        await _send_error(websocket, "internal_error", "Simulation command could not be processed")
    finally:
        # Cleanup must not repeat the statistics calculation which may have failed.
        _halt_simulation(simulation_service)
        if simulation_task and not simulation_task.done():
            simulation_task.cancel()
            try:
                await simulation_task
            except asyncio.CancelledError:
                pass
        if recorder is not None:
            await recorder.finish(simulation_service, disconnect_status)
        simulation_service.dispose()


def _halt_simulation(service):
    service.is_running = False
    service.is_paused = False


async def _send_error(websocket, error_type, message):
    try:
        await websocket.send_json({
            "command": "error", "result": {"type": error_type, "message": message},
        })
    except Exception:
        # Best effort only; a failed error response is part of the same incident.
        pass


async def _run_simulation_loop(
    websocket: WebSocket,
    simulation_service: SimulationService,
    simulation_config: dict,
    recorder: RunRecorder | None = None,
):
    """
    Advance the simulation and send updates to the WebSocket client.

    While paused, keep the loop alive without executing model steps.
    """
    update_interval = 1.0 / UPDATES_PER_SECOND

    try:
        while simulation_service.is_running:
            if simulation_service.is_paused:
                await asyncio.sleep(update_interval)
                continue

            steps_multiplier = simulation_config.get("steps_multiplier", 1)
            step_result = None

            for _ in range(steps_multiplier):
                step_result = simulation_service.execute_step()

                if step_result.get("status") in (
                    "simulation_completed",
                    "simulation_deadlocked",
                ):
                    break

                if not simulation_service.is_running:
                    break

            if step_result:
                try:
                    status = step_result.get("status")

                    if recorder is not None and status in ("simulation_deadlocked", "simulation_completed"):
                        terminal_status = "completed" if status == "simulation_completed" else "deadlocked"
                        storage = await recorder.finish(simulation_service, terminal_status)
                        if storage is not None:
                            step_result["runStorage"] = storage

                    if status == "simulation_deadlocked":
                        await websocket.send_json({
                            "command": "simulation_deadlocked",
                            "reason": "Simulation entered a deadlock state",
                            "result": step_result,
                        })

                    elif status == "simulation_completed":
                        await websocket.send_json({
                            "command": "simulation_ended",
                            "reason": (
                                "All cars parked and all packages delivered"
                            ),
                            "result": step_result,
                        })

                    else:
                        await websocket.send_json({
                            "command": "simulation_update",
                            "result": step_result,
                        })

                except WebSocketDisconnect:
                    _halt_simulation(simulation_service)
                    if recorder is not None:
                        await recorder.finish(simulation_service, "disconnected")
                    break
                except Exception as error:
                    log_unexpected_error(logger, "Simulation update could not be sent", error)
                    _halt_simulation(simulation_service)
                    if recorder is not None:
                        await recorder.finish(simulation_service, "disconnected")
                    break

            if simulation_service.is_running:
                await asyncio.sleep(update_interval)

    except asyncio.CancelledError:
        raise

    except Exception as error:
        log_unexpected_error(logger, "Simulation step failed", error)
        _halt_simulation(simulation_service)
        if recorder is not None:
            await recorder.finish(simulation_service, "failed")
        await _send_error(websocket, "simulation_error", "Simulation stopped because a step failed")