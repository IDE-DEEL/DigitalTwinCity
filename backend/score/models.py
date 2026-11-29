
from dataclasses import dataclass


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
