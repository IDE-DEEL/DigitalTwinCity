# ME-09 – Indicatorcatalogus en datastructuur voor stakeholderscoring

## Doel

De bestaande ScoreCalculator uit ME-03 tot en met ME-07 blijft ongewijzigd.
Het nieuwe ontwerp volgt *Learner-defined stakeholder scoring in DigitalTwinCity*
(Steven, 18 december 2026), in het bijzonder pagina 2, 3, 8 en 9.
De ontwikkelaar bepaalt wat de simulatie meet en welke criteriumtypen beschikbaar
zijn. De leerling bepaalt later de formules, de selectie en de weging per stakeholder.

De catalogus bevat geen vaste formules of categoriegewichten. Elke stakeholder
krijgt in een volgende story een eigen score, zonder overkoepelende stadsscore.

## Architectuur

```mermaid
flowchart LR
    A["Simulatie / agentvariabelen"] --> B["IndicatorSource (ME-10)"]
    C["Fysieke Digital Twin (later)"] -.-> B
    B --> D["IndicatorSet per run"]
    E["Vaste indicatorcatalogus"] --> D
    E --> F["Formule-editor (later)"]
    G["Vaste criteriumcatalogus"] --> F
    F --> H["StakeholderRole"]
    D --> I["StakeholderScore (evaluatie later)"]
    H --> I
```

De nieuwe bestanden bevinden zich in
[backend/score/stakeholder](../backend/score/stakeholder/):

- `catalogue.py`: onveranderlijke indicator- en criteriumdefinities.
- `models.py`: gevalideerde, onveranderlijke metingen per run en een
  gemeenschappelijke interface voor bronnen van meetgegevens.
- `definitions.py`: onveranderlijke criteriumformules en versieerbare stakeholderdefinities.
- `results.py`: onveranderlijke scoreresultaten inclusief criteriumuitsplitsing.
- `__init__.py`: afzonderlijk pakket; geen wijziging aan bestaande scoring.

De interface `IndicatorSource.collect_indicators(run_id)` levert een
`IndicatorSet`. Daarmee hoeft de toekomstige scorecalculator niet te weten
of de metingen uit de simulatie of uit de fysieke Digital Twin komen.
Er is nog geen concrete implementatie van deze interface.

## Indicatorcatalogus

De eerste pilot bevat dertien indicatoren. De Engelstalige identifiers
zijn stabiele sleutels voor toekomstige formules. De eenheid, bron,
aggregatie, toepassingsgebieden, beschrijving en beperkingen worden
centraal bijgehouden.

**Status:** B = bestaande invoergegevens; A = afleidbaar uit bestaande
gegevens; N = nieuwe meting of verwerking nodig in ME-10.
Dit is geen runtime-beschikbaarheidsindicatie. ME-09 registreert definities;
er worden nog geen meetgegevens verzameld of getoond in het dashboard.

| ID | Eenheid | Aggregatie vloot | Scope naast vloot | Status | Betekenis |
| --- | --- | --- | --- | --- | --- | --- |
| `km_total` | km | Som | Auto | B | Afstand gereden |
| `km_residential` | km | Som | Auto, zone | N | Afstand op wegen naast woningen |
| `idle_sec` | s | Som | Auto | B | Onnodige stilstand, zonder bezorgen, laden en parkeren |
| `soc_used_pct` | procentpunt | Gemiddelde | Auto | A | Netto afname van acculading, zonder tussentijds opladen |
| `packages_delivered` | pakketten | Som | Auto, huis | B | Aantal bezorgde pakketten |
| `revenue_eur` | EUR | Som | Auto | A | Pakketten × opbrengst per pakket |
| `cost_eur` | EUR | Som | Auto | A | Afstand × kosten per kilometer |
| `lane_departures` | gebeurtenissen | Som | Auto | N | Aparte gebeurtenissen waarbij een auto de rijstrook verlaat |
| `lane_departures_school_zone` | gebeurtenissen | Som | Auto, zone | N | Rijstrookafwijkingen die in de schoolzone beginnen |
| `passes_school_tiles` | passages | Som | Auto, zone | N | Betredingen van de twee schooltegels |
| `junction_passes` | passages | Som | Auto, zone | N | Betredingen van kruispunt- of rotondetegels |
| `passes_per_house` | passages | Som | Auto, huis | N | Passages per huis langs het weggebied bij dat huis |
| `max_cars_same_tile` | auto's | Maximum | Zone | N | Hoogste gelijktijdige bezetting van één wegtegel |

### Afspraken voor het verzamelen van meetgegevens

- Het vlootniveau geeft de waarden die toekomstige leerlingformules gebruiken.
  Metingen per auto, huis en zone maken nadere analyse mogelijk.
