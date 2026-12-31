# Stakeholderscores berekenen en onderbouwen (ME-12)

## Doel

De `StakeholderCalculator` berekent per stakeholder één score voor een
vastgelegde `IndicatorSet`. De gekozen criteria, eigen formules, gewichten en
onderbouwingen bepalen die score. Verschillende stakeholders kunnen hetzelfde
meetresultaat onafhankelijk beoordelen. Er wordt geen algemene stadsscore
berekend.

De calculator hergebruikt de indicator- en criteriacatalogi en datamodellen uit
ME-09, de meetgegevens uit ME-10 en de formule-engine uit ME-11. Hij heeft geen
afhankelijkheid van een simulatiemodel of van de bestaande ScoreCalculator.
Frontend, opslag, import/export en vergelijking van simulatieruns vallen
buiten ME-12.

## ME-12.1–12.3 — Berekening en validatie

### Verantwoordelijkheden

```mermaid
flowchart TD
    A["StakeholderRole: criteria, formules, gewichten, onderbouwingen"] --> C["StakeholderCalculator"]
    B["IndicatorSet: fleet-meetwaarden"] --> C
    C --> D["Valideer alle geselecteerde formules"]
    D --> E["ME-11: bereken afzonderlijke criteriumscores"]
    C --> F["Normaliseer relatieve gewichten"]
    E --> G["Weighted sum: bijdrage per criterium"]
    F --> G
    G --> H["StakeholderScore: totaalscore en uitsplitsing"]
    D --> I["Expliciete fout: geen score"]
    E --> I
```

- `CriterionFormula` en `StakeholderRole` bewaken de bestaande vaste
  criteriacatalogus, unieke criteria, verplichte formule en onderbouwing,
  versies en geldige relatieve gewichten. Gewichten zijn eindig,
  niet-negatief en minimaal één gewicht is positief.
- De calculator valideert alle geselecteerde formules vooraf via
  `validate_formula()`. Daarna wordt elk criterium berekend via
  `evaluate_formula()` uit ME-11.
- De calculator gebruikt uitsluitend de fleet-vector van de IndicatorSet,
  zoals afgesproken in ME-11. De aggregatie van voertuig-, huis- en
  zonedata blijft de verantwoordelijkheid van ME-10.
- Ook criteria met gewicht nul worden gevalideerd en berekend. Een
  geldige score daarvan is zichtbaar, maar de gewogen bijdrage is nul.
  Een ongeldig criterium wordt nooit stilzwijgend overgeslagen.
- De originele rol, gewichten en meetgegevens worden niet aangepast.

### Weighted sum

Voor criterium i met oorspronkelijk gewicht w_i en score s_i gelden:

```text
W = sum(w_i)
n_i = w_i / W
b_i = n_i * s_i
stakeholderscore = sum(b_i)
```

De genormaliseerde gewichten n_i liggen tussen 0 en 1 en tellen, behoudens
floating-pointverschillen, op tot 1. De originele gewichten hoeven niet op 100
uit te komen. De bestaande validatie uit ME-09 vereist een eindig positief
totaalgewicht; een gewichtensom die buiten het representabele floating-
pointbereik valt, wordt afgewezen.

Criteriumscores worden door ME-11 begrensd tot 0–100. De calculator bewaart
de onafgeronde scores en bijdragen en gebruikt een nauwkeurige som
(`math.fsum`). De eindscore wordt alleen begrensd om eventuele numerieke
afrondingsafwijkingen aan de grenzen van 0–100 te voorkomen. Bij presentatie
kan later op bijvoorbeeld twee decimalen worden afgerond.

### Voorbeeld uit het stakeholderontwerp

| Criterium | Formule | Indicatorwaarde | Gewicht | Genormaliseerd gewicht | Score | Bijdrage |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Road safety | `scale(lane_departures_school_zone, 3, 0)` | 1 | 60 | 0,60 | 66,67 | 40,00 |
| Liveability | `scale(passes_school_tiles, 20, 0)` | 8 | 40 | 0,40 | 60,00 | 24,00 |
| **Totaal** | | | **100** | **1,00** | | **64,00** |

De tabel toont afgeronde waarden ter illustratie. De backend bewaart de
onafgeronde berekening.

## ME-12.4 — Resultaatstructuur

Gebruik van de publieke calculator:

```python
from backend.score.stakeholder.definitions import CriterionFormula, StakeholderRole
from backend.score.stakeholder.models import IndicatorSet
from backend.score.stakeholder.stakeholder_calculator import StakeholderCalculator

school = StakeholderRole("School board", [
    CriterionFormula("road_safety",
                     "scale(lane_departures_school_zone, 3, 0)", 60,
                     "Children walk to school"),
    CriterionFormula("liveability",
                     "scale(passes_school_tiles, 20, 0)", 40,
                     "Traffic exposure near school"),
])
snapshot = IndicatorSet(
    "run-1", "simulation",
    fleet={"lane_departures_school_zone": 1, "passes_school_tiles": 8},
)

calculator = StakeholderCalculator()
result = calculator.calculate(school, snapshot)
print(result.total)  # Approximately 64
print(result.criteria[0].normalized_weight)  # 0.6
print(result.to_dict())
```

