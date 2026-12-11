
"""
config.py - Default input values and weights
===========================================

Defines the default trip data and category weights used by the
score calculation system.

TripData contains the input measurements required by the calculator.
The simulation replaces applicable default values with collected
simulation statistics.

Weights determine the relative importance of each scoring category.
Fixed calculation factors and penalty limits are defined in constants.py.

Usage:

    from backend.score.config import TRIP, WEIGHTS
    from backend.score.scoreCalculator import calculate_score

    result = calculate_score(TRIP, WEIGHTS)
    print(result["total"])

    # Optionally apply route-length penalties to the environment,
    # economic, energy and maintenance scores.
    # Only has an effect when car_id is also provided.
    result = calculate_score(
        TRIP, WEIGHTS, "car_01", route_length_km=12.5
    )
    print(result["total"])
"""

from backend.score.models import ScoreAdvancedConfig, TripData, Weights


# ---------------------------------------------
# Default trip data
# ---------------------------------------------

TRIP = TripData(

    # -- Environment --------------------------
    # CO2 emission rate in grams per kilometre.
    # With default constants: 0 g/km = 100 pts,
    # 300 g/km = 0 pts.
    co2_emission_g_per_km=2.0,

    # -- Economic -----------------------------
    # Distance travelled in kilometres.
    distance_km=2.0,

    # Variable operating cost per kilometre in euros.
    # Example: 0.30 = 30 cents per kilometre.
    cost_per_km=2.0,

    # Revenue per delivered package in euros.
    # The simulation multiplies this value by the number of
    # delivered packages before passing total revenue to the calculator.
    # The calculator currently interprets this field as total revenue.
    revenue_per_package=5.0,

    # Total available budget for the fleet or scoring period in euros.
    start_budget=1000.0,

    # Amount already spent from the available budget in euros.
    budget_spent=70.0,

    # -- Social -------------------------------
    # Indicates whether driving takes place during rush hour.
    is_rush_hour=False,

    # School zone scoring is not implemented yet.

    # -- Energy -------------------------------
    # Battery state of charge at the start of the trip [0-100].
    # Example: 90.0 = battery is 90% charged.
    soc_start_pct=10.0,

    # Battery state of charge at the end of the trip [0-100].
    soc_end_pct=8.0,

    # -- Safety -------------------------------
    # Normalised PID deviation [0.0-10.0].
    # 0.0 = stable steering, 10.0 = maximum PID penalty.
    # Currently a static default value.
    pid_crash_value=0.0,

    # Indicates whether wrong-way driving has been detected.
    # The simulation currently uses lane departure as a proxy.
    is_wrong_way=False,

    # Unnecessary idle time in seconds.
    # Simulation idle time excludes loading, delivery and parking.
    idle_time_sec=2.0,

    # -- Maintenance --------------------------
    # Abstract vehicle speed value [0-100], not kilometres per hour.
    # Higher values result in a higher speed-based wear penalty.
    speed_value=30.0,

    # Normalised PID correction intensity [0.0-1.0].
    # 0.0 = stable steering, 1.0 = maximum PID wear.
    # Currently a static default value.
    pid_wear_value=0.0,
)


# ---------------------------------------------
# Default category weights
# ---------------------------------------------
# Category weights do not need to sum to 100.
# The calculator normalises them automatically.
# A higher weight gives a category more influence
# on the final weighted score.

WEIGHTS = Weights(

    # Relative weight of the environment score.
    environment=2.0,

    # Relative weight of the economic score.
    economic=10.0,

    # Relative weight of the social score.
    social=1.0,

    # Relative weight of the energy score.
    energy=15.0,

    # Relative weight of the safety score.
    safety=3.0,

    # Relative weight of the maintenance score.
    maintenance=2.0,

    # Point deduction from the social score during rush hour [0-100].
    # A value of 0 disables the rush hour penalty.
    # This is a penalty setting, not a category weight.
    rush_penalty=0.0,
)


# Default calculation parameters for simulation scoring.
ADVANCED_CONFIG = ScoreAdvancedConfig()
