
from dataclasses import dataclass

from backend.score import constants


@dataclass
class TripData:
    """Input data required to calculate a trip score."""

    # Environment
    co2_emission_g_per_km: float

    # Economic
    distance_km: float
    cost_per_km: float
    revenue_per_package: float
    start_budget: float
    budget_spent: float

    # Social
    is_rush_hour: bool

    # Energy
    soc_start_pct: float
    soc_end_pct: float

    # Safety
    pid_crash_value: float
    is_wrong_way: bool
    idle_time_sec: float

    # Maintenance
    speed_value: float
    pid_wear_value: float


@dataclass
class Weights:
    """Relative category weights and social penalty settings."""

    environment: float
    economic: float
    social: float
    energy: float
    safety: float
    maintenance: float

    rush_penalty: float


@dataclass(frozen=True)
class ScoreAdvancedConfig:
    """Immutable calculation parameters for one scoring run."""

    co2_emission_divisor: float = constants.CO2_EMISSION_DIVISOR
    profit_weight: float = constants.PROFIT_WEIGHT
    budget_weight: float = constants.BUDGET_WEIGHT
    wrong_way_penalty: float = constants.WRONG_WAY_PENALTY
    idle_time_reference_sec: float = constants.IDLE_TIME_REFERENCE_SEC
    max_idle_time_penalty: float = constants.MAX_IDLE_TIME_PENALTY
    speed_wear_factor: float = constants.SPEED_WEAR_FACTOR
    speed_weight: float = constants.SPEED_WEIGHT
    pid_wear_weight: float = constants.PID_WEAR_WEIGHT
    pid_crash_factor: float = constants.PID_CRASH_FACTOR
    max_pid_crash_penalty: float = constants.MAX_PID_CRASH_PENALTY
    route_reference_km: float = constants.ROUTE_REFERENCE_KM
    environment_max_route_penalty: float = constants.ENVIRONMENT_MAX_ROUTE_PENALTY
    economic_max_route_penalty: float = constants.ECONOMIC_MAX_ROUTE_PENALTY
    energy_max_route_penalty: float = constants.ENERGY_MAX_ROUTE_PENALTY
    maintenance_max_route_penalty: float = constants.MAINTENANCE_MAX_ROUTE_PENALTY