- Een vertrek uit de rijstrook is een overgang van binnen naar buiten de
  rijstrook, geen telling per simulatietick. De huidige boolean
  `went_out_of_lane` is daarvoor onvoldoende. De teller behoort in ME-10
  gedurende de volledige run nieuwe gebeurtenissen te registreren.
- Een tegelpassage telt één keer per bezoek aan een tegel; stilstaan op
  dezelfde tegel telt niet opnieuw. Schooltegels 4.3 en 4.4 en de wegen op
  en naast die tegels moeten via de werkelijke kaartindeling worden gevonden,
  ook wanneer tegels worden verplaatst.
- `passes_per_house` telt een passage per betrokken huis. Eén auto kan dus
  tijdens een rit aan meerdere huispassages bijdragen. De afstand bij
  woningen moet daarentegen niet dubbel tellen bij overlappende huiszones.
- `soc_used_pct` is geen meting in kWh. Deze definitie gebruikt het
  verschil tussen start- en eindlading, gemiddeld over de auto's.
  Als tussentijds opladen mogelijk is, is deze netto-afname geen betrouwbare
  maat meer voor het verbruik; gebruik dan geen fictieve waarde.
- Kosten en opbrengsten zijn modelschattingen op grond van de tarieven uit
  de bestaande configuratie. De werkelijk toegepaste tarieven horen bij de
  run te worden vastgelegd wanneer de meetbron wordt geïmplementeerd.

De exacte meetmethoden voor locatie, passages, schoolzone en
congestie worden in ME-10 geïmplementeerd en getest. De catalogus
pretendeert niet dat die metingen nu al beschikbaar zijn.

Statische invoer voor CO₂, PID-waarden en spitsuur uit het oude scoremodel
wordt bewust niet als veranderlijke meting aangeboden. Pakketten op tijd
en bezorgingen tijdens de spits vereisen een tijdmodel en vallen buiten
deze eerste selectie. Verdelingsindicatoren zoals spreiding van bezorgtijd
over huizen kunnen later worden toegevoegd. De keuze voor dertien
indicatoren en de precieze definities van passages en bezetting zijn
technische voorstellen binnen de beperkte pilot; het ontwerpdocument
noemt ongeveer twaalf indicatoren maar schrijft geen definitieve lijst voor.
De value-tags en stabiele Engelse identifiers zijn eveneens ingevulde
ontwerpkeuzes; de acht criteriumnamen zijn afkomstig uit het document.

## Vaste criteriumcatalogus

Een criterium heeft een vaste naam, betekenis, waarde-tag en toelichting.
Een toekomstige formule levert per criterium een score van 0 tot 100,
waarbij 100 de beste uitkomst is. De formule is niet onderdeel van de
catalogus, omdat leerlingen die per rol bepalen.

| ID | Naam | Waarde |
| --- | --- | --- |
| `air_quality` | Air quality | health |
| `traffic_congestion` | Traffic & congestion | accessibility |
| `road_safety` | Road safety | safety |
| `liveability` | Liveability | health |
| `energy_grid` | Energy & grid | sustainability |
| `cost_effectiveness` | Cost-effectiveness | prosperity |
| `service_level` | Service level | fairness |
| `vehicle_condition` | Vehicle condition | sustainability |

Sommige criteria zijn voorlopig uitsluitend met indirecte indicatoren te
benaderen. Zo meet afstand geen luchtkwaliteit en meet batterijgebruik
geen netbelasting. De catalogus vermeldt zulke beperkingen zodat ze
later ook voor leerlingen zichtbaar gemaakt kunnen worden.

## Datastructuur

Een `IndicatorSet` bevat een run-ID, bron, versie van de datastructuur,
versie van de catalogus, vlootmetingen en optionele detailmetingen per
auto, huis en zone. IDs voor de detailmetingen worden als strings opgeslagen.

Voorbeeld met de indicatorwaarden uit het schoolbestuurvoorbeeld:

```python
from backend.score.stakeholder.models import IndicatorSet

snapshot = IndicatorSet(
    run_id="run-001",
    source="simulation",
    fleet={
        "lane_departures_school_zone": 1,
        "passes_school_tiles": 8,
    },
    cars={
        "1": {"lane_departures_school_zone": 1, "passes_school_tiles": 5},
        "2": {"lane_departures_school_zone": 0, "passes_school_tiles": 3},
    },
    zones={"school": {"lane_departures_school_zone": 1, "passes_school_tiles": 8}},
)

payload = snapshot.to_dict()
restored = IndicatorSet.from_dict(payload)
```

De data uit dit voorbeeld zijn illustratief en zijn niet door een echte
simulatierun gemeten. In ME-12 kan het schoolbestuur met gewichten 60/40
en de twee formules uit het ontwerpdocument een score van 64 berekenen.
ME-09 berekent nog geen score.

