import logging
from dataclasses import replace
from uuid import uuid4

from backend.score.config import WEIGHTS, ADVANCED_CONFIG
from backend.score.stakeholder.models import IndicatorSet
from backend.digital_sim.controller.v1.score_config_validator import (
    ADVANCED_FIELDS,
    ScoreConfigPayload,
    ScoreWeightsPayload,
)

from backend.core.error_logging import log_unexpected_error

from backend.digital_sim.domain.car_model import CarModel
from backend.digital_sim.domain.board_zones import BoardZones
from backend.digital_sim.constants import (
    CAR_ROUTE_WAYPOINTS_KEY, CARS_KEY, CAR_TARGET_SPEED_KEY, SCENARIO_KEY, 
    SCENARIO_NAME_KEY, SCENARIO_HOUSES_LIST_KEY, HOUSE_ROAD_COORDS_KEY, 
    HOUSES_ON_ROUTES_KEY, NUMERIC_AGENT_REPORTER_KEYS,
    MAP_ROWS_KEY,
)
from backend.digital_sim.utils.coordinate_util import convert_waypoints_array_from_svg_to_math
from backend.digital_sim.service.simulation_statistics import get_simulation_statistics
from backend.digital_sim.service.simulation_indicator_source import SimulationIndicatorSource
from backend.digital_sim.service.simulation_scoring import calculate_simulation_scores
import gc


logger = logging.getLogger(__name__)


class SimulationExportError(Exception):
    pass


