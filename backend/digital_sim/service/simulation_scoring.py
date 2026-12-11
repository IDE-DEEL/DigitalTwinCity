
from dataclasses import replace

from backend.score.models import TripData, Weights, ScoreAdvancedConfig
from backend.score.scoreCalculator import calculate_score
from backend.score.config import WEIGHTS, TRIP, ADVANCED_CONFIG


def calculate_simulation_scores(
    model,
    weights: Weights | None = None,
    *,
    advanced_config: ScoreAdvancedConfig = ADVANCED_CONFIG,
) -> dict | None:
    """
    Calculate one aggregated score for the entire simulation run,
    based on combined data from all agents.
    """
    if not model or not model.agents:
        return None

    agents = model.agents
    num_agents = len(agents)

    # ── Sum ──────────────────────────────────────────────
    total_distance_km = sum(
        agent.distance_travelled_km for agent in agents
    )
    total_packages_delivered = sum(
        agent.packages_delivered for agent in agents
    )

    # Aggregate idle time across all agents.
    # Exclude necessary stops for loading, delivery and parking.
    total_idle_time = sum(
        agent.time_idle_seconds for agent in agents
    )

    # ── Averages ─────────────────────────────────────────
    avg_soc_start = sum(
        agent.initial_state_of_charge for agent in agents
    ) / num_agents

    avg_soc_end = sum(
        agent.state_of_charge for agent in agents
    ) / num_agents

    avg_target_speed = model.car_target_speed

    # ── Cost/revenue over the entire run ─────────────────
    total_cost = TRIP.cost_per_km * total_distance_km
    total_revenue = (
        TRIP.revenue_per_package * total_packages_delivered
    )

    # ── Emissions ────────────────────────────────────────
    # The environmental score expects emissions in grams per
    # kilometre, not total emissions in grams.
    co2_emission_g_per_km = TRIP.co2_emission_g_per_km

    # ── Booleans: if one agent is true, count for the run ─
    # Leaving the lane is currently treated as a wrong-way
    # driving violation by the scoring system.
    any_wrong_way = any(
        agent.went_out_of_lane for agent in agents
    )

    # ── Aggregated trip data ─────────────────────────────
    trip = TripData(
        co2_emission_g_per_km=co2_emission_g_per_km,
        distance_km=total_distance_km,
        cost_per_km=TRIP.cost_per_km,
        revenue_per_package=total_revenue,
        start_budget=TRIP.start_budget,
        budget_spent=total_cost,
        is_rush_hour=TRIP.is_rush_hour,
        soc_start_pct=avg_soc_start,
        soc_end_pct=avg_soc_end,
        is_wrong_way=any_wrong_way,
        idle_time_sec=total_idle_time,
        speed_value=avg_target_speed * 100,
        pid_crash_value=TRIP.pid_crash_value,
        pid_wear_value=TRIP.pid_wear_value,
    )

    # Use independent default weights when no configuration is provided.
    if weights is None:
        weights = replace(WEIGHTS)

    return calculate_score(trip, weights, advanced_config=advanced_config)
