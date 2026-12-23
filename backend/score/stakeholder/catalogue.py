"""Fixed indicator and criterion definitions for stakeholder scoring."""

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType


CATALOGUE_VERSION = 1


class Scope(StrEnum):
    FLEET = "fleet"
    CAR = "car"
    HOUSE = "house"
    ZONE = "zone"


class CollectionStatus(StrEnum):
    EXISTING_INPUT = "existing_input"
    DERIVED = "derived"
    REQUIRES_TRACKING = "requires_tracking"


@dataclass(frozen=True)
class IndicatorDefinition:
    id: str
    label: str
    unit: str
    description: str
    rationale: str
    source_variables: tuple[str, ...]
    aggregation: str
    scopes: tuple[Scope, ...]
    collection_status: CollectionStatus
    is_count: bool = False

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "label": self.label,
            "unit": self.unit,
            "description": self.description,
            "rationale": self.rationale,
            "sourceVariables": list(self.source_variables),
            "aggregation": self.aggregation,
            "scopes": [scope.value for scope in self.scopes],
            "collectionStatus": self.collection_status.value,
            "isCount": self.is_count,
        }


@dataclass(frozen=True)
class CriterionType:
    id: str
    label: str
    value: str
    description: str
    rationale: str

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "label": self.label,
            "value": self.value,
            "description": self.description,
            "rationale": self.rationale,
        }


FLEET_CAR = (Scope.FLEET, Scope.CAR)
FLEET_ONLY = (Scope.FLEET,)
FLEET_CAR_ZONE = (Scope.FLEET, Scope.CAR, Scope.ZONE)

_INDICATORS = (
    IndicatorDefinition(
        id="km_total",
        label="Distance travelled",
        unit="km",
        description="Total distance travelled by the vehicles.",
        rationale="Measures transport effort, not emissions directly.",
        source_variables=("CarAgent.distance_travelled_km",),
        aggregation="sum",
        scopes=FLEET_CAR,
        collection_status=CollectionStatus.EXISTING_INPUT,
    ),
    IndicatorDefinition(
        id="km_residential",
        label="Distance near homes",
        unit="km",
        description="Distance driven on road segments adjacent to homes.",
        rationale="A proxy for residential traffic exposure, not measured noise or pollution.",
        source_variables=("CarAgent.zone_tracker.km_residential", "BoardZones.residential_tiles"),
        aggregation="sum",
        scopes=FLEET_CAR_ZONE,
        collection_status=CollectionStatus.REQUIRES_TRACKING,
    ),
    IndicatorDefinition(
        id="idle_sec",
        label="Unnecessary idle time",
        unit="s",
        description="Time spent unnecessarily stationary, excluding planned loading, delivery and parking.",
        rationale="Measures avoidable waiting, not necessary service time.",
        source_variables=("CarAgent.time_idle_seconds",),
        aggregation="sum",
        scopes=FLEET_CAR,
        collection_status=CollectionStatus.EXISTING_INPUT,
    ),
    IndicatorDefinition(
        id="soc_used_pct",
        label="Battery charge used",
        unit="percentage points",
        description="Net decrease in state of charge per car; the fleet value is the mean across cars.",
        rationale="A battery-use proxy, not energy in kWh; assumes no charging during the run.",
        source_variables=("CarAgent.initial_state_of_charge", "CarAgent.state_of_charge"),
        aggregation="mean",
        scopes=FLEET_CAR,
        collection_status=CollectionStatus.DERIVED,
    ),
    IndicatorDefinition(
        id="packages_delivered",
        label="Packages delivered",
        unit="packages",
        description="Number of packages delivered during the run.",
        rationale="Measures service output, not whether deliveries were on time.",
        source_variables=("CarAgent.packages_delivered", "House.packages"),
        aggregation="sum",
        scopes=(Scope.FLEET, Scope.CAR, Scope.HOUSE),
        collection_status=CollectionStatus.EXISTING_INPUT,
        is_count=True,
    ),
    IndicatorDefinition(
        id="revenue_eur",
        label="Delivery revenue",
        unit="EUR",
        description="Delivered packages multiplied by the applicable revenue per package.",
        rationale="An economic estimate using the simulation tariff, not actual revenue.",
        source_variables=("CarAgent.packages_delivered", "TRIP.revenue_per_package"),
        aggregation="sum",
        scopes=FLEET_CAR,
        collection_status=CollectionStatus.DERIVED,
    ),
    IndicatorDefinition(
        id="cost_eur",
        label="Transport cost",
        unit="EUR",
        description="Distance travelled multiplied by the applicable cost per kilometre.",
        rationale="An operating cost estimate; excludes external costs and fixed overhead.",
        source_variables=("CarAgent.distance_travelled_km", "TRIP.cost_per_km"),
        aggregation="sum",
        scopes=FLEET_CAR,
        collection_status=CollectionStatus.DERIVED,
    ),
    IndicatorDefinition(
        id="lane_departures",
        label="Lane departures",
        unit="events",
        description="Number of distinct events in which a vehicle leaves its lane.",
        rationale="Measures lane departure events, not crashes or actual injury risk.",
        source_variables=("CarAgent.is_out_of_lane",),
        aggregation="sum",
        scopes=FLEET_CAR,
        collection_status=CollectionStatus.REQUIRES_TRACKING,
        is_count=True,
    ),
    IndicatorDefinition(
        id="lane_departures_school_zone",
        label="Lane departures near school",
        unit="events",
        description="Lane departure events that begin on a road segment in the school zone.",
        rationale="Makes child safety near school visible; does not measure pedestrian injuries.",
        source_variables=("CarAgent.zone_tracker.lane_departures_school_zone", "LaneDepartureEvent", "BoardZones.school_zone_tiles"),
        aggregation="sum",
        scopes=FLEET_CAR_ZONE,
        collection_status=CollectionStatus.REQUIRES_TRACKING,
        is_count=True,
    ),
    IndicatorDefinition(
        id="passes_school_tiles",
        label="School tile passes",
        unit="passes",
        description="Entries onto either of the two school tiles, counted once per tile visit.",
        rationale="Traffic exposure near school is a proxy for liveability, not measured noise.",
        source_variables=("CarAgent.zone_tracker.passes_school_tiles", "BoardZones.school_tiles"),
        aggregation="sum",
        scopes=FLEET_CAR_ZONE,
        collection_status=CollectionStatus.REQUIRES_TRACKING,
        is_count=True,
    ),
    IndicatorDefinition(
        id="junction_passes",
        label="Junction passes",
        unit="passes",
        description="Entries onto junction or roundabout tiles, counted once per tile visit.",
        rationale="Measures use of potentially conflicting road spaces, not actual collisions.",
        source_variables=("CarAgent.zone_tracker.junction_passes", "BoardZones.junction_tiles"),
        aggregation="sum",
        scopes=FLEET_CAR_ZONE,
        collection_status=CollectionStatus.REQUIRES_TRACKING,
        is_count=True,
    ),
    IndicatorDefinition(
        id="passes_per_house",
        label="Passes near homes",
        unit="passes",
        description="Vehicle entries onto the board tile of each physical house; the fleet value sums house visits.",
        rationale="A tile-level residential exposure proxy; a visit to a tile with two houses counts for both.",
        source_variables=("CarAgent.zone_tracker.house_passes", "BoardTile.house_ids"),
        aggregation="sum",
        scopes=(Scope.FLEET, Scope.CAR, Scope.HOUSE),
        collection_status=CollectionStatus.REQUIRES_TRACKING,
        is_count=True,
    ),
    IndicatorDefinition(
        id="max_cars_same_tile",
        label="Peak shared-tile occupancy",
        unit="cars",
        description="Largest number of cars on the same road tile at the same time during a run.",
        rationale="A congestion proxy; occupancy alone does not establish a traffic jam.",
        source_variables=("CarModel.tile_occupancy.max_cars_same_tile", "CarAgent.position"),
        aggregation="max",
        scopes=(Scope.FLEET, Scope.ZONE),
        collection_status=CollectionStatus.REQUIRES_TRACKING,
        is_count=True,
    ),
)