class SimulationService:
    def __init__(self):
        self.model = None
        self.is_running = False
        self.is_paused = False
        self._score_weights = replace(WEIGHTS)
        self._score_advanced = replace(ADVANCED_CONFIG)
        self._indicator_source: SimulationIndicatorSource | None = None
        self._indicator_run_id: str | None = None
    
    def start_simulation(self, parameters: dict):
        """
        Start a new simulation with the given parameters.
        
        Args:
            parameters: Dictionary containing cars, carTargetSpeed, scenario, and housesOnRoutes
        """
        # Validate and prepare an independent score configuration.
        score_config = ScoreConfigPayload.model_validate(
            parameters.get("scoreConfig", {})
        )
        score_weights = replace(WEIGHTS, **score_config.weights.model_dump())
        score_advanced = score_config.advanced.to_domain()

        # Validate and snapshot the current layout before replacing a run.
        map_rows = parameters.get(MAP_ROWS_KEY, 7)
        board_zones = BoardZones.from_payload(
            parameters.get("boardTiles"), map_rows=map_rows,
        )

        # Clean up any existing model before starting a new simulation
        if self.model is not None:
            self.dispose()
        
        cars = parameters.get(CARS_KEY, [])
        car_target_speed = parameters.get(CAR_TARGET_SPEED_KEY, 50)

        scenario = parameters.get(SCENARIO_KEY, {})
        scenario_name = scenario.get(SCENARIO_NAME_KEY, "unknown")
        houses = scenario.get(SCENARIO_HOUSES_LIST_KEY, [])
        houses_on_routes = parameters.get(HOUSES_ON_ROUTES_KEY, {})

        # Convert route waypoints from SVG coordinates to mathematical coordinates for each car
        for car in cars:
            car[CAR_ROUTE_WAYPOINTS_KEY] = convert_waypoints_array_from_svg_to_math(car.get(CAR_ROUTE_WAYPOINTS_KEY, []), map_rows)
        
        # Convert house roadCoords from SVG coordinates to mathematical coordinates for each house
        for house in houses:
            house[HOUSE_ROAD_COORDS_KEY] = convert_waypoints_array_from_svg_to_math(house.get(HOUSE_ROAD_COORDS_KEY, []), map_rows)
        
        demo_mode = parameters.get("demoMode", False)
        demo_routes = {}
        if demo_mode:
            for route in parameters.get("demoRoutes", []):
                demo_routes.setdefault(route["carId"], []).append({
                    "name": route["routeName"],
                    "waypoints": convert_waypoints_array_from_svg_to_math(
                        route["routeWaypoints"], map_rows
                    ),
                })

        # Older clients omit the layout and keep the original model construction.
        zone_options = {"board_zones": board_zones} if board_zones is not None else {}

        # Pass the complete configuration when creating the model.
        self.model = CarModel(
            cars=cars,
            car_target_speed=car_target_speed,
            scenario_name=scenario_name,
            houses=houses,
            houses_on_routes=houses_on_routes,
            map_rows=map_rows,
            demo_mode=demo_mode,
            demo_routes=demo_routes,
            **zone_options,
        )
        self._score_weights = score_weights
        self._score_advanced = score_advanced
        # A new model owns a new measurement source, tariff snapshot and run ID.
        self._indicator_source = SimulationIndicatorSource(self.model)
        self._indicator_run_id = uuid4().hex
        self.is_paused = False
        self.is_running = True

        return {
            "status": "simulation_started",
            **self.model.get_simulation_state(),
            "score_config": self.get_used_score_config(),
        }

    
    def execute_step(self):
        """
        Execute one step of the simulation.
        
        Checks if simulation should auto-complete after each step.
        
        Returns:
            Dictionary with complete simulation state (agents, houses, packages)
        """
        if not self.is_running or not self.model:
            return {"status": "simulation_not_running"}
        if self.is_paused:
            return {"status": "simulation_paused"}

        self.model.step()

        if self.model.demo_mode:
            status = "simulation_running"
        elif self.model.is_simulation_complete():
            self.is_running = False
            status = "simulation_completed"
        elif self.model.is_deadlocked():
            self.is_running = False
            status = "simulation_deadlocked"
        else:
            status = "simulation_running"

        return {
            "status": status,
            **self.model.get_simulation_state(),
            **self.get_current_statistics(),
        }

    def stop_simulation(self):
        """Stop the current simulation."""
        self.is_paused = False
        self.is_running = False

        result = {
            "status": "simulation_stopped",
        }

        if self.model is not None:
            result.update(self.model.get_simulation_state())
            result.update(self.get_current_statistics())

        return result

    def get_current_indicators(self) -> IndicatorSet | None:
        """Read a fresh immutable snapshot of the current or stopped run.

        Collection is on demand and independent of the legacy score path.
        The model is retained after completion/stop until disposal or a new run.
        """
        if self.model is None or self._indicator_source is None or self._indicator_run_id is None:
            return None
        return self._indicator_source.collect_indicators(self._indicator_run_id)

    def get_current_statistics(self):
        simulation_stats = get_simulation_statistics(self.model)
        trip_scores = calculate_simulation_scores(
            self.model,
            self._score_weights,
            advanced_config=self._score_advanced,
        )

        result = {
            "simulation_stats": simulation_stats,
            "trip_scores": trip_scores,
        }
        if self.model is not None:
            result["score_config"] = self.get_used_score_config()
        return result

    def get_used_score_config(self) -> dict | None:
        """Serialize the effective configuration of the current or stopped run."""
        if self.model is None:
            return None

        # Read the same per-run objects used by calculate_simulation_scores.
        # Return fresh dictionaries so consumers cannot change the run settings.
        advanced = self._score_advanced
        return {
            "weights": {
                name: getattr(self._score_weights, name)
                for name in ScoreWeightsPayload.model_fields
            },
            "advanced": {
                api: getattr(advanced, domain)
                for api, domain in ADVANCED_FIELDS.items()
            },
            # These settings are not editable in the simulation dashboard.
            "fixed": {
                "rushPenalty": self._score_weights.rush_penalty,
                "pidCrashFactor": advanced.pid_crash_factor,
                "maxPidCrashPenalty": advanced.max_pid_crash_penalty,
                "routeReferenceKm": advanced.route_reference_km,
                "environmentMaxRoutePenalty": advanced.environment_max_route_penalty,
                "economicMaxRoutePenalty": advanced.economic_max_route_penalty,
                "energyMaxRoutePenalty": advanced.energy_max_route_penalty,
                "maintenanceMaxRoutePenalty": advanced.maintenance_max_route_penalty,
            },
        }

    def export_data_as_csv(self):
        """Export Mesa DataCollector agent and model data as combined CSV string.
        
        Returns:
            CSV string with all collected agent and model data or None if no simulation is active.
            
            CSV structure includes:
            - Step, AgentID (from agent data)
            - Agent metrics: distance_travelled, time_driving_seconds, status, etc.
            - Model metrics: total_packages_in_scenario, total_packages_undelivered
            - Effective score configuration, repeated for each collected agent row
        """
        if not self.model or not self.model.datacollector:
            return None
        
        try:
            # Get both agent and model variables dataframes from Mesa DataCollector
            agent_data = self.model.datacollector.get_agent_vars_dataframe()
            model_data = self.model.datacollector.get_model_vars_dataframe()
            
            # Round numeric columns in agent data to 2 decimal places
            for col in NUMERIC_AGENT_REPORTER_KEYS:
                if col in agent_data.columns:
                    agent_data[col] = agent_data[col].round(2)
            
            # Merge agent and model data on Step index
            merged_data = agent_data.copy()
            for col in model_data.columns:
                merged_data[col] = agent_data.index.get_level_values('Step').map(model_data[col])
            
            # Add the effective score settings without changing existing metrics.
            config = self.get_used_score_config()
            for group, prefix in (
                ("weights", "score_weight"),
                ("advanced", "score_advanced"),
                ("fixed", "score_fixed"),
            ):
                for name, value in config[group].items():
                    merged_data[f"{prefix}_{name}"] = value

            # Convert to CSV string
            return merged_data.to_csv()
        except Exception as e:
            log_unexpected_error(logger, "Simulation CSV export failed", e)
            raise SimulationExportError("Simulation export failed") from None
    
    def dispose(self):
        """Destroy all simulation data."""

        self.is_running = False
        self.is_paused = False
        self._indicator_source = None
        self._indicator_run_id = None
        self.model = None

        gc.collect()
