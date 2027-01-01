# DigitalTwinCity | Technische overdracht

**ME-18 · 1 januari 2027 · Catalogusversie 1**

## Van meting naar resultaat

1. De simulatie verzamelt voertuiggegevens en telt gebeurtenissen. Volg de omzetting naar een IndicatorSet in `backend/digital_sim/service/simulation_indicator_source.py`. Controleer bij zoneproblemen eerst de tegelposities en het moment van binnenkomst. Een aaneengesloten afwijking telt één keer.
2. In `backend/score/stakeholder/` beheert `catalogue.py` de indicatoren en criteria. De rolkaarten in `role_cards.py` leveren voorstellen. De frontend houdt per rol een concept en een bevestigde configuratie bij.
3. De componenten in `frontend/src/components/stakeholder/` verzorgen de invoer. Volg een wijziging vanuit StakeholderConfigModal via StakeholderFormulaEditor naar de backend. De preview gebruikt eigen testwaarden. De definitieve beoordeling leest de opgeslagen waarden.
4. De backend valideert definities en gebruikt `formula_engine.py` voor de criteriumscores. In `stakeholder_calculator.py` wordt elk gewicht gedeeld door de som van alle gewichten. Vermenigvuldig de criteriumscore met dit aandeel en tel de bijdragen per rol op. Rond pas bij weergave af. Er is geen gecombineerde stadsscore.
5. De opslag gebruikt PostgreSQL en SQLAlchemy. Bij beëindiging bevat `simulation_runs` de eigenaar, run-ID, tijd en snapshot met scenario, eindstatus en IndicatorSet. Elke herbeoordeling voegt een record aan `stakeholder_assessments` toe met eigen ID, runverwijzing, definitie en resultaat. Controleer bij aanpassingen de eigenaar bij elke lees- en schrijfactie.
6. SavedRunsModal en SavedAssessmentPanel verzorgen selectie en herbeoordeling. StakeholderResultsPanel, StakeholderAssessmentDetail en StakeholderComparison lezen de opgeslagen beoordeling. Gebruik bij export de oorspronkelijke definitie. Volg het bestandsformaat in `exchange.py` en de importbevestiging in StakeholderImportPreview.

## Indicatorcatalogus

De laatste kolom geeft de vlootaggregatie. Een ontbrekende meting blijft `null`. Bewaar een gemeten nul als 0.

| Identifier | Betekenis | Eenheid | Aggregatie |
|---|---|---|---|
| km_total | Afgelegde afstand | km | Som |
| km_residential | Afstand in woongebied | km | Som |
| idle_sec | Tijd in stilstand | s | Som |
| soc_used_pct | Beginlading min eindlading | procentpunt | Gemiddelde |
| packages_delivered | Afgeleverde pakketten | pakketten | Som |
| revenue_eur | Leveringen maal pakkettarief | euro | Som |
| cost_eur | Afstand maal kilometertarief | euro | Som |
| lane_departures | Afzonderlijke rijbaanafwijkingen | gebeurtenissen | Som |
| lane_departures_school_zone | Afwijkingen in schoolzones | gebeurtenissen | Som |
| passes_school_tiles | Schooltegelpassages | passages | Som |
| junction_passes | Kruispuntpassages | passages | Som |
| passes_per_house | Woningpassages over alle huizen | passages | Som |
| max_cars_same_tile | Hoogste gelijktijdige bezetting van één tegel | auto's | Maximum |

## Criteria en value tags

| Identifier | Betekenis | Value tag |
|---|---|---|
| air_quality | Luchtkwaliteit | health |
| traffic_congestion | Verkeer en congestie | accessibility |
| road_safety | Verkeersveiligheid | safety |
| liveability | Leefbaarheid | health |
| energy_grid | Energienet | sustainability |
| cost_effectiveness | Kosteneffectiviteit | prosperity |
| service_level | Dienstverleningsniveau | fairness |
| vehicle_condition | Voertuigconditie | sustainability |

## Validatie en onderhoud

Gebruik de exacte indicatornaam, een punt voor decimalen, haakjes, +, − (typ het minteken `-`), * en /. Functies zijn `scale(x, slechtste, beste)`, `clamp(x, onder, boven)`, `min(...)` en `max(...)`. De parser beperkt formules tot 512 tekens, 256 tokens, 128 knopen, diepte 32 en maximaal 16 functieargumenten. Gebruik geen algemene Python-evaluatie. Test onbekende namen, gelijke schaalgrenzen, delen door nul, ontbrekende waarden en niet-eindige resultaten.

Bij een nieuwe indicator horen een eenheid, bron, betekenis, aggregatie, toepassingsgebied en test met bekende bronwaarden. Controleer compatibiliteit met opgeslagen definities en pas versies bewust aan. Bewaar bestaande snapshots. Een cataloguswijziging kan de betekenis van een historische vergelijking veranderen.

## Herhaalbare controles

Gebruik een schone checkout met de projectafhankelijkheden, een geïsoleerde testdatabase en de vereiste lokale instellingen voor PostgreSQL, beheeraccount, SECRET_KEY en MQTT. Deel geen .env of sessies in testlogs. Voer vanuit de projectmap in PowerShell met de backendomgeving geactiveerd elk commando afzonderlijk uit.

~~~powershell
git rev-parse HEAD
python -m pytest backend/tests -q
Push-Location frontend
npm ci
npm test
npm run build
Pop-Location
docker compose up -d --build
docker compose ps
~~~

Open de lokale simulatie op http://localhost:8080 en herhaal de lesproef. Stop ook een run handmatig na pauzeren en hervatten. Controleer de eindstatus en vergelijk de indicatoren vóór en na herbeoordeling. Vergelijk CSV-kolommen en rijen met het dashboard. Controleer in de JSON-export run-ID, definitie, indicatoren, scores en bijdragen.

Test de fysieke Digital Twin op locatie met een begeleider. Begin met een stilstaande auto, controleer MQTT-status en RFID-positie en volg daarna een vrijgegeven route op de baan. Vergelijk routeweergave en werkelijke positie. Leg afwijkingen apart vast.

## Technische schuld en vervolg

- Voeg afzonderlijke pytest- en Vitest-jobs aan CI toe. Publiceer testresultaten per commit en automatiseer de twee routes met vaste invoer.
- Leg voor toekomstige schemawijzigingen migraties en terugwaartse compatibiliteit vast. Het huidige aanmaken van ontbrekende tabellen migreert bestaande kolommen niet.
- Concepten zijn sessiegebonden. Gebruik JSON voor overdracht. Een gedeelde bibliotheek, andere aggregatiemethoden en fysieke stakeholdermetingen zijn vervolgwerk.