De `StakeholderScore` bevat de run-ID, de volledige onveranderlijke
stakeholderdefinitie, de totaalscore en een geordende uitsplitsing. Per
`CriterionScore` worden de volgende onderdelen vastgelegd:

| Veld in `to_dict()` | Betekenis |
| --- | --- |
| `criterion`, `value` | ID en value tag uit de criteriacatalogus |
| `formula` | Exact de gebruikte formule |
| `why` | Door de student gegeven onderbouwing |
| `weight` | Oorspronkelijk gewicht |
| `normalizedWeight` | Genormaliseerd gewicht als fractie tussen 0 en 1 |
| `indicatorValues` | Alleen de indicatoren die de formule daadwerkelijk gebruikt |
| `score` | Criteriumscore tussen 0 en 100 |
| `contribution` | Gewogen bijdrage aan de stakeholder score |

De bestaande resultaatmodellen bewaken de samenhang tussen geselecteerde
criteria, genormaliseerde gewichten, bijdragen en totaalscore. Het nieuwe
veld is aanvullend op het interne schemaVersion 1. Bij het teruglezen van
een oudere resultaatstructuur zonder `normalizedWeight` wordt deze waarde
afgeleid uit de rol. Een expliciet meegestuurd inconsistent gewicht wordt
afgewezen. Deze uitbreiding is geen nieuwe import- of exportfunctie;
`to_dict()` en `from_dict()` bestaan al in de domeinmodellen.

## ME-12.5 — Onafhankelijke stakeholders en fouten

De publieke methoden zijn:

- `validate_role(role)`: valideert vooraf alle formules en geeft hun
  benodigde indicator-ID's terug in criteriumvolgorde.
- `calculate(role, indicators)`: geeft één `StakeholderScore` terug.
  Bij een ongeldige rol of formule of ontbrekende benodigde meetwaarde
  wordt een `StakeholderCalculationError` opgegooid. Er ontstaat geen
  gedeeltelijke, fictieve of vervangende score.
- `calculate_many(roles, indicators)`: geeft een tuple met per
  stakeholder een `StakeholderScore` of `StakeholderFailure` terug.
  De volgorde van de invoer blijft behouden, ook wanneer namen gelijk
  zijn. Een ongeldige gedeelde IndicatorSet is een fout van het hele
  verzoek; een fout in één rol heeft geen invloed op de overige rollen.

```python
from backend.score.stakeholder.results import StakeholderFailure

mobility = StakeholderRole("Mobility", [
    CriterionFormula("road_safety", "scale(lane_departures, 10, 0)",
                     1, "Road safety across the city"),
])
for outcome in calculator.calculate_many([school, mobility], snapshot):
    if isinstance(outcome, StakeholderFailure):
        print(outcome.stakeholder, outcome.message)
    else:
        print(outcome.role.name, outcome.total)
```

In dit voorbeeld ontbreekt `lane_departures` in de snapshot.
Het schoolbestuur krijgt een geldige score en Mobility een foutresultaat,
niet de score nul. `StakeholderFailure` bevat de run-ID, stakeholdernaam
(indien beschikbaar), fase, foutmelding, criterium-ID en indicator-ID
(indien van toepassing). Het object bevat bewust geen totaalscore.

De foutfasen zijn `definition`, `indicators`, `formula` en
`evaluation`. De bestaande datamodellen wijzen ongeldige ruwe definities
al af bij hun constructie. Onverwachte programmeerfouten worden niet
verborgen als normale stakeholderfouten. De calculator is stateless en
berekent nooit een gezamenlijke stadsscore.

## ME-12.6 — Testen

Gerichte tests vanuit de repository-root:

```powershell
python -m unittest backend.tests.test_stakeholder_calculator -v
python -m pytest backend/tests/test_stakeholder_calculator.py -v
```

De nieuwe tests controleren het schoolbestuurvoorbeeld, de koppeling met
de echte ME-10-meetadapter en ME-11-formule-engine, alle criteriakeuzes,
gewichten (ook nul en zeer kleine/grote waarden), normalisatie, grenzen,
bijdragen, volledige resultaatinformatie, foutisolatie, immutabiliteit
en determinisme. De meetadaptertest gebruikt een modeltestfixture; er
wordt geen nieuwe simulatie gestart.

Gerichte regressietest:

```powershell
python -m unittest backend.tests.test_stakeholder_calculator backend.tests.test_formula_engine backend.tests.test_score_calculator backend.tests.test_stakeholder_definitions backend.tests.test_stakeholder_results backend.tests.test_stakeholder_indicator_set backend.tests.test_stakeholder_catalogue backend.tests.test_simulation_indicator_source -v
```

Voer voor het mergen ook de volledige backendtestsuite uit in de reguliere
projectomgeving:

```powershell
python -m pytest backend/tests -v
```
