"""Illustrative, developer-owned starting definitions for the seven role cards."""

from dataclasses import dataclass, replace
from types import MappingProxyType

from backend.score.stakeholder.catalogue import get_catalogue
from backend.score.stakeholder.definitions import (
    ROLE_SCHEMA_VERSION,
    CriterionFormula,
    StakeholderRole,
)


@dataclass(frozen=True)
class StarterCriterion:
    definition: CriterionFormula
    why_en: str

    def example(self) -> dict:
        return {"nl": self.definition.why, "en": self.why_en}

    def to_dict(self) -> dict:
        return {"definition": self.definition.to_dict(), "exampleWhy": self.example()}


def _starter(criterion: str, formula: str, why_nl: str, why_en: str) -> StarterCriterion:
    return StarterCriterion(CriterionFormula(criterion, formula, 10, why_nl), why_en)


# Anchors are teaching examples, not measured policy targets. All formulas use
# available fleet indicators; proxy limitations are part of the explanations.
CRITERION_STARTERS = MappingProxyType({
    item.definition.criterion: item for item in (
        _starter("air_quality", "scale(km_total, 50, 0)",
                 "Minder kilometers kunnen de uitstoot beperken; dit meet geen luchtvervuiling.",
                 "Less distance may reduce emissions; this does not measure air pollution."),
        _starter("traffic_congestion", "scale(max_cars_same_tile, 5, 1)",
                 "Weinig auto's tegelijk op een tegel beperkt drukte; bezetting is geen filemeting.",
                 "Fewer cars on one tile may reduce congestion; occupancy is not a jam measurement."),
        _starter("road_safety", "scale(lane_departures, 5, 0)",
                 "Minder afwijkingen van de rijbaan is wenselijk voor de verkeersveiligheid.",
                 "Fewer lane departures are desirable for road safety."),
        _starter("liveability", "scale(km_residential, 20, 0)",
                 "Minder verkeer langs woningen kan de leefbaarheid verbeteren; geluid wordt niet gemeten.",
                 "Less residential traffic may improve liveability; noise is not measured."),
        _starter("energy_grid", "scale(soc_used_pct, 20, 0)",
                 "Minder verlies van acculading beperkt de laadbehoefte; kWh en netbelasting worden niet gemeten.",
                 "Less battery charge used may reduce charging demand; kWh and grid load are not measured."),
        _starter("cost_effectiveness", "scale(revenue_eur - cost_eur, -20, 100)",
                 "Een hoger verschil tussen geschatte opbrengsten en kosten is gunstig.",
                 "A larger difference between estimated revenue and cost is favourable."),
        _starter("service_level", "scale(packages_delivered, 0, 25)",
                 "Meer afgeleverde pakketten verhoogt de dienstverlening; stiptheid is niet gemeten.",
                 "More delivered packages improves service output; punctuality is not measured."),
        _starter("vehicle_condition", "scale(km_total, 50, 0)",
                 "Minder gebruik kan slijtage beperken; voertuigconditie wordt niet direct gemeten.",
                 "Less use may reduce wear; vehicle condition is not measured directly."),
    )
})


def _choice(criterion: str, weight: float, *, formula: str | None = None,
            why_nl: str | None = None, why_en: str | None = None) -> StarterCriterion:
    base = CRITERION_STARTERS[criterion]
    return StarterCriterion(
        replace(base.definition, weight=weight,
                formula=base.definition.formula if formula is None else formula,
                why=base.definition.why if why_nl is None else why_nl),
        base.why_en if why_en is None else why_en,
    )


@dataclass(frozen=True)
class RoleCard:
    id: str
    label_nl: str
    label_en: str
    description_nl: str
    description_en: str
    interests_nl: str
    interests_en: str
    criteria: tuple[StarterCriterion, ...]

    @property
    def definition(self) -> StakeholderRole:
        return StakeholderRole(
            name=self.label_nl,
            description=self.description_nl,
            criteria=tuple(item.definition for item in self.criteria),
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "labels": {"nl": self.label_nl, "en": self.label_en},
            "descriptions": {"nl": self.description_nl, "en": self.description_en},
            "interests": {"nl": self.interests_nl, "en": self.interests_en},
            "definition": self.definition.to_dict(),
            "examples": {item.definition.criterion: item.example() for item in self.criteria},
        }