### Validatie en versiebeheer

- Alleen indicatoren uit de vaste catalogus zijn geldig, op de juiste scope.
- Meetwaarden zijn eindige, niet-negatieve getallen of `None` (`null` in JSON).
  Tellingen moeten daarnaast gehele getallen zijn.
- Niet-gemeten indicatoren krijgen `None`. Een werkelijk gemeten nul is
  daarentegen geldig. Zo kan een ontbrekende veiligheidsmeting niet als een
  perfecte score worden geïnterpreteerd.
- De domeinobjecten en hun onderliggende mappings zijn onveranderlijk.
  Serialisatie maakt een onafhankelijke kopie en rondt waarden niet af.
- Een snapshot met een onbekende versie of onbekende velden wordt geweigerd.
  Momenteel zijn zowel `schemaVersion` als `catalogueVersion` gelijk aan 1.
  Een latere wijziging aan de betekenis van indicatoren vereist een nieuwe
  catalogusversie en een expliciet compatibiliteits- of migratieplan.
- De bron levert de aggregaties; het domeinmodel veronderstelt niet dat
  de detailmetingen compleet zijn en rekent ontbrekende waarden niet zelf uit.

De helper `get_catalogue()` levert een JSON-compatibele kopie van beide
catalogi. Deze kan later via de backend aan de frontend worden geleverd
voor onder andere autocomplete, eenheden en toelichting.

## Stakeholderdefinities en scoreresultaten

### Criteriumformules

Een `CriterionFormula` koppelt één criterium uit de vaste catalogus aan
de door de leerling gekozen formule, het gewicht en de onderbouwing.
De value-tag wordt afgeleid uit de vaste catalogus en kan niet door de
leerling worden aangepast.

Een `StakeholderRole` bevat een naam, optionele beschrijving, auteur en
cohort, de geselecteerde criteria en de aggregatiemethode. Meerdere
stakeholders kunnen onafhankelijk verschillende formules en gewichten
voor hetzelfde criterium vastleggen.

Het JSON-voorbeeld uit het ontwerpdocument kan direct worden ingelezen
door `StakeholderRole.from_dict()`:

```json
{
  "schemaVersion": 1,
  "stakeholder": "School board",
  "description": "Veiligheid en leefbaarheid rondom de school",
  "author": "Team 3",
  "cohort": "EDO 2C 2027",
  "criteria": [
    {
      "criterion": "road_safety",
      "value": "safety",
      "weight": 60,
      "formula": "scale(lane_departures_school_zone, 3, 0)",
      "why": "Kinderen moeten veilig naar school kunnen lopen."
    },
    {
      "criterion": "liveability",
      "value": "health",
      "weight": 40,
      "formula": "scale(passes_school_tiles, 20, 0)",
      "why": "Minder verkeer rond de school."
    }
  ],
  "aggregation": "weighted_sum"
}
```

De versie van het datacontract staat in `schemaVersion`. De export bevat
daarnaast `catalogueVersion` (versie 1). Invoer uit het ontwerpdocument
zonder `catalogueVersion` wordt geïnterpreteerd als catalogusversie 1.
De versies worden gecontroleerd; onbekende versies worden geweigerd.

```python
from backend.score.stakeholder.definitions import CriterionFormula, StakeholderRole

role = StakeholderRole(
    name="School board",
    author="Team 3",
    cohort="EDO 2C 2027",
    criteria=(
        CriterionFormula(
            criterion="road_safety",
            formula="scale(lane_departures_school_zone, 3, 0)",
            weight=60,
            why="Kinderen moeten veilig naar school kunnen lopen.",
        ),
        CriterionFormula(
            criterion="liveability",
            formula="scale(passes_school_tiles, 20, 0)",
            weight=40,
            why="Minder verkeer rond de school.",
        ),
    ),
)
payload = role.to_dict()
restored_role = StakeholderRole.from_dict(payload)
```

Validatieregels:

- Minimaal één bestaand criterium per stakeholder; een criterium mag
  binnen dezelfde stakeholder niet dubbel voorkomen.
- Gewichten zijn eindig en niet-negatief; ten minste één gewicht is
  groter dan nul. De som hoeft niet 100 te zijn, omdat de score later
  relatief wordt gewogen. Nulgewicht is toegestaan.
- Formule en onderbouwing mogen niet leeg zijn. Auteur, cohort en
  beschrijving mogen leeg zijn, zodat ook startkaarten mogelijk blijven.
- Alleen `weighted_sum` is beschikbaar; er zijn geen veto's, red lines of
  overkoepelende stadsscore.