_CRITERIA = (
    CriterionType("air_quality", "Air quality", "health",
                  "How well a run limits air pollution.",
                  "Distance and battery use are only proxies until emissions are measured."),
    CriterionType("traffic_congestion", "Traffic & congestion", "accessibility",
                  "How well a run maintains traffic flow and limits congestion.",
                  "Traffic exposure and waiting do not fully describe accessibility."),
    CriterionType("road_safety", "Road safety", "safety",
                  "How safely vehicles operate in shared road space.",
                  "Lane departures and road exposure cannot measure all forms of danger."),
    CriterionType("liveability", "Liveability", "health",
                  "How well a run preserves pleasant residential and school surroundings.",
                  "Traffic exposure is measurable; residents' perceptions are not yet measured."),
    CriterionType("energy_grid", "Energy & grid", "sustainability",
                  "How efficiently a run uses energy and limits grid demand.",
                  "State of charge is a proxy; grid demand is not yet measured."),
    CriterionType("cost_effectiveness", "Cost-effectiveness", "prosperity",
                  "How well a run uses financial resources to provide deliveries.",
                  "Simulated costs and revenue omit wider economic effects."),
    CriterionType("service_level", "Service level", "fairness",
                  "How well a run provides delivery service to its recipients.",
                  "Delivery counts do not guarantee timely or equitable service."),
    CriterionType("vehicle_condition", "Vehicle condition", "sustainability",
                  "How well a run limits vehicle wear and preserves its condition.",
                  "No direct measurement of mechanical wear is currently available."),
)

# Read-only mappings prevent run configuration from modifying developer definitions.
INDICATOR_CATALOGUE = MappingProxyType({item.id: item for item in _INDICATORS})
CRITERION_CATALOGUE = MappingProxyType({item.id: item for item in _CRITERIA})


def get_catalogue() -> dict:
    """Return a fresh JSON-compatible representation for future clients."""
    return {
        "catalogueVersion": CATALOGUE_VERSION,
        "indicators": [item.to_dict() for item in INDICATOR_CATALOGUE.values()],
        "criteria": [item.to_dict() for item in CRITERION_CATALOGUE.values()],
    }