_ROLE_CARDS = (
    RoleCard(
        "mobility", "Mobiliteit", "Mobility",
        "Gemeentelijk perspectief op bereikbaarheid en verkeersstromen.",
        "Municipal perspective on accessibility and traffic flows.",
        "Doorstroming, veilige wegen en bereikbare bestemmingen.",
        "Traffic flow, safe roads and accessible destinations.",
        (_choice("traffic_congestion", 45), _choice("road_safety", 35,
            formula="scale(lane_departures / max(km_total, 0.1) * 100, 5, 0)",
            why_nl="Afwijkingen per 100 km maken verschillende routeafstanden vergelijkbaar; de noemer heeft een ondergrens.",
            why_en="Departures per 100 km compare different route distances; the denominator has a floor."),
         _choice("service_level", 20)),
    ),
    RoleCard(
        "healthy_environment", "Gezonde leefomgeving", "Healthy living environment",
        "Gemeentelijk perspectief op gezondheid en blootstelling aan verkeer.",
        "Municipal perspective on health and traffic exposure.",
        "Minder uitstoot, minder verkeer bij woningen en een veilige omgeving.",
        "Lower emissions, less traffic near homes and a safe environment.",
        (_choice("air_quality", 45), _choice("liveability", 40), _choice("road_safety", 15)),
    ),
    RoleCard(
        "public_space_green", "Openbare ruimte & groen", "Public space & greenery",
        "Gemeentelijk perspectief op het gebruik en beheer van de openbare ruimte.",
        "Municipal perspective on shared public space and its management.",
        "Minder hinder, weinig onnodig stilstaande voertuigen en prettig gebruik van de ruimte.",
        "Less obstruction, less unnecessary idling and pleasant shared spaces.",
        (_choice("traffic_congestion", 50, formula="scale(idle_sec, 120, 0)",
            why_nl="Onnodige stilstand kan openbare ruimte bezetten; afleverstops en parkeertijd worden hierin niet gemeten.",
            why_en="Avoidable idling can occupy public space; delivery stops and parking time are not measured here."),
         _choice("liveability", 50)),
    ),
    RoleCard(
        "energy", "Energie", "Energy",
        "Gemeentelijk perspectief op energiegebruik en laadbehoefte.",
        "Municipal perspective on energy use and charging demand.",
        "Efficiënt accugebruik en dienstverlening met beperkte laadbehoefte.",
        "Battery efficiency and deliveries with limited charging demand.",
        (_choice("energy_grid", 80), _choice("service_level", 20)),
    ),
    RoleCard(
        "logistics_company", "Logistiek bedrijf", "Logistics company",
        "Perspectief van het bedrijf dat pakketten vervoert en voertuigen inzet.",
        "Perspective of the company transporting parcels and operating vehicles.",
        "Opbrengsten, kosten, aantal leveringen en voertuiggebruik.",
        "Revenue, costs, delivery output and vehicle use.",
        (_choice("cost_effectiveness", 45), _choice("service_level", 35), _choice("vehicle_condition", 20)),
    ),
    RoleCard(
        "residents", "Bewoners", "Residents",
        "Perspectief van bewoners die pakketbezorging en verkeershinder ervaren.",
        "Perspective of residents receiving parcels and experiencing street traffic.",
        "Een prettige en veilige straat met bereikbare pakketbezorging.",
        "A pleasant, safe street with accessible parcel delivery.",
        (_choice("liveability", 40, formula="scale(passes_per_house, 60, 0)",
            why_nl="Minder passages langs huizen vermindert de gemeten verkeersblootstelling; dit meet geen geluid.",
            why_en="Fewer passes near houses reduce measured traffic exposure; this does not measure noise."),
         _choice("service_level", 40), _choice("road_safety", 20)),
    ),
    RoleCard(
        "school_board", "Schoolbestuur", "School board",
        "Perspectief van een school die opkomt voor leerlingen en hun omgeving.",
        "Perspective of a school representing pupils and their surroundings.",
        "Veilige schoolroutes en weinig verkeershinder rond het schoolterrein.",
        "Safe school routes and limited traffic around the school.",
        (_choice("road_safety", 60, formula="scale(lane_departures_school_zone, 3, 0)",
            why_nl="Leerlingen moeten veilig van en naar school kunnen lopen en fietsen.",
            why_en="Pupils should be able to walk and cycle safely to and from school."),
         _choice("liveability", 40, formula="scale(passes_school_tiles, 20, 0)",
            why_nl="Minder passages rond de school beperken de verkeershinder voor leerlingen en ouders.",
            why_en="Fewer passes near the school limit traffic exposure for pupils and parents.")),
    ),
)

ROLE_CARDS = MappingProxyType({card.id: card for card in _ROLE_CARDS})


def get_role_configuration_catalogue() -> dict:
    """Return fresh catalogue and starter data; never expose mutable defaults."""
    return {
        **get_catalogue(),
        "schemaVersion": ROLE_SCHEMA_VERSION,
        "roles": [card.to_dict() for card in ROLE_CARDS.values()],
        "criterionDefaults": {
            key: starter.to_dict() for key, starter in CRITERION_STARTERS.items()
        },
    }