- Onbekende velden, onjuiste value-tags en onbekende versies worden geweigerd.
- De formule wordt in ME-09 uitsluitend als tekst bewaard. Er wordt geen
  Python-code of andere gebruikersinvoer uitgevoerd. Syntax, toegestane
  functies, indicatorverwijzingen en veilige evaluatie zijn onderdeel van
  ME-11. Een structureel geldig model is daarom nog geen gevalideerde formule.

### Resultaatmodel

Een `CriterionScore` bevat de gebruikte `CriterionFormula` (inclusief
gewicht, value-tag en onderbouwing), de werkelijk gebruikte
indicatorwaarden, de criteriumscore en het aandeel in de totaalscore.
Een `StakeholderScore` koppelt een volledige stakeholderdefinitie en
criteriumuitsplitsing aan één run-ID. Daardoor blijven oude resultaten
begrijpelijk wanneer een leerling de rol later wijzigt.

Het onderstaande voorbeeld legt reeds berekende waarden uit het
ontwerpdocument vast; er wordt nog geen formule geëvalueerd:

```python
from backend.score.stakeholder.results import CriterionScore, StakeholderScore

result = StakeholderScore(
    run_id="run-001",
    role=role,
    criteria=(
        CriterionScore(
            definition=role.criteria[0],
            indicator_values={"lane_departures_school_zone": 1},
            score=200 / 3,
            contribution=40,
        ),
        CriterionScore(
            definition=role.criteria[1],
            indicator_values={"passes_school_tiles": 8},
            score=60,
            contribution=24,
        ),
    ),
    total=64,
)
```

Het resultaatmodel controleert de aangeleverde gegevens: scores en
bijdragen liggen tussen 0 en 100, de criteriumuitsplitsing moet exact
overeenkomen met de stakeholderdefinitie, gebruikte meetwaarden mogen
niet ontbreken en bijdragen en totaal moeten rekenkundig consistent
zijn. De score-engine uit ME-12 moet de werkelijke scores en bijdragen
aanleveren en controleren dat de gebruikte indicatoren uit de run
komen. De domeinobjecten kunnen die koppeling zonder toegang tot de
oorspronkelijke metingen nog niet verifiëren. Voor ongeldige of ontbrekende
metingen mag geen fictieve succesvolle uitkomst worden vastgelegd.

De validatie gebruikt een kleine tolerantie voor floating-pointafronding;
afronden voor weergave (bijvoorbeeld 66,7 in plaats van 66,666...) gebeurt
pas in de UI. Zowel rollen als resultaten zijn onveranderlijk, hebben een
JSON-serialisatie en kunnen zonder verlies worden teruggelezen. Het model
slaat de gegevens nog niet permanent op. Databaseopslag, UI en het
versiebeheer van wijzigingen door leerlingen zijn vervolgstories.

### Samenhang van de domeinobjecten

```mermaid
classDiagram
    IndicatorSource ..> IndicatorSet : levert
    IndicatorSet ..> IndicatorDefinition : gebruikt vaste definities
    StakeholderRole "1" *-- "1..*" CriterionFormula
    CriterionFormula ..> CriterionType : verwijst naar
    StakeholderScore "1" *-- "1..*" CriterionScore
    StakeholderScore --> StakeholderRole : gebruikte definitie
    StakeholderScore ..> IndicatorSet : run-ID
    CriterionScore --> CriterionFormula : gebruikte formule
```

## Testen

Voer vanaf de hoofdmap van DigitalTwinCity uit:

```powershell
python -m unittest backend.tests.test_stakeholder_catalogue backend.tests.test_stakeholder_indicator_set backend.tests.test_stakeholder_definitions backend.tests.test_stakeholder_results -v
```

De tests dekken de vaste criteria, indicatorinformatie, het schoolvoorbeeld,
onveranderlijkheid, ontbrekende waarden, nulwaarden, validatie, scopes,
onafhankelijke runs en JSON-serialisatie zonder afronding. Aanvullende
tests controleren onafhankelijke stakeholderdefinities, formuleopslag,
gewichten, value-tags, versievalidatie en de consistentie van de
criteriumuitsplitsing en totaalscore.

Aanvullend kan de bestaande regressiesuite worden uitgevoerd:

```powershell
python -m pytest backend/tests -v
```

## Afbakening en vervolg

ME-09 bevat uitsluitend de catalogi, het datacontract en de tests.
De bestaande ScoreCalculator en simulatierespons blijven ongewijzigd.
ME-10 moet een concrete simulatie-meetbron en de aanvullende tellers
beschikbaar maken. Formule-evaluatie valt onder ME-11; de stakeholder-
score onder ME-12. De UI, persistente opslag, exports en koppeling met
de fysieke Digital Twin worden in latere stories behandeld.
