# ScoreCalculator

## Doel

De ScoreCalculator berekent een gewogen totaalscore voor autonome voertuigen binnen het Digital Twin City-project. De score bestaat uit zes categorieën:

- Environment
- Economic
- Social
- Energy
- Safety
- Maintenance

Iedere categorie wordt beoordeeld op een schaal van 0 tot 100. De totaalscore wordt berekend op basis van het relatieve gewicht van iedere categorie.

## Bestandsstructuur

| Bestand | Verantwoordelijkheid |
|---|---|
| `scoreCalculator.py` | Berekenen van de afzonderlijke scores en de gewogen totaalscore. |
| `models.py` | Definiëren van de datamodellen TripData en Weights. |
| `constants.py` | Beheren van vaste rekenfactoren, grenswaarden en strafpunten. |
| `config.py` | Beheren van standaardinvoer en categoriegewichten. |

## Doorgevoerde verbeteringen

Tijdens ME-03 is de scorecalculator gerefactord om de onderhoudbaarheid, testbaarheid en uitbreidbaarheid te verbeteren.

De ongebruikte MQTT-functionaliteit is verwijderd, waardoor de scorecalculator zich uitsluitend bezighoudt met scoreberekeningen. De datamodellen en vaste rekenparameters zijn ondergebracht in afzonderlijke bestanden.

Daarnaast zijn dubbele berekeningen voor routestraffen samengevoegd tot één herbruikbare functie.

Binnen de digitale simulatie zijn twee functionele problemen opgelost:

- De CO₂-uitstoot wordt doorgegeven in gram per kilometer in plaats van de totale uitstoot.
- Onnodige stilstandtijd wordt afzonderlijk geregistreerd en niet langer gebaseerd op de bezorgtijd.

## Testen

Er zijn 38 unit tests toegevoegd voor de scorecalculator en twee regressietests voor de verwerking van simulatiegegevens.

De volledige backendtestsuite is succesvol uitgevoerd:

- 103 geslaagde tests.
- 54 geslaagde subtests.
- 0 gefaalde tests.
- Uitvoeringstijd: 2,49 seconden.

De exacte testcoverage is niet gemeten.

## Score-instellingen (ME-05 en ME-06)

Open Score settings op de Simulation-pagina. Pas de zes categoriewegingen aan (0–20, minimaal één positief). De totaalscore is de som van de gewogen categoriescores gedeeld door de som van de gewichten. De standaardgewichten zijn respectievelijk 2, 10, 1, 15, 3 en 2 in de hierboven genoemde categorievolgorde.

Open Advanced settings voor de interne rekenfactoren. Sla de instellingen op vóór het starten; tijdens starten, draaien en pauzeren zijn ze vergrendeld. Reset defaults herstelt beide groepen. Annuleren bewaart de eerdere instellingen.

| API-veld | Standaard | Geldig bereik / betekenis |
|---|---:|---|
| co2EmissionDivisor | 3 | > 0; hogere waarde vermindert CO₂-aftrek |
| profitWeight | 0,6 | 0–1; gewicht winst |
| budgetWeight | 0,4 | 0–1; gewicht budget |
| wrongWayPenalty | 30 | 0–100 punten; rijstrookverlating als proxy |
| idleTimeReferenceSec | 120 | > 0 seconden; referentie voor stilstand |
| maxIdleTimePenalty | 20 | 0–100 punten |
| speedWearFactor | 0,6 | ≥ 0; snelheidsgerelateerde slijtage |
| speedWeight | 0,5 | 0–1; gewicht snelheid |
| pidWearWeight | 0,5 | 0–1; gewicht PID-slijtage |

Beide interne gewichtparen moeten samen 1 zijn (tolerantie 1e-9). Alle waarden moeten eindige getallen zijn. Onbekende velden, strings, booleans en null zijn ongeldig. Een meegestuurde groep moet compleet zijn; een ontbrekende groep krijgt standaardwaarden.

### Technische gegevensstroom

`ScoreConfigModal.vue` → `simulationParameterStore.js` → WebSocket start → `SimulationStartPayload` / `ScoreConfigPayload` → `SimulationService` → `simulation_scoring.py` → `scoreCalculator.py`.

Voorbeeld van het onderdeel `scoreConfig` in de startparameters:

```json
{"weights":{"environment":2,"economic":10,"social":1,"energy":15,"safety":3,"maintenance":2},"advanced":{"co2EmissionDivisor":3,"profitWeight":0.6,"budgetWeight":0.4,"wrongWayPenalty":30,"idleTimeReferenceSec":120,"maxIdleTimePenalty":20,"speedWearFactor":0.6,"speedWeight":0.5,"pidWearWeight":0.5}}
```

De backend valideert vóór het starten en maakt een immutable `ScoreAdvancedConfig` per run. De standaardwaarden staan in `constants.py` en `config.py`; de frontend heeft overeenkomstige standaardwaarden in `scoreConfig.js`. Ongeldige instellingen leveren een WebSocket-fout met type `validation_error` en request `start` op. Een nieuw geldig startverzoek kan een bestaande run vervangen; de frontend blokkeert dit tijdens een actieve run.

### Beperkingen

CO₂ en PID-invoer zijn momenteel statische waarden. De onderhoudsweging beïnvloedt wel de verhouding tussen snelheid en de vaste PID-deelscore. Routestraffen, PID-crashfactoren en spitsstraf zijn niet beschikbaar in de UI. De configuratie wordt niet permanent opgeslagen en verandert de fysieke Digital Twin niet. Een configuratiesnapshot in resultaten en export valt onder ME-07.

### Verificatie ME-06

Voer vanuit de repositoryroot `python -m pytest backend/tests -v` uit. Voer vanuit `frontend` ook `npm run test -- --run` en `npm run build` uit. Het bestand `test_advanced_score_integration.py` controleert de WebSocket-commandoketen met een testmodel, configuratie-isolatie en overeenkomstige standaardwaarden. De echte simulatiebeweging en visuele werking vereisen daarnaast handmatige verificatie. De laatst gemelde backendstand vóór deze aanvullende tests was 131 tests en 116 subtests geslaagd. De nieuwe integratietests moeten nog lokaal worden uitgevoerd.
